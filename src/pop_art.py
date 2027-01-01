"""
Pop art Chatty (drawn by the face process), for the Andy Warhol tribute (warhol.py).

Her own face, four times, in four loud flat colors, like a silkscreen print on a
gallery wall: each copy gets a bright background, one ink color for her eyes and
mouth, a darker middle tone, and an ink "shadow" printed a little off-register,
the way real silkscreens slip. Nothing copied from any artwork: it's her face,
posterized. A fame spotlight adds a marquee with chasing bulbs where the four
copies meet: "FAMOUS FOR 15 MINUTES", the star's name, and the time left.

Face message (from the voice node):
    pop:<seconds>            the four-color portrait for that long (at most 15 min)
    pop:<seconds>:<STAR>     plus the marquee: STAR is famous until then
    pop:off                  back to her usual self

Red Alert and the fireside room win (face_model decides that). Nothing new starts
(games, doodles) while it's up, so the star keeps the whole wall.
"""
from __future__ import annotations

import re
import time
from typing import Optional

MAX_SECONDS = 15 * 60.0
ON_SECONDS = 60.0
BOW_SECONDS = 8.0          # the last seconds of fame: "That's 15 minutes!"
SCALE = 0.44               # each copy is 44% of the screen, so the status line fits below

# (background, middle tone, ink, off-register shadow)
PRINTS = (
    ((255, 84, 164), (128, 24, 84), (255, 236, 64), (0, 196, 228)),     # hot pink, yellow ink
    ((0, 188, 222), (0, 86, 118), (255, 72, 150), (255, 236, 64)),      # cyan, pink ink
    ((255, 214, 0), (196, 112, 0), (36, 56, 196), (255, 84, 164)),      # yellow, blue ink
    ((255, 122, 36), (142, 48, 0), (124, 255, 204), (120, 60, 200)),    # orange, mint ink
)
GUTTER = (12, 12, 16)
MARQUEE = (22, 18, 30)
MARQUEE_EDGE = (255, 200, 60)
BULB_ON = (255, 238, 150)
BULB_OFF = (110, 84, 40)
GOLD = (255, 204, 64)
CREAM = (250, 244, 228)


def parse_face_message(value: str, now: Optional[float] = None):
    """'pop:900:RAIN GAUGE' -> (until, 'RAIN GAUGE'); 'pop:60' -> (until, ''); 'off' -> (0, '').
    None = not understood."""
    now = time.time() if now is None else now
    v = (value or "").strip()
    secs, _, star = v.partition(":")
    secs = secs.strip().lower()
    if secs in ("off", "0"):
        return 0.0, ""
    if secs in ("", "on"):
        t = ON_SECONDS
    else:
        try:
            t = float(secs)
        except ValueError:
            return None
        if t != t:          # NaN
            return None
    star = re.sub(r"[^A-Z0-9 '!.-]", "", star.upper()).strip()[:14]
    return now + max(0.0, min(MAX_SECONDS, t)), star


def _tone(color, bg_key) -> int:
    """0 = background, 1 = middle tone, 2 = ink, by how bright the color is."""
    if tuple(color[:3]) == bg_key:
        return 0
    lum = 0.3 * color[0] + 0.59 * color[1] + 0.11 * color[2]
    if lum < 38:
        return 0
    return 1 if lum < 100 else 2


