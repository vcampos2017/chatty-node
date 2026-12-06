"""
The word game on Chatty's face (the game itself is telephone.py in the voice node).

A party line across the top of her screen: a tin can for each player (her first, then the
nodes on the line), tied together by a sagging string. A little gold spark runs along the
string to whoever has the phrase now, and a speech bubble under the cans shows the phrase,
with the words the nodes slipped in drawn in gold. At the end the bubble holds both: how
it started and how it came home. Her own design.

Face messages (from the voice node, see telephone.face_message):
    phone:<hop>|<labels>|<words>|<added positions>
    phone:reveal|<labels>|<words>|<added positions>|<starting words>
    phone:off
It goes away by itself SHOW_SECONDS after the last message, and never shows during a Red Alert.
"""
from __future__ import annotations

import math
import time
from typing import List, Optional

SHOW_SECONDS = 45.0
RUN = 0.8              # seconds for the spark to run to the next can

TIN = (176, 186, 200)
RIM = (230, 236, 244)
STRING = (205, 170, 120)
SPARK = (255, 214, 90)
BUBBLE = (20, 28, 52)
EDGE = (90, 130, 210)
WHITE = (236, 240, 248)
GOLD = (255, 204, 64)
SOFT = (150, 170, 205)


def parse(value: str, now: Optional[float] = None) -> Optional[dict]:
    """A `phone:` face message -> the line to show ({} = take it down), None = not understood."""
    now = time.time() if now is None else now
    parts = (value or "").strip().split("|")
    kind = parts[0].strip().lower()
    if kind == "off":
        return {}
    if len(parts) < 4:
        return None
    if kind == "reveal":
        hop = -1
    else:
        try:
            hop = int(kind)
        except ValueError:
            return None
    labels = [p.strip()[:10] for p in parts[1].split(",") if p.strip()][:8]
    words = parts[2].split()[:30]
    added = {int(a) for a in parts[3].split(",") if a.strip().isdigit()}
    if not labels or not words:
        return None
    line = {"hop": hop, "labels": labels, "words": words, "added": added,
            "since": now, "until": now + SHOW_SECONDS}
    if hop < 0:
        line["start"] = (parts[4].split() if len(parts) > 4 else [])[:20]
    return line


def showing(line: Optional[dict], now: float) -> bool:
    return bool(line) and now < line.get("until", 0)


def _sag(a, b, depth, steps=10):
    """Points along a string hanging between a and b."""
    pts = []
    for i in range(steps + 1):
        t = i / steps
        pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t + math.sin(math.pi * t) * depth))
    return pts


def _words(c, words: List[str], gold: set, x: float, y: float, size: int, room: float) -> None:
    """One line of words, the added ones in gold, shrunk to fit."""
    text = " ".join(words)
    while size > 9 and c.measure(text, size) > room:
        size -= 1
    space = c.measure(" ", size) or size * 0.3
    cx = x + max(0.0, (room - c.measure(text, size)) / 2)
    for i, w in enumerate(words):
        c.text(w, (cx, y), size, GOLD if i in gold else WHITE)
        cx += c.measure(w, size) + space


def draw(c, w: float, h: float, line: dict, now: float) -> None:
    labels = line["labels"]
    n = len(labels)
    left, right = w * 0.08, w * 0.92
    gap = (right - left) / max(1, n - 1)
    cy = h * 0.055
    cw, ch = w * 0.035, h * 0.06
    xs = [left + i * gap for i in range(n)] if n > 1 else [w / 2]
    hop = line["hop"]
    reveal = hop < 0
    here = 0 if reveal else max(0, min(n - 1, hop))
    # the string first, so the cans sit on top of it
    for i in range(n - 1):
        c.polyline(STRING, _sag((xs[i], cy), (xs[i + 1], cy), h * 0.025), 2)
    # the spark running to whoever has the phrase now (home to Chatty at the end)
    t = min(1.0, (now - line["since"]) / RUN)
    if reveal:
        if t < 1.0 and n > 1:
            sx = xs[-1] + (xs[0] - xs[-1]) * t
            c.ellipse(SPARK, (sx - 5, cy - h * 0.05 - 5, 10, 10))
    elif here > 0 and t < 1.0:
        pts = _sag((xs[here - 1], cy), (xs[here], cy), h * 0.025)
        px, py = pts[min(len(pts) - 1, int(t * (len(pts) - 1)))]
        c.ellipse(SPARK, (px - 6, py - 6, 12, 12))
    lsize = max(9, int(h * 0.028))
    for i, (x, name) in enumerate(zip(xs, labels)):
        lit = i == here and t >= 1.0 or (reveal and i == 0)
        c.rrect(SPARK if lit else TIN, (x - cw / 2, cy - ch / 2, cw, ch), radius=cw * 0.18)
        c.ellipse(RIM, (x - cw / 2, cy - ch / 2 - ch * 0.12, cw, ch * 0.24))
        c.text(name, (x - c.measure(name, lsize) / 2, cy + ch / 2 + h * 0.008), lsize, WHITE if lit else SOFT)
    # the bubble with the phrase
    bx, bw = w * 0.06, w * 0.88
    by = cy + ch / 2 + h * 0.045
    size = max(11, int(h * 0.045))
    bh = (size * 2.9) if reveal else (size * 1.7)
    c.rrect(EDGE, (bx - 2, by - 2, bw + 4, bh + 4), radius=h * 0.02)
    c.rrect(BUBBLE, (bx, by, bw, bh), radius=h * 0.02)
    room = bw - w * 0.04
    if reveal:
        _words(c, line.get("start", []), set(), bx + w * 0.02, by + size * 0.2, int(size * 0.85), room)
        _words(c, line["words"], line["added"], bx + w * 0.02, by + size * 1.45, size, room)
    else:
        _words(c, line["words"], line["added"], bx + w * 0.02, by + size * 0.3, size, room)
