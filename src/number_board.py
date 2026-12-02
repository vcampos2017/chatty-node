"""
Chatty's Number Board, drawn by the face process (the numbers come from records.py).

While she runs the numbers, a board hangs over her head: a navy title strip
("CHATTY'S NUMBER BOARD", slide 1/3), then one big gold number with its unit, an arrow
(up / down / level) and a line that holds it up against history ("Warmest in 12 days").
Her gold finger points up at it, and her eyes glance up at the board. The bottom line
gets its own slide: one word, sometimes spelled out ("D-R-Y"). Her own design.

Face messages (from the voice node, see records.face_message):
    numbers:slide|<i>|<n>|<arrow>|<big>|<unit>|<label>|<line>
    numbers:verdict|<word>
    numbers:off            the board slides away a moment later
The board also goes away by itself SHOW_SECONDS after the last message (so a crash can't
leave it up), and never shows during a Red Alert.
"""
from __future__ import annotations

import time
from typing import Optional

SHOW_SECONDS = 40.0
OFF_GRACE = 2.5
SLIDE_IN = 0.35        # seconds for a new slide to drop in

NAVY = (24, 40, 86)
SLATE = (14, 20, 38)
EDGE = (70, 110, 190)
GOLD = (255, 204, 64)
WHITE = (236, 240, 248)
SOFT = (150, 170, 205)
UP = (110, 220, 140)
DOWN = (255, 120, 100)
LEVEL = (150, 190, 255)


def parse(value: str, now: Optional[float] = None) -> Optional[dict]:
    """A `numbers:` face message -> the board to show ({} = take it down), None = not understood."""
    now = time.time() if now is None else now
    parts = (value or "").strip().split("|")
    kind = parts[0].strip().lower()
    if kind == "off":
        return {}
    if kind == "verdict" and len(parts) >= 2:
        return {"kind": "verdict", "big": parts[1].strip()[:16], "since": now, "until": now + SHOW_SECONDS}
    if kind == "slide" and len(parts) >= 8:
        try:
            i, n = int(parts[1]), int(parts[2])
        except ValueError:
            return None
        arrow = parts[3].strip().lower()
        return {"kind": "slide", "i": max(0, min(9, i)), "n": max(0, min(9, n)),
                "arrow": arrow if arrow in ("up", "down", "level") else "",
                "big": parts[4].strip()[:8], "unit": parts[5].strip()[:6],
                "label": parts[6].strip()[:24], "line": parts[7].strip()[:30],
                "since": now, "until": now + SHOW_SECONDS}
    return None


def showing(board: Optional[dict], now: float) -> bool:
    return bool(board) and now < board.get("until", 0)


def _arrow(c, kind: str, x: float, y: float, s: float) -> None:
    """A chunky arrow in a box s wide, top-left at (x, y)."""
    if kind == "up":
        c.polygon(UP, [(x + s * 0.5, y), (x + s, y + s * 0.5), (x + s * 0.68, y + s * 0.5),
                       (x + s * 0.68, y + s), (x + s * 0.32, y + s), (x + s * 0.32, y + s * 0.5),
                       (x, y + s * 0.5)])
    elif kind == "down":
        c.polygon(DOWN, [(x + s * 0.5, y + s), (x + s, y + s * 0.5), (x + s * 0.68, y + s * 0.5),
                         (x + s * 0.68, y), (x + s * 0.32, y), (x + s * 0.32, y + s * 0.5),
                         (x, y + s * 0.5)])
    elif kind == "level":
        c.polygon(LEVEL, [(x + s, y + s * 0.5), (x + s * 0.5, y), (x + s * 0.5, y + s * 0.32),
                          (x, y + s * 0.32), (x, y + s * 0.68), (x + s * 0.5, y + s * 0.68),
                          (x + s * 0.5, y + s)])


def _fit(c, text: str, size: int, room: float, smallest: int) -> int:
    while size > smallest and c.measure(text, size) > room:
        size -= 1
    return size


def draw(c, w: float, h: float, board: dict, now: float, dim: float = 1.0) -> None:
    """The board over her head (top of the screen, above her eyes)."""
    def col(rgb):
        return tuple(int(v * dim) for v in rgb)

    drop = min(1.0, max(0.0, (now - board.get("since", now)) / SLIDE_IN))
    ease = 1 - (1 - drop) ** 3
    leaving = board.get("leaving")
    if leaving:
        ease *= max(0.0, min(1.0, (leaving - now) / OFF_GRACE))
    x, bw = w * 0.05, w * 0.70
    top_h, main_h = h * 0.052, h * 0.145
    y = h * 0.015 - (1 - ease) * (top_h + main_h + h * 0.03)
    # title strip
    c.rrect(col(EDGE), (x - 3, y - 3, bw + 6, top_h + main_h + 6), radius=h * 0.022)
    c.rrect(col(NAVY), (x, y, bw, top_h), radius=h * 0.018)
    tsize = max(10, int(h * 0.032))
    c.text("CHATTY'S NUMBER BOARD", (x + w * 0.015, y + (top_h - tsize * 1.1) / 2), tsize, col(GOLD))
    if board["kind"] == "slide" and board.get("n"):
        count = f"{board['i']}/{board['n']}"
    else:
        count = "BOTTOM LINE"
    c.text(count, (x + bw - w * 0.015 - c.measure(count, tsize), y + (top_h - tsize * 1.1) / 2), tsize, col(SOFT))
    # the slide itself
    my = y + top_h
    c.rrect(col(SLATE), (x, my, bw, main_h), radius=h * 0.018)
    big = board.get("big", "")
    if board["kind"] == "verdict":
        bsize = _fit(c, big, int(h * 0.11), bw * 0.9, 12)
        c.text(big, (x + (bw - c.measure(big, bsize)) / 2, my + (main_h - bsize * 1.15) / 2), bsize, col(GOLD))
        return
    bsize = _fit(c, big, int(h * 0.105), bw * 0.34, 12)
    bx = x + w * 0.02
    by = my + (main_h - bsize * 1.15) / 2
    c.text(big, (bx, by), bsize, col(GOLD))
    ux = bx + c.measure(big, bsize) + w * 0.006
    usize = max(10, int(h * 0.04))
    if board.get("unit"):
        c.text(board["unit"], (ux, by + bsize * 0.12), usize, col(GOLD))
        ux += c.measure(board["unit"], usize)
    if board.get("arrow"):
        s = main_h * 0.42
        _arrow(c, board["arrow"], ux + w * 0.012, my + main_h - s - main_h * 0.14, s)
        ux += s + w * 0.012
    # label and the history line on the right
    rx = max(ux + w * 0.02, x + bw * 0.42)
    room = x + bw - w * 0.015 - rx
    lsize = _fit(c, board.get("label", ""), max(10, int(h * 0.042)), room, 9)
    c.text(board.get("label", ""), (rx, my + main_h * 0.14), lsize, col(WHITE))
    line = board.get("line", "")
    nsize = _fit(c, line, max(10, int(h * 0.04)), room, 9)
    c.text(line, (rx, my + main_h * 0.55), nsize, col(GOLD if board.get("arrow") or line else SOFT))
