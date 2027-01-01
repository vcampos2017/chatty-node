"""
Babbage's engines at work on Chatty's face (drawn by the face process), for engines.py.

Two shows, both our own drawings in brass and ink (nothing copied from a photo or a plan):

  ada      The Analytical Engine, the way Babbage described it: a chain of punched operation
           cards, the Store (columns of number wheels, one per variable), the Mill (meshing
           gears) and a printed paper strip. It works out Bernoulli numbers B2, B4, B6 and B8,
           the problem of Ada Lovelace's Note G, with exact fractions. Every card is a real
           step of a textbook recurrence,
               B_m = -(1 / (m+1)) * sum of C(m+1, k) * B_k for k < m,
           not a copy of her table (hers has its own steps and variable plan).
           A caption says it plainly: designed, never built.
  babbage  The Difference Engine: three columns of figure wheels (the table, the 1st and the
           2nd difference) and a hand crank. Each turn adds the 1st difference into the table
           and the 2nd into the 1st, and the printer types the next number of n*n + n + 41
           (prime for n = 0 to 39; at n = 40 it hits 1681 = 41 x 41, and she points that out).

Chatty watches from a little window in the corner (her real face, shrunk), eyes in her
state color, talking along. The face decides priority: Red Alert and the fireside room win.

Face message (from the voice node):
    engine:<seconds>:ada | engine:<seconds>:babbage   (at most 5 minutes)
    engine:<seconds>:turing | engine:<seconds>:hollerith   (Alan Turing's and Herman Hollerith's
                                                           machines, drawn by pioneer_art.py)
    engine:<seconds>:jacquard   (Joseph Marie Jacquard's loom, drawn by loom_art.py)
    engine:off
"""
from __future__ import annotations

import math
import time
from fractions import Fraction
from math import comb
from typing import List, Optional, Tuple

MAX_SECONDS = 5 * 60.0
KINDS = ("ada", "babbage", "turing", "hollerith", "jacquard")   # turing/hollerith: pioneer_art.py; jacquard: loom_art.py

PAPER = (236, 226, 198)
INK = (46, 38, 30)
BRASS = (196, 150, 64)
BRASS_DARK = (112, 80, 30)
BRASS_LIGHT = (240, 204, 120)
STEEL = (120, 132, 146)
STEEL_DARK = (58, 66, 78)
CREAM = (250, 244, 228)
GOLD = (255, 204, 64)
GLOW = (255, 150, 60)
CARD = (214, 196, 150)
CARD_HOLE = (70, 56, 40)
WOOD = (74, 46, 28)
DIM_TEXT = (170, 160, 140)


def parse_face_message(value: str, now: Optional[float] = None):
    """'engine:120:ada' -> (until, 'ada'); 'off' -> (0, ''). None = not understood."""
    now = time.time() if now is None else now
    secs, _, kind = (value or "").strip().partition(":")
    secs, kind = secs.strip().lower(), kind.strip().lower() or "ada"
    if secs in ("off", "0"):
        return 0.0, ""
    if kind not in KINDS:
        return None
    try:
        t = float(secs) if secs not in ("", "on") else 120.0
    except ValueError:
        return None
    if t != t:
        return None
    return now + max(0.0, min(MAX_SECONDS, t)), kind


# ----------------------------
# The Analytical Engine's program
# ----------------------------

STORE = ("B0", "B1", "B2", "B4", "B6", "B8", "SUM", "TERM")
OP_SECONDS = 1.5
FINALE_SECONDS = 7.0


def _frac(v: Optional[Fraction]) -> str:
    if v is None:
        return ""
    return str(v.numerator) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"


