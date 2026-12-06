#!/usr/bin/env python3
"""
The word game's player for a node (Rain, Greenhouse, Lightning, the Word Clock...), so the
node slips in its own word when Chatty passes it the phrase. Optional: without it, Chatty
simply picks the node's word for it.

It does one thing: when Chatty posts a phrase on chatty/telephone/<name>/ask, it adds one
word from its own little list (telephone.py's WORDS for this node) and posts the phrase back
on chatty/telephone/<name>/said. It never runs anything it receives, answers at most once a
second, and runs at the lowest CPU priority.

Needs only Python 3 and paho-mqtt (python3-paho-mqtt), plus telephone.py in the same folder
(or in ../src).

Try it:   python3 telephone_peer.py --name rain --host chatty-node.local
Install:  bash install_telephone_peer.sh rain      (a small systemd service)
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import socket
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "src")]
import telephone  # noqa: E402

PREFIX = "chatty/telephone"
MIN_GAP = 1.0
_GAME_OK = re.compile(r"^[0-9a-f]{1,16}$")
_WORD_OK = re.compile(r"^[a-z0-9']{1,20}$")


def answer(body: dict, name: str, rng: random.Random):
    """The reply for one ask, or None if the ask doesn't make sense."""
    game, hop, words = body.get("game"), body.get("hop"), body.get("words")
    if not (isinstance(game, str) and _GAME_OK.match(game) and isinstance(hop, int)
            and isinstance(words, list) and 0 < len(words) <= 20
            and all(isinstance(w, str) and _WORD_OK.match(w) for w in words)):
        return None
    new, _, word = telephone.add_word(words, name, rng)
    return {"game": game, "hop": hop, "words": new, "added": word}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default=os.getenv("TELEPHONE_NODE", socket.gethostname().replace("-node", "")))
    ap.add_argument("--host", default=os.getenv("MQTT_HOST", "chatty-node.local"))
    ap.add_argument("--port", type=int, default=int(os.getenv("MQTT_PORT", "1883")))
    args = ap.parse_args()
    name = re.sub(r"[^a-z0-9_-]", "", args.name.lower())[:32] or "node"
    try:
        os.nice(19)        # the node's own job comes first
    except OSError:
        pass
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        sys.exit("Needs paho-mqtt: sudo apt install python3-paho-mqtt")

    rng = random.Random()
    hello = f"{PREFIX}/{name}/hello"
    last = [0.0]

    def on_connect(client, userdata, flags, *rest):
        print(f"Word game player '{name}' connected to {args.host}", flush=True)
        client.subscribe(f"{PREFIX}/{name}/ask", qos=1)
        client.publish(hello, json.dumps({"plays": "telephone", "ts": int(time.time())}), qos=1, retain=True)

    def on_message(client, userdata, msg):
        if time.time() - last[0] < MIN_GAP:
            return
        try:
            body = json.loads(msg.payload[:4000].decode("utf-8", "ignore"))
        except ValueError:
            return
        if not isinstance(body, dict):
            return
        reply = answer(body, name, rng)
        if reply:
            last[0] = time.time()
            print(f"Hop {reply['hop']}: I added '{reply['added']}'", flush=True)
            client.publish(f"{PREFIX}/{name}/said", json.dumps(reply), qos=1)

    cid = f"telephone-{name}-{socket.gethostname()}"
    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid)
    except AttributeError:   # paho-mqtt 1.x
        client = mqtt.Client(client_id=cid)
    client.will_set(hello, json.dumps({"plays": False}), qos=1, retain=True)
    client.on_connect = on_connect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=5, max_delay=300)
    client.connect_async(args.host, args.port, keepalive=60)
    client.loop_forever(retry_first_connection=True)


if __name__ == "__main__":
    main()
