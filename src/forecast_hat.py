"""
Chatty's weather forecaster hat (drawn by the face process).

She puts it on whenever she talks weather: weather answers, the morning briefing,
"rain is coming", trend and forecast heads-ups, pollen. Her own design: a navy
cap with a short bill, a sky-blue badge on the front (a little sun peeking out
from behind a cloud) and a tiny cup anemometer on top that spins in the wind.

Face message (from the voice node, see face_link.forecast_hat):
    forecast:<seconds>   hat on for that long (at most 10 minutes; 'on' = 4 minutes)
    forecast:off         a polite tip of the hat, then it comes off (3 s)

Not over cat ears, the tiara, the rainbow or the powdered wig, and never during a
Red Alert (face_model decides that). Over the Thanksgiving hat: hers wins while she
forecasts.
"""
from __future__ import annotations

import math
import time
from typing import Optional

MAX_SECONDS = 600.0
ON_SECONDS = 240.0
OFF_GRACE = 3.0

NAVY = (34, 62, 122)
NAVY_EDGE = (16, 30, 70)
BILL = (24, 46, 96)
BAND = (78, 140, 210)
BADGE = (150, 205, 245)
SUN = (255, 200, 60)
CLOUD = (250, 250, 255)
METAL = (200, 205, 215)
CUP = (240, 96, 74)
CUP_BACK = (170, 66, 52)


def parse_face_message(value: str, now: Optional[float] = None) -> Optional[float]:
    """'forecast:90' -> the time the hat comes off; 'off' -> in 3 s. None = not understood."""
    now = time.time() if now is None else now
    v = (value or "").strip().lower()
    if v in ("off", "0"):
        return now + OFF_GRACE
    if v in ("", "on"):
        return now + ON_SECONDS
    try:
        secs = float(v)
    except ValueError:
        return None
    if secs != secs:        # NaN
        return None
    return now + max(0.0, min(MAX_SECONDS, secs))


def draw(c, w: float, h: float, now: float, bob: float) -> None:
    """The cap sits on top of her head, tipped a little; the anemometer cups go round."""
    tilt = math.radians(5) + math.sin(now * 0.8) * math.radians(0.7)
    cx, base = w * 0.5, h * 0.205 + bob

    def rot(pts):
        cs, sn = math.cos(tilt), math.sin(tilt)
        return [(cx + (x - cx) * cs - (y - base) * sn, base + (x - cx) * sn + (y - base) * cs) for x, y in pts]

    rx, ry = w * 0.15, h * 0.12
    dome = [(cx + math.cos(math.pi + math.pi * i / 30) * rx,
             base + math.sin(math.pi + math.pi * i / 30) * ry) for i in range(31)]
    c.polygon(NAVY_EDGE, rot([(x + (2 if x > cx else -2), y - 2) for x, y in dome]))
    c.polygon(NAVY, rot(dome))
    # a seam down the middle and a lighter band around the bottom
    c.line(NAVY_EDGE, *rot([(cx, base - ry), (cx, base - h * 0.03)]), max(2, int(h * 0.005)))
    band_top = base - h * 0.03
    half = rx * math.sqrt(max(0.0, 1 - ((band_top - base) / ry) ** 2))
    c.polygon(BAND, rot([(cx - rx, base), (cx - half, band_top), (cx + half, band_top), (cx + rx, base)]))
    # the bill: a flattened half-oval below the band, seen from the front
    bill = [(cx + math.cos(math.pi * i / 24) * rx * 1.12, base + math.sin(math.pi * i / 24) * h * 0.04)
            for i in range(25)]
    c.polygon(NAVY_EDGE, rot([(x, y + 2) for x, y in bill]))
    c.polygon(BILL, rot(bill))
    # the badge: a sun peeking out from behind a cloud
    bx, by = rot([(cx, base - ry * 0.55)])[0]
    br = h * 0.04
    c.ellipse(NAVY_EDGE, (bx - br - 2, by - br - 2, 2 * br + 4, 2 * br + 4))
    c.ellipse(BADGE, (bx - br, by - br, 2 * br, 2 * br))
    sr = br * 0.42
    sx, sy = bx + br * 0.2, by - br * 0.22
    c.ellipse(SUN, (sx - sr, sy - sr, 2 * sr, 2 * sr))
    for k in range(8):
        a = k * math.pi / 4 + now * 0.4
        c.line(SUN, (sx + math.cos(a) * sr * 1.25, sy + math.sin(a) * sr * 1.25),
               (sx + math.cos(a) * sr * 1.6, sy + math.sin(a) * sr * 1.6), max(1, int(h * 0.004)))
    for dx, dy, r in ((-0.35, 0.22, 0.32), (0.0, 0.12, 0.38), (0.35, 0.25, 0.28)):
        r *= br
        c.ellipse(CLOUD, (bx + dx * br - r, by + dy * br - r, 2 * r, 2 * r))
    # the anemometer: a post, a hub and three cups going round
    top = base - ry
    hub = top - h * 0.05
    post = rot([(cx, top + 2), (cx, hub)])
    c.line(METAL, post[0], post[1], max(2, int(h * 0.006)))
    hx, hy = post[1]
    arm = w * 0.055
    spin = now * 3.2
    cups = []
    for k in range(3):
        a = spin + k * 2 * math.pi / 3
        x, y = hx + math.cos(a) * arm, hy + math.sin(a) * arm * 0.28
        cups.append((math.sin(a), x, y, a))
    for depth, x, y, a in sorted(cups):          # the far cups first
        c.line(METAL, (hx, hy), (x, y), max(1, int(h * 0.004)))
        r = h * 0.018
        col = CUP if depth >= 0 else CUP_BACK
        # a cup: a little half-circle opening the way it travels
        c.ellipse(col, (x - r, y - r * 0.9, 2 * r, 1.8 * r))
        c.ellipse(_mix(col, (255, 255, 255), 0.25), (x - r * 0.45 + math.cos(a + math.pi / 2) * r * 0.3,
                                                     y - r * 0.4, r * 0.9, r * 0.8))
    c.ellipse(METAL, (hx - h * 0.008, hy - h * 0.008, h * 0.016, h * 0.016))


def _mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))