def program() -> List[dict]:
    """The operation cards, in order. Each: sym, text, reads (columns), write (column), value."""
    known = {"B0": Fraction(1), "B1": Fraction(-1, 2)}
    ops = []
    for m in (2, 4, 6, 8):
        names = ["B0", "B1"] + [f"B{k}" for k in range(2, m, 2)]
        total = Fraction(0)
        for name in names:
            k = int(name[1:])
            c = comb(m + 1, k)
            term = c * known[name]
            ops.append(dict(sym="x", text=f"TERM = {c} x {name}", reads=(name,), write="TERM", value=term))
            total += term
            ops.append(dict(sym="+", text="SUM = SUM + TERM", reads=("SUM", "TERM"), write="SUM", value=total))
        b = total / -(m + 1)
        known[f"B{m}"] = b
        ops.append(dict(sym="/", text=f"B{m} = SUM / -{m + 1}", reads=("SUM",), write=f"B{m}", value=b,
                        prints=f"B{m} = {_frac(b)}"))
        ops.append(dict(sym="0", text="SUM = 0", reads=(), write="SUM", value=Fraction(0)))
    ops.pop()                  # no need to clear the sum after the last one
    return ops


PROGRAM = program()
CYCLE = len(PROGRAM) * OP_SECONDS + FINALE_SECONDS