class PrintCanvas:
    """Wraps the real canvas: moves and shrinks every shape into one quarter of the
    screen and prints it in that quarter's colors. Text is left out (the status line
    is drawn once, full size, on the real canvas)."""

    def __init__(self, c, ox: float, oy: float, scale: float, inks, bg_key, size=(0.0, 0.0)):
        self.c, self.ox, self.oy, self.s = c, ox, oy, scale
        self.W, self.H = size
        self.inks, self.bg_key = inks, tuple(bg_key)
        self.off = max(2.0, 7 * scale)           # how far the shadow slipped

    def _col(self, color):
        bg, mid, ink, _ = self.inks
        return (bg, mid, ink)[_tone(color, self.bg_key)]

    def _pt(self, p, d=0.0):
        return (self.ox + p[0] * self.s + d, self.oy + p[1] * self.s + d)

    def _rect(self, r, d=0.0):
        return (self.ox + r[0] * self.s + d, self.oy + r[1] * self.s + d, r[2] * self.s, r[3] * self.s)

    def _w(self, width):
        return max(1, int(round(width * self.s)))

    def _twice(self, color, draw):
        """The shadow first, a little off-register, then the ink itself."""
        tone = _tone(color, self.bg_key)
        if tone == 2:
            draw(self.inks[3], self.off)
        draw((self.inks[0], self.inks[1], self.inks[2])[tone], 0.0)

    # the canvas interface face_model uses
    def fill(self, color):
        self.c.rrect(self.inks[0], (self.ox, self.oy, self.W, self.H), 0)

    def rrect(self, color, rect, radius):
        self._twice(color, lambda col, d: self.c.rrect(col, self._rect(rect, d), radius * self.s))

    def ellipse(self, color, rect, width=0):
        self._twice(color, lambda col, d: self.c.ellipse(col, self._rect(rect, d), self._w(width) if width else 0))

    def arc(self, color, rect, start, stop, width):
        self._twice(color, lambda col, d: self.c.arc(col, self._rect(rect, d), start, stop, self._w(width)))

    def line(self, color, p1, p2, width):
        self._twice(color, lambda col, d: self.c.line(col, self._pt(p1, d), self._pt(p2, d), self._w(width)))

    def polyline(self, color, points, width):
        self._twice(color, lambda col, d: self.c.polyline(col, [self._pt(p, d) for p in points], self._w(width)))

    def polygon(self, color, points):
        self._twice(color, lambda col, d: self.c.polygon(col, [self._pt(p, d) for p in points]))

    def segments(self, color, pairs, width):
        self._twice(color, lambda col, d: self.c.segments(
            col, [(self._pt(a, d), self._pt(b, d)) for a, b in pairs], self._w(width)))

    def pixels(self, img, src, dst, alpha=1.0):
        self.c.pixels(img, src, self._rect(dst), alpha)

    def text(self, txt, pos, size, color):
        pass

    def measure(self, txt, size):
        return self.c.measure(txt, size)


def quarters(w: float, h: float):
    """Where the four copies go: a 2 x 2 grid above the status line."""
    qw, qh = w * SCALE, h * SCALE
    x0 = (w - 2 * qw) / 2
    return [(x0 + col * qw, row * qh, qw, qh) for row in (0, 1) for col in (0, 1)]


def draw_grid(c, w: float, h: float, draw_face, background) -> None:
    """draw_face(canvas) draws her face at full size; each copy is printed in its quarter."""
    c.fill(background)
    gw = max(2, int(h * 0.008))
    for (x, y, qw, qh), inks in zip(quarters(w, h), PRINTS):
        pc = PrintCanvas(c, x, y, SCALE, inks, background, (qw, qh))
        pc.fill(background)
        draw_face(pc)
    x0, _, qw, qh = quarters(w, h)[0]
    c.rrect(GUTTER, (x0 + qw - gw / 2, 0, gw, 2 * qh), 0)       # the frames between the prints
    c.rrect(GUTTER, (x0, qh - gw / 2, 2 * qw, gw), 0)


def _clock(left: float) -> str:
    left = max(0, int(left + 0.999))
    return f"{left // 60}:{left % 60:02d}"


def draw_marquee(c, w: float, h: float, now: float, star: str, until: float) -> None:
    """A theater marquee where the four prints meet, bulbs chasing round it."""
    if not star:
        return
    bw, bh = w * 0.52, h * 0.18
    bx, by = (w - bw) / 2, h * SCALE - bh / 2
    c.rrect(MARQUEE_EDGE, (bx - 4, by - 4, bw + 8, bh + 8), h * 0.03)
    c.rrect(MARQUEE, (bx, by, bw, bh), h * 0.025)
    # the bulbs: every third one lit, marching round twice a second
    n_top = 14
    step = int(now * 4) % 3
    r = max(2.0, h * 0.007)
    spots = []
    for i in range(n_top):
        x = bx + bw * (i + 0.5) / n_top
        spots += [(x, by + h * 0.014), (x, by + bh - h * 0.014)]
    for i in range(1, 4):
        y = by + bh * i / 4
        spots += [(bx + h * 0.014, y), (bx + bw - h * 0.014, y)]
    for k, (x, y) in enumerate(spots):
        col = BULB_ON if k % 3 == step else BULB_OFF
        c.ellipse(col, (x - r, y - r, 2 * r, 2 * r))
    left = until - now
    if left <= BOW_SECONDS:
        lines = (("THAT'S 15 MINUTES!", 0.034, CREAM), ("Thank you,", 0.045, GOLD),
                 ("thank you!", 0.034, GOLD))
    else:
        lines = (("FAMOUS FOR 15 MINUTES", 0.03, CREAM), (star, 0.055, GOLD),
                 (_clock(left) + " to go", 0.03, CREAM))
    sizes = [max(12, int(h * k)) for _, k, _ in lines]
    y = by + (bh - sum(sizes) * 1.2) / 2
    for (txt, _, col), size in zip(lines, sizes):
        c.text(txt, ((w - c.measure(txt, size)) / 2, y), size, col)
        y += size * 1.2
