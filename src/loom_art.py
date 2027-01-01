"""
Joseph Marie Jacquard's loom at work on Chatty's face (drawn by the face process), for
jacquard.py. Shown in the face's engine slot (engine_art.draw hands this kind over), so the
engine's rules apply: the whole screen, Red Alert and the fireside win.

  jacquard  Seen from above, the way a weaver looks down at the loom:
            left    the chain of punched cards, laced together. One card for each pass of the
                    shuttle; the card at the needles glows where its holes are.
            middle  the loom: a row of hooks (a hole in the card lets its needle through and
                    the hook is lifted), the warp threads (lifted ones bright, the rest down),
                    the shuttle running the weft across under the lifted threads, the batten
                    beating it in, and the newest rows of cloth at the fell.
            right   the whole cloth so far, growing from the weaver's side up: first flowers
                    and leaves (Ada Lovelace's words), then a little woven portrait of Chatty
                    (his silk portrait took about 24,000 cards; hers takes 32).
            Two colors, honestly: gold warp shows where it was lifted over the blue weft.
            The design is real: every card is one row of it, and the cloth is what the cards say.

Our own drawings and designs (nothing copied from a photo, a plan or a real card set). Her face
watches from the little window in the corner, like for Babbage's engines.
"""
from __future__ import annotations

from typing import List, Tuple

try:
    import engine_art as ea
except ImportError:  # running from another folder
    from . import engine_art as ea  # type: ignore

KINDS = ("jacquard",)

WARP = (236, 196, 96)            # gold silk
WARP_DOWN = (120, 100, 60)
WEFT = (52, 78, 150)             # blue silk
WEFT_DARK = (30, 44, 88)
SHUTTLE = (150, 96, 50)
HOOK = (150, 160, 172)

PICK_SECONDS = 1.0               # one card, one pass of the shuttle
FINALE_SECONDS = 4.0

# "#" = a hole in that row's card = the warp thread is lifted = gold shows on top.
FLOWERS = [
    "########################",
    "#......................#",
    "#......................#",
    "#..#.......##.......#..#",
    "#.........####.........#",
    "#.......########.......#",
    "#......##########......#",
    "#......####..####......#",
    "#......###....###......#",
    "#......###....###......#",
    "#......####..####......#",
    "#......##########......#",
    "#.......########.......#",
    "#.........####.........#",
    "#..........##..........#",
    "#..........##..........#",
    "#..###.....##.....###..#",
    "#.#####....##....#####.#",
    "#.######...##...######.#",
    "#..######..##..######..#",
    "#....#####.##.#####....#",
    "#........######........#",
    "#..........##..........#",
    "#..........##..........#",
    "#...###....##....###...#",
    "#..#####...##...#####..#",
    "#....#####.##.#####....#",
    "#.......########.......#",
    "#..........##..........#",
    "#...################...#",
    "#......................#",
    "########################",
]


def _framed(inner: str) -> str:
    return "#...#" + inner + "#...#"


PORTRAIT = [
    "########################",
    "#......................#",
    "#........##..##........#",
    "#.......########.......#",
    "#........######........#",
    "#.........####.........#",
    "#..........##..........#",
    "#......................#",
    "#....##############....#",
    "#...##............##...#",
    _framed(".............."),
    _framed(".............."),
    _framed("...#......#..."),
    _framed("..###....###.."),
    _framed("..###....###.."),
    _framed("..###....###.."),
    _framed("..###....###.."),
    _framed("..###....###.."),
    _framed("...#......#..."),
    _framed(".............."),
    _framed("..#........#.."),
    _framed("...#......#..."),
    _framed("....######...."),
    _framed(".............."),
    _framed(".............."),
    "#...##............##...#",
    "#....##############....#",
    "#.........####.........#",
    "#.......########.......#",
    "#......................#",
    "#......................#",
    "########################",
]

DESIGNS: List[Tuple[str, List[str]]] = [("Flowers and leaves", FLOWERS), ("A portrait of me", PORTRAIT)]
THREADS = len(FLOWERS[0])
ROWS = len(FLOWERS)
DESIGN_SECONDS = ROWS * PICK_SECONDS + FINALE_SECONDS
CYCLE = DESIGN_SECONDS * len(DESIGNS)


def card(design: List[str], k: int) -> List[bool]:
    """Card k (0 = the first one woven): the design's rows from the bottom up, because the cloth
    grows from the weaver's side. True = a hole = that warp thread is lifted."""
    return [ch == "#" for ch in design[len(design) - 1 - k]]