def ada_state(t: float):
    """Where the program is t seconds in: (op index or None in the finale, phase 0..1,
    store values, printed lines)."""
    t = t % CYCLE
    i = int(t // OP_SECONDS)
    done = PROGRAM[:min(i, len(PROGRAM))]
    if i >= len(PROGRAM):
        idx, phase = None, (t - len(PROGRAM) * OP_SECONDS) / FINALE_SECONDS
    else:
        idx, phase = i, (t % OP_SECONDS) / OP_SECONDS
        if phase >= 0.8:                       # the result has reached the store
            done = PROGRAM[:i + 1]
    store = {"B0": Fraction(1), "B1": Fraction(-1, 2)}
    printed = []
    for op in done:
        store[op["write"]] = op["value"]
        if op.get("prints"):
            printed.append(op["prints"])
    return idx, phase, store, printed


# ----------------------------
# The Difference Engine's table
# ----------------------------

STEP_SECONDS = 2.4
LAST_N = 40                  # 40*40 + 40 + 41 = 1681 = 41 x 41: the first one that isn't prime


def poly(n: int) -> int:
    return n * n + n + 41


def is_prime(v: int) -> bool:
    if v < 2:
        return False
    return all(v % d for d in range(2, int(v ** 0.5) + 1))


def babbage_state(t: float):
    """(step, phase, table, d1, d2): step i turns f(i) into f(i+1); d1 = f(i+1) - f(i)."""
    cycle = LAST_N * STEP_SECONDS + 5.0
    t = t % cycle
    i = int(t // STEP_SECONDS)
    if i >= LAST_N:
        return LAST_N, 1.0, poly(LAST_N), 2 * LAST_N + 2, 2
    phase = (t % STEP_SECONDS) / STEP_SECONDS
    table = poly(i + 1) if phase >= 0.45 else poly(i)
    d1 = 2 * i + 4 if phase >= 0.9 else 2 * i + 2
    return i, phase, table, d1, 2


# ----------------------------
# Drawing helpers
# ----------------------------

def _lerp(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(int(a[j] + (b[j] - a[j]) * k) for j in range(3))


def _gear(c, cx, cy, r, teeth, angle, color, hub):
    pts = []
    n = teeth * 4
    for j in range(n):
        a = angle + 2 * math.pi * j / n
        rr = r if (j % 4) in (0, 1) else r * 0.84
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    c.polygon(color, pts)
    c.ellipse(hub, (cx - r * 0.55, cy - r * 0.55, r * 1.1, r * 1.1))
    for j in range(4):                              # spokes, so you can see it turn
        a = angle + j * math.pi / 2
        c.line(color, (cx, cy), (cx + r * 0.5 * math.cos(a), cy + r * 0.5 * math.sin(a)), max(1, int(r * 0.12)))
    c.ellipse(BRASS_LIGHT, (cx - r * 0.14, cy - r * 0.14, r * 0.28, r * 0.28))


def _centered(c, txt, cx, y, size, color):
    c.text(txt, (cx - c.measure(txt, size) / 2, y), size, color)


def _fit(c, txt, size, width):
    while size > 9 and c.measure(txt, size) > width:
        size -= 1
    return size


class InsetCanvas:
    """Moves and shrinks every shape into a little window (for her face in the corner)."""

    def __init__(self, c, ox, oy, scale):
        self.c, self.ox, self.oy, self.s = c, ox, oy, scale

    def _pt(self, p):
        return (self.ox + p[0] * self.s, self.oy + p[1] * self.s)

    def _rect(self, r):
        return (self.ox + r[0] * self.s, self.oy + r[1] * self.s, r[2] * self.s, r[3] * self.s)

    def _w(self, width):
        return max(1, int(round(width * self.s)))

    def fill(self, color):
        pass

    def rrect(self, color, rect, radius):
        self.c.rrect(color, self._rect(rect), radius * self.s)

    def ellipse(self, color, rect, width=0):
        self.c.ellipse(color, self._rect(rect), self._w(width) if width else 0)

    def arc(self, color, rect, start, stop, width):
        self.c.arc(color, self._rect(rect), start, stop, self._w(width))

    def line(self, color, p1, p2, width):
        self.c.line(color, self._pt(p1), self._pt(p2), self._w(width))

    def polyline(self, color, points, width):
        self.c.polyline(color, [self._pt(p) for p in points], self._w(width))

    def polygon(self, color, points):
        self.c.polygon(color, [self._pt(p) for p in points])

    def segments(self, color, pairs, width):
        self.c.segments(color, [(self._pt(a), self._pt(b)) for a, b in pairs], self._w(width))

    def pixels(self, img, src, dst, alpha=1.0):
        self.c.pixels(img, src, self._rect(dst), alpha)

    def text(self, txt, pos, size, color):
        pass                                          # captions stay full size, elsewhere

    def measure(self, txt, size):
        return self.c.measure(txt, size) * self.s


def _inset(c, w, h, draw_face, background):
    """Her face in a brass-framed window, top right."""
    s = 0.2
    iw, ih = w * s, h * s
    x, y = w - iw - w * 0.02, h * 0.02
    c.rrect(BRASS_DARK, (x - 4, y - 4, iw + 8, ih + 8), h * 0.02)
    c.rrect(background, (x, y, iw, ih), h * 0.015)
    draw_face(InsetCanvas(c, x, y, s))
    return x, y, iw, ih


def _titles(c, w, h, title, sub, right):
    size = _fit(c, title, max(14, int(h * 0.05)), right - w * 0.04)
    c.text(title, (w * 0.03, h * 0.025), size, GOLD)
    ssize = _fit(c, sub, max(11, int(h * 0.033)), right - w * 0.04)
    c.text(sub, (w * 0.03, h * 0.025 + size * 1.25), ssize, CREAM)


def _caption(c, w, h, txt):
    size = _fit(c, txt, max(11, int(h * 0.032)), w * 0.94)
    _centered(c, txt, w / 2, h * 0.815, size, DIM_TEXT)


# ----------------------------
# The Analytical Engine
# ----------------------------

def draw_ada(c, w, h, now, start, draw_face, background):
    c.fill(background)
    ix, iy, iw, ih = _inset(c, w, h, draw_face, background)
    _titles(c, w, h, "THE ANALYTICAL ENGINE", "Bernoulli numbers, the problem in Ada Lovelace's Note G (1843)", ix)
    idx, phase, store, printed = ada_state(now - start)
    op = PROGRAM[idx] if idx is not None else None

    # the chain of operation cards, sliding left into the reader
    band_y, band_h = h * 0.17, h * 0.085
    c.rrect(WOOD, (w * 0.02, band_y - h * 0.01, ix - w * 0.04, band_h + h * 0.02), h * 0.01)
    cw = w * 0.05
    slide = min(1.0, phase / 0.25) if op else 1.0
    reader_x = w * 0.2
    first = idx if idx is not None else len(PROGRAM)
    for j in range(-1, 10):
        k = first + j
        x = reader_x + (j + 1 - slide) * (cw + w * 0.008)
        if x < w * 0.025 or x + cw > ix - w * 0.025:
            continue
        lit = j == 0 and op is not None
        c.rrect(BRASS_LIGHT if lit else CARD, (x, band_y, cw, band_h), h * 0.006)
        sym = PROGRAM[k % len(PROGRAM)]["sym"] if k < len(PROGRAM) else ""
        for row in range(3):                       # its holes (a pattern per operation)
            for col in range(3):
                if (row * 3 + col + "x+/0".find(sym) + 1) % 3 == 0:
                    c.ellipse(CARD_HOLE, (x + cw * (0.2 + 0.25 * col), band_y + band_h * (0.18 + 0.27 * row),
                                          cw * 0.16, cw * 0.16))
    c.rrect(BRASS_DARK, (reader_x + cw + w * 0.004, band_y - h * 0.018, w * 0.006, band_h + h * 0.036), 0)

    # the Store: one column of number wheels per variable
    sx0, sx1 = w * 0.03, w * 0.55
    top, bottom = h * 0.32, h * 0.66
    col_w = (sx1 - sx0) / len(STORE)
    label_size = max(10, int(h * 0.03))
    _centered(c, "THE STORE", (sx0 + sx1) / 2, h * 0.27, label_size, BRASS_LIGHT)
    writing = op["write"] if op and 0.8 <= phase else None
    reading = op["reads"] if op and phase < 0.3 else ()
    for j, name in enumerate(STORE):
        cx = sx0 + col_w * (j + 0.5)
        glow = name == writing or name in reading
        if glow:
            c.rrect(GLOW, (cx - col_w * 0.42, top - h * 0.015, col_w * 0.84, bottom - top + h * 0.03), h * 0.012)
        c.rrect(STEEL_DARK, (cx - col_w * 0.06, top, col_w * 0.12, bottom - top), 0)        # the axle
        discs = 7
        for d in range(discs):
            y = top + (bottom - top) * (d + 0.5) / discs
            c.ellipse(BRASS_DARK, (cx - col_w * 0.34, y - h * 0.018, col_w * 0.68, h * 0.045))
            c.ellipse(BRASS if not glow else BRASS_LIGHT, (cx - col_w * 0.34, y - h * 0.024, col_w * 0.68, h * 0.042))
        _centered(c, name, cx, bottom + h * 0.012, label_size, GOLD if glow else CREAM)
        txt = _frac(store.get(name)) if name in store else "-"
        vsize = _fit(c, txt, max(10, int(h * 0.03)), col_w * 0.95)
        _centered(c, txt, cx, bottom + h * 0.012 + label_size * 1.2, vsize, CREAM if txt != "-" else DIM_TEXT)

    # the Mill: two meshing gears that turn while the operation runs
    mx, my = w * 0.655, h * 0.47
    r = h * 0.1
    busy = op is not None and 0.25 <= phase < 0.8
    turn = (now - start) * (2.4 if busy else 0.25)
    _centered(c, "THE MILL", mx + r * 0.45, h * 0.27, label_size, BRASS_LIGHT)
    _gear(c, mx, my, r, 12, turn, BRASS, BRASS_DARK)
    _gear(c, mx + r * 1.72, my + r * 0.55, r * 0.75, 9, -turn * 12 / 9 + 0.2, STEEL, STEEL_DARK)
    if op:
        ssize = max(16, int(h * 0.07))
        sym = {"x": "x", "+": "+", "/": "/", "0": "0"}[op["sym"]]
        _centered(c, sym, mx, my - ssize * 0.62, ssize, INK if busy else BRASS_DARK)
        tsize = _fit(c, op["text"], max(11, int(h * 0.036)), w * 0.3)
        _centered(c, op["text"], mx + r * 0.6, my + r * 1.55, tsize, GOLD if busy else CREAM)
        if phase >= 0.8:
            val = "= " + _frac(op["value"])
            _centered(c, val, mx + r * 0.6, my + r * 1.55 + tsize * 1.3, tsize, BRASS_LIGHT)
    else:
        tsize = max(11, int(h * 0.036))
        _centered(c, "B8 = -1/30", mx + r * 0.6, my + r * 1.55, tsize, GOLD)
        _centered(c, "Note G's number!", mx + r * 0.6, my + r * 1.55 + tsize * 1.3, tsize, CREAM)

    # the printed strip, under her window
    px, pw = ix + iw * 0.12, iw * 0.76
    py, ph = iy + ih + h * 0.04, h * 0.42
    c.rrect(PAPER, (px, py, pw, ph), h * 0.006)
    psize = max(10, int(h * 0.032))
    _centered(c, "PRINTED", px + pw / 2, py + h * 0.012, max(9, int(h * 0.025)), BRASS_DARK)
    for j, line in enumerate(printed):
        lsize = _fit(c, line, psize, pw * 0.9)
        _centered(c, line, px + pw / 2, py + h * 0.06 + j * psize * 1.5, lsize, INK)
    if idx is None and int(now * 2) % 2 == 0:
        _centered(c, "DONE", px + pw / 2, py + ph - psize * 1.5, psize, (170, 40, 30))

    _caption(c, w, h, "Babbage designed it; nobody ever built one. Ada called B8 \"B7\". Cards: a modern recipe.")


# ----------------------------
# The Difference Engine
# ----------------------------

def _wheel_column(c, cx, top, cell_h, width, value, old, k, label, glow, label_size, h):
    digits, olds = f"{value:04d}", f"{old:04d}"
    if glow:
        c.rrect(GLOW, (cx - width * 0.62, top - h * 0.015, width * 1.24, cell_h * 4 + h * 0.03), h * 0.012)
    c.rrect(STEEL_DARK, (cx - width * 0.08, top - h * 0.03, width * 0.16, cell_h * 4 + h * 0.06), 0)
    size = max(12, int(cell_h * 0.62))
    for j in range(4):                    # thousands at the top, units at the bottom
        y = top + j * cell_h
        c.rrect(BRASS_DARK, (cx - width / 2, y + cell_h * 0.08, width, cell_h * 0.84), cell_h * 0.2)
        c.rrect(BRASS, (cx - width / 2, y + cell_h * 0.04, width, cell_h * 0.8), cell_h * 0.2)
        c.rrect(BRASS_LIGHT, (cx - width / 2 + 3, y + cell_h * 0.1, width - 6, cell_h * 0.08), 2)
        new_d, old_d = digits[j], olds[j]
        if new_d != old_d and k < 1.0:     # the wheel rolls over: old digit fades, new one comes up
            _centered(c, old_d, cx, y + cell_h * 0.12 - k * cell_h * 0.2, size, _lerp(INK, BRASS, k))
            _centered(c, new_d, cx, y + cell_h * 0.32 - k * cell_h * 0.2, size, _lerp(BRASS, INK, k))
        else:
            _centered(c, new_d, cx, y + cell_h * 0.12, size, INK)
    _centered(c, label, cx, top + 4 * cell_h + h * 0.02, label_size, GOLD if glow else CREAM)


def draw_babbage(c, w, h, now, start, draw_face, background):
    c.fill(background)
    ix, iy, iw, ih = _inset(c, w, h, draw_face, background)
    _titles(c, w, h, "THE DIFFERENCE ENGINE", "n x n + n + 41, worked out only by adding", ix)
    i, phase, table, d1, d2 = babbage_state(now - start)
    label_size = max(10, int(h * 0.03))

    # the frame
    fx, fy, fw, fh = w * 0.04, h * 0.22, w * 0.5, h * 0.55
    c.rrect(WOOD, (fx, fy + fh - h * 0.03, fw, h * 0.03), 0)
    for x in (fx + w * 0.01, fx + fw - w * 0.02):
        c.rrect(STEEL_DARK, (x, fy, w * 0.012, fh), 0)
    c.rrect(STEEL_DARK, (fx, fy, fw, h * 0.012), 0)

    cell_h = h * 0.085
    top = fy + h * 0.05
    width = w * 0.08
    cols = [(fx + fw * 0.22, "TABLE"), (fx + fw * 0.5, "1st DIFF"), (fx + fw * 0.78, "2nd DIFF")]
    done = i >= LAST_N
    k1 = min(1.0, max(0.0, (phase - 0.15) / 0.3)) if not done else 1.0
    k2 = min(1.0, max(0.0, (phase - 0.6) / 0.3)) if not done else 1.0
    old_table = poly(i) if not done else table
    old_d1 = 2 * i + 2 if not done else d1
    adding1 = not done and 0.1 <= phase < 0.5
    adding2 = not done and 0.55 <= phase < 0.95
    _wheel_column(c, cols[0][0], top, cell_h, width, table, old_table if phase < 0.45 + 0.3 else table,
                  k1, cols[0][1], adding1, label_size, h)
    _wheel_column(c, cols[1][0], top, cell_h, width, d1, old_d1 if phase < 0.9 + 0.1 else d1,
                  k2, cols[1][1], adding1 or adding2, label_size, h)
    _wheel_column(c, cols[2][0], top, cell_h, width, d2, d2, 1.0, cols[2][1], adding2, label_size, h)
    # the "+" arrows between the columns, lit while that addition runs
    for (a, b), lit in (((0, 1), adding1), ((1, 2), adding2)):
        x = (cols[a][0] + cols[b][0]) / 2
        _centered(c, "+", x, top + cell_h * 1.6, max(16, int(h * 0.07)), GOLD if lit else BRASS_DARK)

    # the crank, one turn per step
    crx, cry = fx + fw + w * 0.05, fy + fh * 0.45
    r = h * 0.07
    turn = (i + (phase if not done else 0)) * 2 * math.pi
    c.rrect(STEEL_DARK, (fx + fw - w * 0.01, cry - h * 0.008, crx - fx - fw + w * 0.01, h * 0.016), 0)
    _gear(c, crx, cry, r, 10, turn, BRASS, BRASS_DARK)
    hx, hy = crx + r * 1.3 * math.cos(turn), cry + r * 1.3 * math.sin(turn)
    c.line(STEEL, (crx, cry), (hx, hy), max(2, int(h * 0.012)))
    c.ellipse(WOOD, (hx - h * 0.018, hy - h * 0.018, h * 0.036, h * 0.036))

    # what it has printed: the last rows of the table
    px, pw = ix + iw * 0.06, iw * 0.88
    py, ph = iy + ih + h * 0.04, h * 0.5
    c.rrect(PAPER, (px, py, pw, ph), h * 0.006)
    _centered(c, "n    n x n + n + 41", px + pw / 2, py + h * 0.012, _fit(c, "n    n x n + n + 41", max(9, int(h * 0.025)), pw * 0.94), BRASS_DARK)
    last = i if done else (i + 1 if phase >= 0.45 else i)
    rows = list(range(max(0, last - 7), last + 1))
    psize = max(10, int(h * 0.032))
    for j, n in enumerate(rows):
        v = poly(n)
        y = py + h * 0.055 + j * psize * 1.45
        c.text(f"{n:>2}", (px + pw * 0.08, y), psize, INK)
        c.text(str(v), (px + pw * 0.28, y), psize, INK)
        mark, col = ("prime", (30, 110, 60)) if is_prime(v) else (
            "41 x 41!" if v == 41 * 41 else "not prime", (170, 40, 30))
        msize = _fit(c, mark, max(9, int(psize * 0.8)), pw * 0.32)
        c.text(mark, (px + pw * 0.66, y + psize * 0.12), msize, col)

    if done:
        _caption(c, w, h, "1681 = 41 x 41: the first one that isn't prime. Euler spotted this formula in 1772.")
    else:
        _caption(c, w, h, "Babbage never finished it. London's Science Museum built No. 2 from his drawings in 1991.")


def _pioneer_art():
    try:
        import pioneer_art
    except ImportError:  # running from another folder
        from . import pioneer_art  # type: ignore
    return pioneer_art


def _loom_art():
    try:
        import loom_art
    except ImportError:  # running from another folder
        from . import loom_art  # type: ignore
    return loom_art


def draw(c, w, h, now, kind, start, draw_face, background):
    if kind == "jacquard":                      # Jacquard's loom
        _loom_art().draw(c, w, h, now, kind, start, draw_face, background)
        return
    if kind in ("turing", "hollerith"):         # Alan Turing's and Herman Hollerith's machines
        _pioneer_art().draw(c, w, h, now, kind, start, draw_face, background)
        return
    (draw_babbage if kind == "babbage" else draw_ada)(c, w, h, now, start, draw_face, background)


def status(kind: str) -> str:
    if kind == "jacquard":
        return _loom_art().status(kind)
    if kind in ("turing", "hollerith"):
        return _pioneer_art().status(kind)
    return "Turning Babbage's crank" if kind == "babbage" else "Running Ada's Note G"
