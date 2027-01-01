"""
Alan Turing's and Herman Hollerith's machines at work on Chatty's face (drawn by the face
process), for pioneers.py. Shown in the face's engine slot (engine_art.draw hands these two
kinds over), so the engine's rules apply: the whole screen, Red Alert and the fireside win.

  turing     A Turing machine, the imagined machine of his 1936 paper: a tape of squares, a
             read/write head and a table of six rules. It counts in binary by itself, one real
             step at a time (read, write, move), from a blank tape up to 31 (11111), then
             starts over. The rule in use glows; the count and the step number sit beside it.
  hollerith  His electric tabulator of the 1890 census: made-up punched cards (not real
             people: a fixed random seed) slide under the press, the pins come down, where
             there's a hole a pin reaches the mercury and that dial ticks up one, the bell
             rings ("DING!") and a lid of the sorting box opens for the card.

Our own drawings (nothing copied from a photo, a plan or a film). Her face watches from the
little window in the corner, like for Babbage's engines.
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, Optional, Tuple

try:
    import engine_art as ea
except ImportError:  # running from another folder
    from . import engine_art as ea  # type: ignore

KINDS = ("turing", "hollerith")

TAPE = (240, 232, 208)
TAPE_EDGE = (150, 136, 104)
HEAD = (70, 150, 210)
HEAD_DARK = (30, 70, 110)
OK_GREEN = (70, 170, 100)
BELL = (230, 70, 50)


# ----------------------------
# The Turing machine
# ----------------------------

# (state, read) -> (write, move, next state). "_" is a blank square.
RULES: List[Tuple[str, str, str, str, str]] = [
    ("ADD", "1", "0", "L", "ADD"),      # a 1 plus a carry: 0, carry on to the left
    ("ADD", "0", "1", "R", "BACK"),     # a 0 plus a carry: 1, done, head back to the right
    ("ADD", "_", "1", "R", "BACK"),     # a blank: a new 1 at the front
    ("BACK", "0", "0", "R", "BACK"),    # walk right over the number...
    ("BACK", "1", "1", "R", "BACK"),
    ("BACK", "_", "_", "L", "ADD"),     # ...to the blank after it, then add 1 again
]
CELLS = 15                  # squares shown
HOME = 11                   # the units square
MAX_COUNT = 31              # 11111, then it starts over
TURING_STEP = 0.45
TURING_FINALE = 6.0


def _rule(state: str, read: str) -> int:
    for j, r in enumerate(RULES):
        if r[0] == state and r[1] == read:
            return j
    raise KeyError((state, read))


def turing_run() -> List[dict]:
    """Every step from a blank tape until the count reaches MAX_COUNT. Each step: state, head,
    tape (before), rule index, count (increments finished before it)."""
    tape: Dict[int, str] = {}
    head, state, count = HOME, "ADD", 0
    steps = []
    while True:
        read = tape.get(head, "_")
        j = _rule(state, read)
        _, _, write, move, nxt = RULES[j]
        steps.append(dict(n=len(steps) + 1, state=state, head=head, tape=dict(tape), rule=j, count=count, read=read, write=write,
                          move=-1 if move == "L" else 1))
        if write == "_":
            tape.pop(head, None)
        else:
            tape[head] = write
        if j in (1, 2):
            count += 1
        head += -1 if move == "L" else 1
        state = nxt
        if count >= MAX_COUNT and state == "BACK" and tape.get(head, "_") == "_":
            steps.append(dict(n=len(steps) + 1, state=state, head=head, tape=dict(tape), rule=5, count=count, read="_", write="_",
                              move=-1, last=True))
            return steps


TURING_STEPS = turing_run()
TURING_CYCLE = len(TURING_STEPS) * TURING_STEP + TURING_FINALE


def tape_value(tape: Dict[int, str]) -> int:
    """The number written on the tape (the units square is HOME)."""
    return sum(1 << (HOME - k) for k, v in tape.items() if v == "1" and k <= HOME)


def turing_state(t: float):
    """(step dict, phase 0..1, tape shown, head position shown, count, finale?)."""
    t = t % TURING_CYCLE
    i = int(t // TURING_STEP)
    if i >= len(TURING_STEPS):
        last = TURING_STEPS[-1]
        return last, 1.0, last["tape"], float(last["head"]), last["count"], True
    s = TURING_STEPS[i]
    phase = (t % TURING_STEP) / TURING_STEP
    tape = dict(s["tape"])
    count = s["count"]
    if phase >= 0.4:                              # written
        if s["write"] == "_":
            tape.pop(s["head"], None)
        else:
            tape[s["head"]] = s["write"]
        if s["rule"] in (1, 2):
            count += 1
    move = 0.0 if phase < 0.6 or s.get("last") else (phase - 0.6) / 0.4
    return s, phase, tape, s["head"] + s["move"] * move, count, False


def draw_turing(c, w, h, now, start, draw_face, background):
    c.fill(background)
    ix, iy, iw, ih = ea._inset(c, w, h, draw_face, background)
    ea._titles(c, w, h, "A TURING MACHINE", "Alan Turing's 1936 idea: a tape, a head and six rules, counting in binary", ix)
    s, phase, tape, head, count, finale = turing_state(now - start)
    label = max(10, int(h * 0.03))

    # the tape, running off both edges (it never ends)
    cw = w * 0.94 / CELLS
    x0, ty, th = w * 0.03, h * 0.3, h * 0.12
    c.rrect(TAPE_EDGE, (0, ty - 3, w, th + 6), 0)
    reading = not finale and phase < 0.4
    for k in range(CELLS):
        x = x0 + k * cw
        lit = not finale and k == s["head"] and phase < 0.6
        c.rrect(ea.GOLD if lit and reading else (ea.BRASS_LIGHT if lit else TAPE), (x + 2, ty, cw - 4, th), 4)
        sym = tape.get(k, "")
        if sym:
            size = max(14, int(th * 0.7))
            ea._centered(c, sym, x + cw / 2, ty + th * 0.12, size, ea.INK)
    ea._centered(c, "the tape goes on forever both ways...", w / 2, ty + th + h * 0.012, label, ea.DIM_TEXT)

    # the head: a little blue box under its square, with the state it's in
    hx = x0 + head * cw + cw / 2
    hy = ty + th + h * 0.065
    c.polygon(HEAD, [(hx, ty + th + 2), (hx - cw * 0.3, hy), (hx + cw * 0.3, hy)])
    bw, bh = w * 0.13, h * 0.075
    c.rrect(HEAD_DARK, (hx - bw / 2 - 3, hy - 3, bw + 6, bh + 6), 8)
    c.rrect(HEAD, (hx - bw / 2, hy, bw, bh), 8)
    ea._centered(c, s["state"] if not finale else "DONE", hx, hy + bh * 0.2, ea._fit(c, "BACK", label + 4, bw * 0.9), ea.CREAM)

    # the table of rules
    rx, ry = w * 0.03, h * 0.61
    rsize = max(10, int(h * 0.027))
    c.text("RULES:  in state, reading  ->  write, move, next", (rx, ry - rsize * 1.5), rsize, ea.BRASS_LIGHT)
    for j, (st, rd, wr, mv, nx) in enumerate(RULES):
        col, row = j // 3, j % 3
        x, y = rx + col * w * 0.29, ry + row * rsize * 1.55
        line = f"{st:<4} {rd}  ->  {wr} {mv} {nx}"
        on = not finale and j == s["rule"]
        if on:
            c.rrect(ea.GLOW, (x - 4, y - 2, w * 0.27, rsize * 1.35), 4)
        c.text(line, (x, y), rsize, ea.INK if on else ea.CREAM)

    # the count, in both kinds of numbers
    px = w * 0.64
    big = max(18, int(h * 0.075))
    c.text("COUNTED", (px, h * 0.58), label, ea.BRASS_LIGHT)
    c.text(str(count), (px, h * 0.58 + label * 1.3), big, ea.GOLD)
    binary = bin(tape_value(tape))[2:]
    c.text("tape: " + binary, (px + w * 0.11, h * 0.58 + label * 1.3), max(11, int(h * 0.034)), ea.CREAM)
    c.text(f"step {s['n']}", (px + w * 0.11, h * 0.58 + label * 2.8),
           label, ea.DIM_TEXT)
    if finale:
        ea._centered(c, "11111 = 31! Back to a blank tape.", w * 0.8, h * 0.73, label, ea.GOLD)

    ea._caption(c, w, h, "An idea, not a gadget: his tape never ends. Every computer can do what this does.")


# ----------------------------
# Hollerith's tabulator
# ----------------------------

DIALS = ("PEOPLE", "MEN", "WOMEN", "CHILDREN", "BORN ABROAD", "FARMERS")
DRAWERS = ("CHILDREN", "FARMERS", "EVERYONE ELSE")
CARD_SECONDS = 2.0
CARDS = 60
ROWS, COLS = 12, 24


def make_cards(n: int = CARDS, seed: int = 1890) -> List[dict]:
    """Made-up people (a fixed seed), not anyone real. Each: the dials it adds to, its drawer,
    and its holes (row, col) on a 12 x 24 card."""
    rng = random.Random(seed)
    cards = []
    for _ in range(n):
        man = rng.random() < 0.5
        child = rng.random() < 0.35
        abroad = rng.random() < 0.15
        farmer = not child and rng.random() < 0.4
        age = rng.randint(0, 14) if child else rng.randint(15, 89)
        dials = ["PEOPLE", "MEN" if man else "WOMEN"]
        if child:
            dials.append("CHILDREN")
        if abroad:
            dials.append("BORN ABROAD")
        if farmer:
            dials.append("FARMERS")
        holes = [(0 if man else 1, 1), (age // 10, 4), (age % 10, 5)]
        if abroad:
            holes.append((3, 8))
        if farmer:
            holes.append((6, 12))
        holes += [(rng.randrange(ROWS), col) for col in (18, 19, 20, 22)]       # the district, and so on
        cards.append(dict(dials=dials, drawer=0 if child else (1 if farmer else 2), holes=holes))
    return cards


HOLLERITH_CARDS = make_cards()


def hollerith_state(t: float):
    """(card index, phase 0..1, dial counts so far)."""
    t = t % (CARDS * CARD_SECONDS)
    i = int(t // CARD_SECONDS)
    phase = (t % CARD_SECONDS) / CARD_SECONDS
    counts = {d: 0 for d in DIALS}
    for card in HOLLERITH_CARDS[:i + (1 if phase >= 0.45 else 0)]:
        for d in card["dials"]:
            counts[d] += 1
    return i, phase, counts


def _card(c, x, y, cw, ch, holes, glow):
    cut = ch * 0.16
    c.polygon(ea.CARD, [(x + cut, y), (x + cw, y), (x + cw, y + ch), (x, y + ch), (x, y + cut)])   # the cut corner
    for r in range(ROWS):
        for col in range(COLS):
            px, py = x + cw * (0.05 + 0.9 * (col + 0.5) / COLS), y + ch * (0.06 + 0.88 * (r + 0.5) / ROWS)
            if (r, col) in holes:
                d = min(cw / COLS, ch / ROWS) * 0.75
                c.ellipse(ea.GOLD if glow else ea.CARD_HOLE, (px - d / 2, py - d / 2, d, d))
            elif col % 2 == 0 and r % 2 == 0:
                c.ellipse((190, 172, 128), (px - 1, py - 1, 2, 2))


def _dial(c, cx, cy, r, value, name, lit, label):
    c.ellipse(ea.BRASS_DARK, (cx - r - 4, cy - r - 4, 2 * r + 8, 2 * r + 8))
    c.ellipse(ea.GLOW if lit else ea.CREAM, (cx - r, cy - r, 2 * r, 2 * r))
    for j in range(10):
        a = -math.pi / 2 + 2 * math.pi * j / 10
        c.line(ea.INK, (cx + r * 0.78 * math.cos(a), cy + r * 0.78 * math.sin(a)),
               (cx + r * 0.95 * math.cos(a), cy + r * 0.95 * math.sin(a)), 2)
    a = -math.pi / 2 + 2 * math.pi * (value % 100) / 100
    c.line(ea.INK, (cx, cy), (cx + r * 0.72 * math.cos(a), cy + r * 0.72 * math.sin(a)), 3)
    c.ellipse(ea.INK, (cx - 3, cy - 3, 6, 6))
    size = ea._fit(c, name, label, r * 2.6)
    ea._centered(c, name, cx, cy + r + 6, size, ea.GOLD if lit else ea.CREAM)
    ea._centered(c, str(value), cx, cy + r + 6 + size * 1.15, label, ea.CREAM)


def draw_hollerith(c, w, h, now, start, draw_face, background):
    c.fill(background)
    ix, iy, iw, ih = ea._inset(c, w, h, draw_face, background)
    ea._titles(c, w, h, "HOLLERITH'S TABULATOR", "The 1890 census: punched cards, pins, mercury and counting dials", ix)
    i, phase, counts = hollerith_state(now - start)
    card = HOLLERITH_CARDS[i]
    label = max(10, int(h * 0.028))

    # the press: a bed with mercury cups, a pin box that comes down on the card
    px, pw = w * 0.03, w * 0.38
    bed_y = h * 0.6
    c.rrect(ea.WOOD, (px, bed_y + h * 0.06, pw, h * 0.14), 6)
    c.rrect(ea.STEEL_DARK, (px + pw * 0.04, bed_y, pw * 0.92, h * 0.06), 4)
    cw, ch = pw * 0.84, h * 0.17
    slide_in = min(1.0, phase / 0.25)
    slide_out = max(0.0, (phase - 0.8) / 0.2)
    cx = px + pw * 0.08 + (1 - slide_in) * -pw * 0.9 + slide_out * pw * 1.2
    cy = bed_y - ch
    down = 0.0
    if 0.25 <= phase < 0.45:
        down = (phase - 0.25) / 0.2
    elif 0.45 <= phase < 0.6:
        down = 1.0
    elif 0.6 <= phase < 0.8:
        down = 1 - (phase - 0.6) / 0.2
    contact = 0.45 <= phase < 0.6
    if slide_out < 0.6:
        _card(c, cx, cy, cw, ch, set(card["holes"]), contact)
    box_h = h * 0.11
    box_y = cy - box_h - h * 0.1 * (1 - down) + h * 0.015 * down
    c.rrect(ea.STEEL_DARK, (px + pw * 0.02, h * 0.2, pw * 0.05, bed_y - h * 0.2), 0)          # the post
    c.rrect(ea.BRASS_DARK, (px + pw * 0.06, box_y - 3, pw * 0.88, box_h + 6), 6)
    c.rrect(ea.BRASS, (px + pw * 0.06, box_y, pw * 0.88, box_h), 6)
    hx, hy = px + pw * 0.94, box_y + box_h * 0.3                                              # the handle
    c.line(ea.STEEL, (hx, hy), (hx + pw * 0.12, hy - h * 0.06 * (1 - down) + h * 0.02), max(3, int(h * 0.012)))
    c.ellipse(ea.WOOD, (hx + pw * 0.12 - 7, hy - h * 0.06 * (1 - down) + h * 0.02 - 7, 14, 14))
    for col in range(0, COLS, 2):              # the pins under the box
        x = cx + cw * (0.05 + 0.9 * (col + 0.5) / COLS) if slide_out == 0 else px + pw * 0.1 + col * pw * 0.8 / COLS
        c.line(ea.STEEL, (x, box_y + box_h), (x, box_y + box_h + h * 0.012), 2)
    if contact:
        for r, col in card["holes"]:            # a pin through each hole, down to the mercury
            sx = cx + cw * (0.05 + 0.9 * (col + 0.5) / COLS)
            sy = cy + ch * (0.06 + 0.88 * (r + 0.5) / ROWS)
            c.line(ea.STEEL, (sx, box_y + box_h), (sx, sy), 2)
            c.line(ea.GOLD, (sx - 5, sy), (sx + 5, sy), 2)
        ea._centered(c, "DING!", px + pw / 2, h * 0.21, max(16, int(h * 0.06)), BELL)
    c.text("PRESS", (px + pw * 0.08, bed_y + h * 0.085), label, ea.BRASS_LIGHT)
    c.text("card " + str(i + 1), (px + pw * 0.6, bed_y + h * 0.085), label, ea.CREAM)

    # the sorting box: a lid opens for this card
    sx, sw = w * 0.44, w * 0.13
    top = h * 0.36
    dh = h * 0.13
    c.text("SORTER", (sx, top - label * 1.5), label, ea.BRASS_LIGHT)
    for j, name in enumerate(DRAWERS):
        y = top + j * (dh + h * 0.01)
        open_ = j == card["drawer"] and phase >= 0.5
        c.rrect(ea.GOLD if open_ else ea.WOOD, (sx, y, sw, dh), 6)
        c.rrect((110, 74, 44) if not open_ else (40, 26, 16), (sx + 4, y + 4, sw - 8, dh - 8), 4)
        if open_:                                # lid open: the card drops in
            drop = min(1.0, (phase - 0.5) / 0.4)
            c.rrect(ea.CARD, (sx + sw * 0.2, y + 6 + drop * dh * 0.25, sw * 0.6, dh * 0.18), 2)
        size = ea._fit(c, name, label, sw * 0.9)
        ea._centered(c, name, sx + sw / 2, y + dh * 0.62, size, ea.GOLD if open_ else ea.CREAM)

    # the counting dials
    r = h * 0.065
    for j, name in enumerate(DIALS):
        col, row = j % 3, j // 3
        dx = w * 0.655 + col * w * 0.12
        dy = h * 0.34 + row * h * 0.25
        lit = name in card["dials"] and 0.45 <= phase < 0.8
        _dial(c, dx, dy, r, counts[name], name, lit, label)

    ea._caption(c, w, h, "Made-up cards, not real people. The real 1890 machines had 40 dials and counted 62,622,250.")


def draw(c, w, h, now, kind, start, draw_face, background):
    (draw_hollerith if kind == "hollerith" else draw_turing)(c, w, h, now, start, draw_face, background)


def status(kind: str) -> str:
    return "Counting the 1890 census" if kind == "hollerith" else "Running a Turing machine"