def cloth(design: List[str], woven: int) -> List[List[bool]]:
    """The cloth after `woven` cards, top row first, as the design reads (rows not woven yet: None)."""
    rows: List = [None] * len(design)
    for k in range(woven):
        rows[len(design) - 1 - k] = card(design, k)
    return rows


def loom_state(t: float):
    """(design index, card index, phase 0..1, rows woven, finale?)."""
    t = t % CYCLE
    d = int(t // DESIGN_SECONDS)
    t -= d * DESIGN_SECONDS
    k = int(t // PICK_SECONDS)
    if k >= ROWS:
        return d, ROWS - 1, 1.0, ROWS, True
    phase = (t % PICK_SECONDS) / PICK_SECONDS
    return d, k, phase, k + (1 if phase >= 0.85 else 0), False


# the steps of one pick
def _lift(phase: float) -> float:
    """0..1, how far the chosen hooks are up."""
    if phase < 0.15:
        return 0.0
    if phase < 0.3:
        return (phase - 0.15) / 0.15
    if phase < 0.85:
        return 1.0
    return max(0.0, 1 - (phase - 0.85) / 0.15)


def _shuttle(phase: float) -> float:
    """0..1 across the warp (None-like -1 before it starts)."""
    if phase < 0.3:
        return -1.0
    return min(1.0, (phase - 0.3) / 0.4)


def _beat(phase: float) -> float:
    if phase < 0.7:
        return 0.0
    if phase < 0.85:
        return (phase - 0.7) / 0.15
    return max(0.0, 1 - (phase - 0.85) / 0.15)


def _runs(row: List[bool]):
    """(start, length, lifted?) for each run of the same thread state, to draw few rectangles."""
    out, i = [], 0
    while i < len(row):
        j = i
        while j < len(row) and row[j] == row[i]:
            j += 1
        out.append((i, j - i, row[i]))
        i = j
    return out


def _draw_row(c, x, y, cell_w, cell_h, row):
    for i, n, up in _runs(row):
        c.rrect(WARP if up else WEFT, (x + i * cell_w, y, n * cell_w, cell_h), 0)


def _card(c, x, y, cw, ch, holes, glow, faded):
    """A punched card: 2 rows of 12 hole places (24 threads)."""
    c.rrect((150, 134, 100) if faded else ea.CARD, (x, y, cw, ch), 3)
    half = THREADS // 2
    d = min(cw / (half + 1), ch / 3) * 0.62
    for j, hole in enumerate(holes):
        r, col = j // half, j % half
        px = x + cw * (col + 1) / (half + 1)
        py = y + ch * (r + 1) / 3
        if hole:
            c.ellipse(ea.GOLD if glow else ea.CARD_HOLE, (px - d / 2, py - d / 2, d, d))


def draw(c, w, h, now, kind, start, draw_face, background):
    c.fill(background)
    ix, iy, iw, ih = ea._inset(c, w, h, draw_face, background)
    ea._titles(c, w, h, "THE JACQUARD LOOM", "Joseph Marie Jacquard, 1804: punched cards choose which threads to lift", ix)
    d, k, phase, woven, finale = loom_state(now - start)
    name, design = DESIGNS[d]
    label = max(10, int(h * 0.028))
    top, bottom = h * 0.17, h * 0.78
    this = card(design, k)

    # left: the chain of cards, moving up one card at the start of each pick
    cx, cw = w * 0.03, w * 0.2
    ch = (bottom - top) / 7.6
    gap = ch * 0.22
    at = top + 3 * (ch + gap)                       # where the card at the needles sits
    shift = 0.0 if finale else (1 - min(1.0, phase / 0.15)) * (ch + gap)
    c.line(ea.CREAM, (cx + cw * 0.04, top), (cx + cw * 0.04, bottom), 1)       # the lacing
    c.line(ea.CREAM, (cx + cw * 0.96, top), (cx + cw * 0.96, bottom), 1)
    for j in range(-3, 4):
        kk = k + j
        if not 0 <= kk < ROWS:
            continue
        y = at + j * (ch + gap) + shift
        if y < top - 1 or y + ch > bottom + 1:
            continue
        reading = j == 0 and not finale
        if reading:
            c.rrect(ea.GLOW, (cx - 4, y - 4, cw + 8, ch + 8), 5)
        _card(c, cx, y, cw, ch, card(design, kk), reading and _lift(phase) > 0.5, j < 0 or finale)
    c.text("CARDS", (cx, top - label * 1.35), label, ea.BRASS_LIGHT)
    c.text(f"card {k + 1} of {ROWS}", (cx, bottom + label * 0.3), label, ea.CREAM)

    # middle: the loom from above
    lx, lw = w * 0.27, w * 0.4
    tw = lw / THREADS
    hook_y = top + h * 0.01
    fell = top + (bottom - top) * 0.55
    warp_top = hook_y + h * 0.07
    lift = 0.0 if finale else _lift(phase)
    c.rrect(ea.STEEL_DARK, (lx - 6, hook_y - h * 0.012, lw + 12, h * 0.01), 2)               # the griffe bar
    for j in range(THREADS):
        x = lx + (j + 0.5) * tw
        up = this[j] and not finale
        y = hook_y + (0 if not up else -h * 0.018 * lift)
        c.line(ea.GOLD if up and lift > 0.5 else HOOK, (x, y), (x, y + h * 0.035), 2)             # the hook
        c.arc(ea.GOLD if up and lift > 0.5 else HOOK, (x - tw * 0.22, y + h * 0.028, tw * 0.44, h * 0.02), 3.14, 6.28, 2)
    c.text("HOOKS", (lx, hook_y - h * 0.012 - label * 1.3), label, ea.BRASS_LIGHT)

    # the newest rows of cloth, at the fell, pushed toward the weaver as it grows
    cell = tw
    show = int((bottom - fell) // cell)
    for r in range(min(show, woven)):
        row = card(design, woven - 1 - r)
        _draw_row(c, lx, fell + r * cell, tw, cell, row)
    c.rrect(ea.BRASS_DARK, (lx - 6, fell - 2, lw + 12, 3), 0)

    # the weft going across (under the lifted threads), then the warp on top
    s = -1.0 if finale else _shuttle(phase)
    weft_y = fell - (bottom - top) * 0.12
    left_to_right = k % 2 == 0
    if s >= 0:
        sx = lx + (lw * s if left_to_right else lw * (1 - s))
        x0, x1 = (lx - 6, sx) if left_to_right else (sx, lx + lw + 6)
        c.line(WEFT, (x0, weft_y), (x1, weft_y), max(3, int(tw * 0.35)))
    for j in range(THREADS):
        x = lx + (j + 0.5) * tw
        up = this[j] and not finale and lift > 0
        c.line(WARP if up else WARP_DOWN, (x, warp_top), (x, fell), max(2, int(tw * (0.42 if up else 0.22))))
    if s >= 0:                                                                          # the shuttle boat
        sx = lx + (lw * s if left_to_right else lw * (1 - s))
        bl, bh = tw * 2.6, h * 0.03
        c.polygon(SHUTTLE, [(sx - bl, weft_y), (sx - bl * 0.5, weft_y - bh / 2), (sx + bl * 0.5, weft_y - bh / 2),
                            (sx + bl, weft_y), (sx + bl * 0.5, weft_y + bh / 2), (sx - bl * 0.5, weft_y + bh / 2)])
        c.ellipse(WEFT, (sx - bl * 0.3, weft_y - bh * 0.22, bl * 0.6, bh * 0.44))
    beat = 0.0 if finale else _beat(phase)
    by = weft_y - (bottom - top) * 0.1 + (fell - weft_y + (bottom - top) * 0.1) * beat
    c.rrect(ea.WOOD, (lx - 10, by - h * 0.012, lw + 20, h * 0.018), 3)                     # the batten
    step = "done!" if finale else ("the batten beats it in" if beat > 0 else
                                   ("the shuttle runs the weft" if s >= 0 else "the holes lift their hooks"))
    c.text(step, (lx + lw * 0.3, hook_y - h * 0.012 - label * 1.3), ea._fit(c, step, label, lw * 0.7), ea.CREAM)

    # right: the whole cloth so far
    px = w * 0.71
    size = min(w * 0.26 / THREADS, (bottom - top - h * 0.1) / ROWS)
    py = top + h * 0.1
    c.text("THE CLOTH", (px, py - label * 2.6), label, ea.BRASS_LIGHT)
    c.text(name if not finale else name + "!", (px, py - label * 1.35), ea._fit(c, name + "!", label, w * 0.27),
           ea.GOLD if finale else ea.CREAM)
    c.rrect(WEFT_DARK, (px - 3, py - 3, THREADS * size + 6, ROWS * size + 6), 3)
    for r, row in enumerate(cloth(design, woven)):
        if row is not None:
            _draw_row(c, px, py + r * size, size, size, row)

    if d == 1:
        ea._caption(c, w, h, "His silk portrait (1839) took about 24,000 cards. This one takes 32.")
    else:
        ea._caption(c, w, h, "A hole lifts a thread; no hole leaves it down. \"Flowers and leaves\", as Ada Lovelace put it.")


def status(kind: str) -> str:
    return "Weaving on Jacquard's loom"
