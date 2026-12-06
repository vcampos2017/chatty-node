"""
The word game over the node network: how Chatty hands the phrase to a node's own player.

Topics (on the same Mosquitto broker as mesh.py):
    chatty/telephone/<node>/hello   retained, from a node that runs scripts/telephone_peer.py:
                                    {"plays": "telephone", "ts": ...}
                                    (last will {"plays": false} when it disconnects)
    chatty/telephone/<node>/ask     from Chatty: {"game": "a1b2c3d4", "hop": 2, "words": [...]}
    chatty/telephone/<node>/said    from the node: {"game": "a1b2c3d4", "hop": 2, "words": [...]}

A node only joins in if someone installed telephone_peer.py on it. What it sends back is
used only when it is the same phrase with exactly one word from the game's list added
(telephone.one_word_added); anything else is ignored and Chatty picks the node's word.
Needs paho-mqtt (already there for mesh.py); without it she picks every word herself.
"""
from __future__ import annotations

import json
import os
import re
import socket
import threading
import time
from typing import Dict, List, Optional, Tuple

ENABLED = os.getenv("CHATTY_MQTT", "1") != "0"
HOST = os.getenv("CHATTY_MQTT_HOST", "localhost").strip()
PORT = int(os.getenv("CHATTY_MQTT_PORT", "1883"))
PREFIX = "chatty/telephone"
SELF = "chatty"
MAX_WORDS = 24
_NAME_OK = re.compile(r"^[a-z0-9_-]{1,32}$")
_WORD_OK = re.compile(r"^[a-z0-9']{1,20}$")
_GAME_OK = re.compile(r"^[0-9a-f]{1,16}$")


def words_ok(words) -> bool:
    return (isinstance(words, list) and 0 < len(words) <= MAX_WORDS
            and all(isinstance(w, str) and _WORD_OK.match(w) for w in words))


class Link:
    def __init__(self, sleep=time.sleep, clock=time.time):
        self.lock = threading.Lock()
        self.players: Dict[str, float] = {}                 # node -> when its player said hello
        self.replies: Dict[str, Tuple[str, int, List[str]]] = {}
        self.client = None
        self.connected = False
        self.sleep = sleep
        self.clock = clock

    def has_player(self, node: str) -> bool:
        with self.lock:
            return node in self.players and self.connected

    def pass_to(self, node: str, game: str, hop: int, words: List[str], wait: float) -> Optional[List[str]]:
        """Hand the phrase to the node's player and wait up to `wait` seconds for its version."""
        with self.lock:
            self.replies.pop(node, None)
        if not self._publish(f"{PREFIX}/{node}/ask", {"game": game, "hop": hop, "words": list(words),
                                                      "ts": int(self.clock())}):
            return None
        deadline = self.clock() + wait
        while True:
            with self.lock:
                r = self.replies.get(node)
                if r and r[0] == game and r[1] == hop:
                    del self.replies[node]
                    return r[2]
            if self.clock() >= deadline:
                return None
            self.sleep(0.1)

    # ----- incoming -----
    def message(self, topic: str, payload: bytes) -> None:
        """Feed one MQTT message in (also used by the tests)."""
        parts = topic.split("/")
        if len(parts) != 4 or "/".join(parts[:2]) != PREFIX or not _NAME_OK.match(parts[2]) or parts[2] == SELF:
            return
        node, kind = parts[2], parts[3]
        try:
            body = json.loads(payload[:2000].decode("utf-8", "ignore") or "{}")
        except ValueError:
            return
        if not isinstance(body, dict):
            return
        with self.lock:
            if kind == "hello":
                if body.get("plays") == "telephone":
                    self.players[node] = self.clock()
                else:
                    self.players.pop(node, None)
            elif kind == "said":
                game, hop, words = body.get("game"), body.get("hop"), body.get("words")
                if isinstance(game, str) and _GAME_OK.match(game) and isinstance(hop, int) and words_ok(words):
                    self.replies[node] = (game, hop, list(words))

    # ----- MQTT plumbing -----
    def _on_connect(self, client, userdata, flags, *rest):
        self.connected = True
        client.subscribe(f"{PREFIX}/+/hello", qos=1)
        client.subscribe(f"{PREFIX}/+/said", qos=1)

    def _on_disconnect(self, *args):
        self.connected = False

    def _on_message(self, client, userdata, msg):
        try:
            self.message(msg.topic, msg.payload)
        except Exception as e:  # never let a bad message stop the voice node
            print("Word game link: bad message ignored:", repr(e), flush=True)

    def _publish(self, topic: str, body: dict) -> bool:
        if not self.connected or self.client is None:
            return False
        try:
            self.client.publish(topic, json.dumps(body), qos=1, retain=False)
            return True
        except Exception:
            return False

    def start(self) -> "Link":
        if not ENABLED:
            return self
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            print("Word game: no paho-mqtt, so I'll pick every node's word myself", flush=True)
            return self
        cid = f"chatty-telephone-{socket.gethostname()}"
        try:
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid)
        except AttributeError:   # paho-mqtt 1.x
            client = mqtt.Client(client_id=cid)
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        client.reconnect_delay_set(min_delay=5, max_delay=120)
        self.client = client
        try:
            client.connect_async(HOST, PORT, keepalive=60)
            client.loop_start()
        except Exception as e:
            print("Word game link: couldn't start:", repr(e), flush=True)
        return self
