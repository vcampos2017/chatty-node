"""
The node readings Chatty already heard over MQTT, shared with her face.

The voice node gets every node's readings from the node network (mesh.py,
`chatty/nodes/<name>/data`). Her face's pondering ("I wonder how the plants are
doing...") used to ask each node over HTTP instead, which fails when a node is
on Tailscale only, asleep on its web page, or has no web page at all.

Now the voice node writes the latest reading of each node to a small file in
memory (CACHE_FILE in /dev/shm, owner-only 600, gone at reboot), and nodes.py
reads it first. Only when there's nothing fresh (older than CHATTY_NODE_FRESH
minutes, default 15) does she ask the node's web page as before.

Read-only, like everything about the other nodes: nothing here sends anything.

Settings:
    CHATTY_NODE_CACHE   the file (default /dev/shm/chatty_nodes.json)
    CHATTY_NODE_FRESH   minutes a reading counts as fresh (default 15, 0 = never use it)
"""
from __future__ import annotations

import os
import threading
import time
from typing import Optional

try:
    import storage
except ImportError:  # running from another folder
    from . import storage  # type: ignore

KEEP = ("greenhouse", "rain", "lightning", "wordclock")   # small: only nodes she ponders about


def cache_file() -> str:
    default = "/dev/shm/chatty_nodes.json" if os.path.isdir("/dev/shm") else \
        os.path.join(os.path.expanduser("~"), ".cache", "chatty_nodes.json")
    return os.getenv("CHATTY_NODE_CACHE", default)


def fresh_seconds() -> float:
    try:
        return max(0.0, float(os.getenv("CHATTY_NODE_FRESH", "15"))) * 60
    except ValueError:
        return 15 * 60.0


class Writer:
    """In the voice node: remember each node's last reading and keep the file current."""

    def __init__(self, path: Optional[str] = None, clock=time.time):
        self.path = path or cache_file()
        self.clock = clock
        self.lock = threading.Lock()
        self.latest: dict = {}

    def on_data(self, name: str, body: dict, now: Optional[float] = None) -> None:
        if name not in KEEP or not isinstance(body, dict):
            return
        now = self.clock() if now is None else now
        with self.lock:
            self.latest[name] = {"ts": now, "body": body}
            snapshot = dict(self.latest)
        try:
            storage.save_json(self.path, snapshot)
        except Exception as e:   # a full /dev/shm must never stop the voice node
            print("Node cache: couldn't save:", repr(e), flush=True)


def latest(name: str, now: Optional[float] = None, path: Optional[str] = None) -> Optional[dict]:
    """In the face: this node's last reading if it's fresh, else None."""
    limit = fresh_seconds()
    if limit <= 0:
        return None
    data = storage.load_json(path or cache_file(), {}) or {}
    entry = data.get(name) if isinstance(data, dict) else None
    if not isinstance(entry, dict) or not isinstance(entry.get("body"), dict):
        return None
    try:
        age = (time.time() if now is None else now) - float(entry.get("ts", 0))
    except (TypeError, ValueError):
        return None
    if not -60 <= age <= limit:
        return None
    return entry["body"]
