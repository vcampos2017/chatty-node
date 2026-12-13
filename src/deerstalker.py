"""
Chatty's deerstalker cap (drawn by the face process): she wears it while she's on
the case, listening for a mystery sound (sleuth.py). Her own drawing: a brown tweed
cap with a check pattern, a peak in front, the ear flaps tied up on top with a
little bow, and a tiny magnifying glass tucked in the band.

Face message (from the voice node):
    sleuth:<seconds>   cap on for that long (at most 30 minutes)
    sleuth:off         off a moment later
"""
from __future__ import annotations

import math
import time
from typing import Optional

MAX_SECONDS = 1800.0
OFF_GRACE = 2.0

TWEED = (150, 112, 70)
TWEED_EDGE = (78, 54, 30)
CHECK = (112, 80, 48)
CHECK_LIGHT = (186, 148, 98)
FLAP = (132, 96, 58)
BOW = (92, 62, 34)
GLASS_RIM = (210, 180, 90)
GLASS = (190, 225, 245)


def parse_face_message(value: str, now: Optional[float] = None) -> Optional[float]:
    """'sleuth:420' -> when the cap comes off; 'off' -> in 2 s. None = not understood."""
    now = time.time() if now is None else now
    v = (value or "").strip().lower()
    if v in ("off", "0"):
        return now + OFF_GRACE
    try:
        secs = float(v)
    except ValueError:
        return None
    if secs != secs:        # NaN
        return None
    return now + max(0.0, min(MAX_SECONDS, secs))


def draw(c, w: float, h: float, now: float, bob: float) -> None:
    cx, base = w * 0.5, h * 0.205 + bob
    rx, ry = w * 0.16, h * 0.13
    lw = max(1, int(h * 0.004))

    def top_y(x):        # the dome's outline above x
        k = (x - cx) / rx
        return base - ry * math.sqrt(max(0.0, 1 - k * k))

    # ear flaps, folded up against the sides
    for side in (-1, 1):
        fx = cx + side * rx * 0.92
        flap = [(fx, base - ry * 0.15), (fx + side * w * 0.035, base - ry * 0.55),
                (fx + side * w * 0.01, base - ry * 0.95), (fx - side * w * 0.03, base - ry * 0.6)]
        c.polygon(TWEED_EDGE, [(x + side * 2, y) for x, y in flap])
        c.polygon(FLAP, flap)
    # the dome
    dome = [(cx + math.cos(math.pi + math.pi * i / 32) * rx,
             base + math.sin(math.pi + math.pi * i / 32) * ry) for i in range(33)]
    c.polygon(TWEED_EDGE, [(x + (2 if x > cx else -2), y - 2) for x, y in dome])
    c.polygon(TWEED, dome)
    # the tweed check: lines clipped to the dome
    for k in range(-5, 6):
        x = cx + k * rx / 6
        c.line(CHECK if k % 2 else CHECK_LIGHT, (x, top_y(x) + 2), (x, base - 1), lw)
    for k in range(1, 5):
        y = base - k * ry / 5
        half = rx * math.sqrt(max(0.0, 1 - ((y - base) / ry) ** 2))
        c.line(CHECK if k % 2 else CHECK_LIGHT, (cx - half + 2, y), (cx + half - 2, y), lw)
    # the peak in front
    peak = [(cx + math.cos(math.pi * i / 24) * rx * 0.9, base + math.sin(math.pi * i / 24) * h * 0.045)
            for i in range(25)]
    c.polygon(TWEED_EDGE, [(x, y + 2) for x, y in peak])
    c.polygon(CHECK, peak)
    # the bow on top, where the flaps are tied (it sways a little)
    sway = math.sin(now * 1.3) * w * 0.004
    bx, by = cx + sway, base - ry - h * 0.008
    r = h * 0.022
    c.polygon(BOW, [(bx, by), (bx - r * 1.6, by - r), (bx - r * 1.6, by + r)])
    c.polygon(BOW, [(bx, by), (bx + r * 1.6, by - r), (bx + r * 1.6, by + r)])
    c.ellipse(TWEED_EDGE, (bx - r * 0.45, by - r * 0.45, r * 0.9, r * 0.9))
    # a tiny magnifying glass tucked in at the side, glinting now and then
    gx, gy, gr = cx + rx * 0.62, base - ry * 0.42, h * 0.03
    c.line(TWEED_EDGE, (gx + gr * 0.7, gy + gr * 0.7), (gx + gr * 1.9, gy + gr * 1.9), max(2, int(h * 0.008)))
    c.ellipse(GLASS_RIM, (gx - gr, gy - gr, 2 * gr, 2 * gr))
    c.ellipse(GLASS, (gx - gr * 0.75, gy - gr * 0.75, gr * 1.5, gr * 1.5))
    if (now % 6.0) < 0.6:
        c.ellipse((255, 255, 255), (gx - gr * 0.45, gy - gr * 0.5, gr * 0.4, gr * 0.4))
