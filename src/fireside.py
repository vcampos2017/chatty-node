"""
The fireside room: a cozy place Chatty can go to (2026-12-24, Vincent asked).

"Hey Chatty, light the fire" and her face moves into a little pixel-art room: a stone
fireplace with a crackling fire, a mantel clock that keeps the real time, candles, a
window with the moon (and snow in winter), her own red armchair with a mug of cocoa,
and Tiny the tuxedo cat asleep on the rug. She sits in the armchair as a small screen
with her own eyes, so she still blinks, listens, talks and dozes off while she's there.
From December 1 to January 6 the room is decorated: a twinkling tree with presents, a
garland on the mantel, and a stocking for everyone in the network (Chatty, Rain,
Greenhouse, Lightning, Word Clock, Matrix, and a black-and-white one for Tiny).

Our own drawing (an original room inspired by old pixel-art holiday cards, nothing copied
from any of them). Drawn on a 160x96 picture (fractals.Pixels) that the canvas scales up
with crisp pixels; the fire is the classic "rising heat" pixel effect on a 24x22 grid.

Little extras: on Christmas Eve night a tiny sleigh crosses the moon now and then (led by
a red nose); on Christmas Day the stockings are full. The candles flicker; the clock's
pendulum swings; Tiny's tail twitches in his sleep.

Face messages (from the voice node or the panel):
    fireside            go sit by the fire (CHATTY_FIRESIDE_MINUTES, default 20)
    fireside:<minutes>  for that long (at most 120)
    fireside:off        the fire burns down and she comes back (a few seconds)
A tap leaves the room without waking her. Red Alert always wins (the room goes away).
When bored on a winter evening (Nov-Feb, 5-10 PM) she sometimes goes there on her own
(CHATTY_FIRESIDE_SHARE, 0.12; 10 minutes). The last minute the fire burns down to embers.

Voice (after words.normalize): "light the fire", "light the fireplace", "go sit by the fire",
"let's sit by the fireplace", "cozy fire", "warm up by the fire", "fireplace room" ->
she goes; "put out the fire", "leave the fire", "go back to your face" -> she comes back;
"who are the stockings for?" -> she names them. While she's there: "mute the music", "quiet please"
-> silent for this visit; "play the music" / "sounds on" -> back (the sounds: fireside_sound.py).
CHATTY_FIRESIDE=0 turns it off.
CHATTY_FORCE_HOLIDAY=1 / 0 to test the decorations. Preview: python3 scripts/preview_fireside.py
"""
from __future__ import annotations

import math
import os
import random
import re
import time
from typing import Optional, Tuple

try:
    from fractals import Pixels
except ImportError:  # running from another folder
    from .fractals import Pixels  # type: ignore

ENABLED = os.getenv("CHATTY_FIRESIDE", "1") != "0"
MINUTES = float(os.getenv("CHATTY_FIRESIDE_MINUTES", "20") or 20)
MAX_MINUTES = 120.0
SHARE = float(os.getenv("CHATTY_FIRESIDE_SHARE", "0.12") or 0)    # when bored on winter evenings
IDLE_MINUTES = 10.0
EMBERS_SECONDS = 60.0     # the last minute the fire burns down
OFF_GRACE = 4.0           # "put out the fire": it dies down for a few seconds
FPS = 15

W, H = 160, 96            # the room, in pixels (800x480 = 5x)

# ---------------------------------------------------------------- what people say

LIGHT = re.compile(r"\b(light|start|build|make|lit|stoke|kindle) (up )?(the |a |your |us a |a cozy |a nice )?"
                   r"(cozy |nice |warm |little )?(fire|fireplace|hearth)\b"
                   r"|\b(sit|sitting|cozy up|curl up|warm up|relax|hang out|go|lets go|chill) "
                   r"(by|at|near|in front of|next to|to) (the |your )?(fire|fireplace|hearth)\b"
                   r"|\bfireplace room\b|\bfireside\b|\bcozy fire\b|\byule log\b"
                   r"|\b(go to|show me|take me to) your (cozy )?(room|fireplace|cozy room|cozy place)\b")
OUT = re.compile(r"\b(put out|douse|stop|turn off|blow out|end|close) (the |your )?(fire|fireplace)\b"
                 r"|\bput the fire out\b|\b(leave|get up from|come back from|come away from) (the |your )?(fire|fireplace|room)\b"
                 r"|\bgo back to your face\b")
STOCKINGS = re.compile(r"\b(who|whose|which).*\bstockings?\b|\bstockings? (are|is) for\b")
HUSH = re.compile(r"\b(mute|silence|quiet|hush|turn off|stop|no more|no|without|turn down|kill|cut)\b.*"
                  r"\b(the )?(music|carols?|sounds?|songs?|noise|crackl\w*|music box)\b"
                  r"|\b(mute|hush)( it| that| the fire| the fireplace)?\b|\bquiet please\b|\bbe quiet\b|\btoo loud\b")
SOUND_ON = re.compile(r"\b(turn on|play|start|unmute|bring back|turn up|put on)\b.*"
                      r"\b(the )?(music|carols?|sounds?|songs?|music box|crackl\w*)\b"
                      r"|\b(music|sounds?) (back )?on\b")
NOT_FIRE = re.compile(r"\b(fired|youre fired|fire alarm|fire truck|fire department|fire station|wildfire|"
                      r"on fire|forest fire|house fire|fire emergency|ceasefire|fire extinguisher)\b")


def asked(text: str, visiting: bool = False) -> Optional[str]:
    """'light' / 'out' / 'stockings', and while she's by the fire 'hush' / 'sound';
    None = not about her fireplace."""
    if not ENABLED:
        return None
    t = (text or "").lower().strip()
    if not t or NOT_FIRE.search(t):
        return None
    if visiting and SOUND_ON.search(t) and not re.search(r"\b(no|stop|mute|turn off|without)\b", t):
        return "sound"
    if visiting and HUSH.search(t):
        return "hush"
    if STOCKINGS.search(t) and holiday():
        return "stockings"
    if OUT.search(t):
        return "out"
    if LIGHT.search(t):
        return "light"
    return None


STOCKING_NAMES = ["Chatty", "Rain", "Greenhouse", "Lightning", "Word Clock", "Matrix", "Tiny"]

LIGHT_LINES = [
    "Ooh, cozy! Let me light the fire. Come sit with me.",
    "One crackly fire, coming right up. I saved you a spot on the rug.",
    "Fire's lit! I'm curling up in my armchair. Tiny beat me to the rug.",
    "Good idea. Nothing like a warm fire. Tell me if you need anything, I'll be right here.",
]
OUT_LINES = [
    "All right, I'll let the fire burn down. That was cozy.",
    "Embers it is. Thanks for sitting with me.",
    "I'll bank the coals and come back. Tiny's staying put, though.",
]
EVE_LINE = "It's Christmas Eve! I hung a stocking for every node, and one for Tiny. Keep an eye on the window."
DAY_LINE = "Merry Christmas! Look, the stockings are full. Even Tiny's."
HOLIDAY_LINE = "I decorated! There's a stocking for every node, and one for Tiny."


def stockings_line() -> str:
    names = STOCKING_NAMES[:-1]
    return ("There's one for me, " + ", ".join(names[1:-1]) + " and " + names[-1]
            + ". And the little black and white one is Tiny's, of course.")


HUSH_LINES = ["Shh, okay. Just the quiet glow now.", "Sure, I'll keep it quiet. The fire doesn't mind."]
SOUND_LINES = ["Okay, music box back on. Tiny approves.", "Sounds on! Crackle, tick, tock."]


def reply_for(kind: str, now: Optional[float] = None, rng: Optional[random.Random] = None) -> str:
    rng = rng or random
    if kind == "hush":
        return rng.choice(HUSH_LINES)
    if kind == "sound":
        return rng.choice(SOUND_LINES)
    if kind == "stockings":
        return stockings_line()
    if kind == "out":
        return rng.choice(OUT_LINES)
    d = time.localtime(time.time() if now is None else now)
    line = rng.choice(LIGHT_LINES)
    if d.tm_mon == 12 and d.tm_mday == 24:
        return line + " " + EVE_LINE
    if d.tm_mon == 12 and d.tm_mday == 25:
        return line + " " + DAY_LINE
    if holiday(now) and rng.random() < 0.5:
        return line + " " + HOLIDAY_LINE
    return line


def parse_face_message(value: str, now: Optional[float] = None) -> Optional[float]:
    """'fireside' / 'fireside:30' -> when she comes back; 'fireside:off' -> in a few s. None = not understood."""
    now = time.time() if now is None else now
    v = (value or "").strip().lower()
    if v in ("off", "0"):
        return now + OFF_GRACE
    if v in ("", "on"):
        return now + MINUTES * 60
    try:
        mins = float(v)
    except ValueError:
        return None
    if mins != mins or mins <= 0:   # NaN, or nothing
        return None
    return now + min(MAX_MINUTES, mins) * 60


def holiday(now: Optional[float] = None) -> bool:
    """Decorated from December 1 to January 6."""
    force = os.getenv("CHATTY_FORCE_HOLIDAY")
    if force in ("0", "1"):
        return force == "1"
    d = time.localtime(time.time() if now is None else now)
    return d.tm_mon == 12 or (d.tm_mon == 1 and d.tm_mday <= 6)


def snowy(now: float) -> bool:
    return time.localtime(now).tm_mon in (12, 1, 2) or holiday(now)


def cozy_evening(now: float) -> bool:
    """When she might go sit by the fire on her own: a winter evening."""
    d = time.localtime(now)
    return d.tm_mon in (11, 12, 1, 2) and 17 <= d.tm_hour < 22


# ---------------------------------------------------------------- colors

BG = (8, 10, 14)
WALL = (62, 36, 54)
WALL_LINE = (70, 42, 62)
RAIL = (112, 66, 40)
PANEL = (78, 46, 36)
PANEL_EDGE = (62, 36, 28)
FLOOR = (104, 64, 36)
FLOOR_LINE = (82, 50, 28)
STONE = [(124, 116, 106), (112, 106, 98), (134, 124, 112), (104, 98, 92)]
MORTAR = (80, 74, 70)
HEARTH = (146, 136, 124)
HEARTH_EDGE = (96, 90, 84)
SOOT = (30, 20, 18)
INSIDE = (18, 12, 10)
WOOD = (112, 64, 30)
WOOD_HI = (146, 90, 46)
WOOD_DK = (70, 38, 18)
LOG = (92, 54, 28)
LOG_END = (150, 104, 60)
EMBER = (255, 120, 30)
CREAM = (236, 226, 200)
BRASS = (214, 176, 80)
CANDLE = (196, 40, 46)
FLAME = (255, 214, 90)
FLAME_TIP = (255, 250, 210)
GARLAND = (40, 112, 54)
GARLAND_DK = (26, 80, 40)
BERRY = (220, 40, 50)
SKY = (16, 22, 52)
SKY_LOW = (26, 36, 74)
MOON = (246, 240, 210)
STAR = (200, 210, 255)
SNOW = (236, 242, 255)
FRAME = (206, 194, 170)
CURTAIN = (34, 86, 58)
CURTAIN_DK = (22, 60, 40)
CHAIR = (150, 38, 46)
CHAIR_DK = (110, 26, 34)
CHAIR_HI = (182, 60, 66)
BEZEL = (44, 48, 60)
BEZEL_HI = (70, 76, 92)
SCREEN = (8, 10, 14)
PUCK = (86, 90, 102)          # her body: shaped like her speakerphone
PUCK_TOP = (128, 134, 148)
GRILLE = (54, 57, 66)
LED = (70, 170, 255)
LIMB = (118, 124, 138)
BOOT = (236, 196, 96)
ANTENNA = (120, 126, 140)
YARN = (196, 64, 92)
YARN_HI = (236, 130, 160)
SCARF = (214, 46, 56)
MUG = (232, 232, 238)
COCOA = (110, 62, 38)
STEAM = (150, 140, 150)
RUG = (176, 128, 70)
RUG_EDGE = (132, 52, 44)
CAT = (22, 22, 26)
CAT_WHITE = (236, 236, 236)
CAT_PINK = (230, 150, 160)
TREE = (36, 120, 50)
TREE_DK = (24, 86, 38)
TREE_HI = (64, 156, 70)
TRUNK = (96, 58, 30)
STAR_GOLD = (255, 220, 80)
LIGHTS = [(255, 70, 70), (255, 210, 70), (90, 160, 255), (110, 230, 120), (255, 120, 210)]
SHELF = (98, 58, 32)
BOOKS = [(160, 50, 50), (60, 100, 160), (200, 170, 80), (70, 130, 80), (130, 80, 150), (190, 110, 60)]
SLEIGH = (8, 10, 22)
NOSE = (255, 60, 50)
Z_COLOR = (150, 170, 220)

# stockings: (color, cuff, toe) for Chatty, Rain, Greenhouse, Lightning, Word Clock, Matrix, Tiny
STOCKING_COLORS = [((232, 182, 64), CREAM, (200, 150, 40)),
                   ((70, 132, 226), CREAM, (50, 100, 190)),
                   ((70, 172, 84), CREAM, (50, 130, 60)),
                   ((150, 92, 214), CREAM, (255, 220, 80)),
                   ((200, 200, 206), (60, 60, 70), (150, 150, 160)),
                   ((222, 70, 160), CREAM, (90, 210, 230)),
                   ((26, 26, 30), CAT_WHITE, CAT_WHITE)]


def _mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return (int(a[0] + (b[0] - a[0]) * k), int(a[1] + (b[1] - a[1]) * k), int(a[2] + (b[2] - a[2]) * k))


# the fire's colors, from cool embers to white-hot
_KEYS = [(0, (18, 12, 10)), (4, (70, 10, 4)), (10, (150, 26, 6)), (18, (220, 74, 10)),
         (26, (250, 150, 30)), (32, (255, 214, 90)), (36, (255, 248, 214))]
FIRE_PALETTE = []
for _i in range(37):
    for (_a, _ca), (_b, _cb) in zip(_KEYS, _KEYS[1:]):
        if _a <= _i <= _b:
            FIRE_PALETTE.append(_mix(_ca, _cb, (_i - _a) / (_b - _a)))
            break
FIRE_PALETTE = [bytes(c) for c in FIRE_PALETTE]


# ---------------------------------------------------------------- the picture

class Paint:
    """A few drawing helpers on a W x H RGB bytearray."""

    def __init__(self, data: bytearray):
        self.d = data

    def px(self, x, y, col):
        x, y = int(x), int(y)
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            self.d[i:i + 3] = bytes(col)

    def rect(self, x, y, w, h, col):
        x0, y0, x1, y1 = max(0, int(x)), max(0, int(y)), min(W, int(x + w)), min(H, int(y + h))
        if x1 <= x0:
            return
        row = bytes(col) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * W + x0) * 3
            self.d[i:i + len(row)] = row

    def hline(self, x0, x1, y, col):
        self.rect(x0, y, x1 - x0 + 1, 1, col)

    def get(self, x, y):
        i = (int(y) * W + int(x)) * 3
        return tuple(self.d[i:i + 3])

    def line(self, x0, y0, x1, y1, col):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for k in range(n + 1):
            t = k / max(1, n)
            self.px(round(x0 + (x1 - x0) * t), round(y0 + (y1 - y0) * t), col)

    def ellipse(self, cx, cy, rx, ry, col):
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            dy = (yy - cy) / max(0.5, ry)
            if abs(dy) > 1:
                continue
            half = rx * math.sqrt(1 - dy * dy)
            self.hline(round(cx - half), round(cx + half), yy, col)


# where things are (pixels in the 160x96 room)
FIRE_X, FIRE_Y, FIRE_W, FIRE_H = 72, 47, 24, 23     # the fire grid, inside the opening
ARCH_X0, ARCH_X1, ARCH_CY, ARCH_R = 69, 99, 52, 15  # the opening: an arch over straight sides
FLOOR_Y = 74
CLOCK_CX, CLOCK_CY = 84, 19
CANDLES = (58, 109)
STOCKING_X = [55, 63, 71, 79, 87, 95, 103]
CHAIR_X, CHAIR_Y = 6, 50
YARN_X, YARN_Y = 92, 81
TREE_CX, TREE_TOP, TREE_BOTTOM = 139, 8, 68
WINDOW = (11, 11, 27, 30)    # x, y, w, h (the glass)
HEAD_X, HEAD_Y, HEAD_W, HEAD_H = 16, 51, 18, 12     # her head (her own screen), in the armchair
BODY_X, BODY_Y = 14, 65                             # her speakerphone-shaped body
PING_SECONDS = 2.5
NODE_COLORS = {"chatty": (232, 182, 64), "rain": (70, 132, 226), "greenhouse": (70, 172, 84),
               "lightning": (255, 220, 80), "wordclock": (220, 220, 226), "matrix": (222, 70, 160)}


def _in_arch(x, y) -> bool:
    if not (ARCH_X0 <= x <= ARCH_X1) or y > FLOOR_Y - 4:
        return False
    if y >= ARCH_CY:
        return True
    return (x - (ARCH_X0 + ARCH_X1) / 2) ** 2 + (y - ARCH_CY) ** 2 <= ARCH_R ** 2


def _tree_lights(rng):
    spots = []
    for k in range(26):
        y = rng.randint(TREE_TOP + 6, TREE_BOTTOM - 4)
        half = (y - TREE_TOP) * 0.31
        spots.append((TREE_CX + rng.uniform(-half + 1.5, half - 1.5), y, k % len(LIGHTS), rng.uniform(0, 6.3)))
    return spots


def build_room(holiday_on: bool, christmas: bool = False, seed: int = 7) -> bytearray:
    """The parts of the room that don't move, drawn once."""
    rng = random.Random(seed)
    data = bytearray(bytes(BG) * (W * H))
    p = Paint(data)
    # wall with soft stripes, a chair rail and paneling, then the floorboards
    p.rect(0, 0, W, 58, WALL)
    for x in range(3, W, 8):
        p.rect(x, 0, 1, 58, WALL_LINE)
    p.rect(0, 57, W, 2, RAIL)
    p.rect(0, 59, W, FLOOR_Y - 59, PANEL)
    for x in range(0, W, 20):
        p.rect(x + 2, 61, 16, FLOOR_Y - 63, PANEL_EDGE)
        p.rect(x + 3, 62, 14, FLOOR_Y - 65, PANEL)
    p.rect(0, FLOOR_Y, W, H - FLOOR_Y, FLOOR)
    for y in range(FLOOR_Y + 4, H, 5):
        p.hline(0, W - 1, y, FLOOR_LINE)
        off = (y * 7) % 23
        for x in range(off, W, 23):
            p.px(x, y - 2, FLOOR_LINE)
            p.px(x, y - 1, FLOOR_LINE)
    # the window: night sky, moon, stars, curtains
    wx, wy, ww, wh = WINDOW
    p.rect(wx - 4, wy - 5, ww + 8, 3, CURTAIN_DK)        # rod / valance
    p.rect(wx - 2, wy - 2, ww + 4, wh + 4, FRAME)
    for yy in range(wh):
        p.rect(wx, wy + yy, ww, 1, _mix(SKY, SKY_LOW, yy / wh))
    for _ in range(12):
        p.px(wx + rng.randrange(ww), wy + rng.randrange(wh - 8), STAR)
    p.ellipse(wx + 7, wy + 7, 3.5, 3.5, MOON)
    p.ellipse(wx + 9, wy + 6, 3, 3, SKY)                  # a crescent
    p.rect(wx, wy + wh - 4, ww, 4, (200, 210, 230))       # snowy ground (or pale light)
    p.rect(wx + ww // 2, wy, 1, wh, FRAME)                # the panes
    p.rect(wx, wy + wh // 2, ww, 1, FRAME)
    p.rect(wx - 2, wy + wh + 2, ww + 4, 2, WOOD_HI)       # sill
    for side in (wx - 6, wx + ww + 2):
        p.rect(side, wy - 3, 4, wh + 12, CURTAIN)
        p.rect(side + (0 if side < wx else 3), wy - 3, 1, wh + 12, CURTAIN_DK)
    # the fireplace: stones, the opening, the hearth, the mantel
    for y in range(30, FLOOR_Y):
        for x in range(54, 115):
            p.px(x, y, MORTAR)
    row = 0
    for y in range(31, FLOOR_Y, 4):
        x = 54 - (row % 2) * 3
        while x < 115:
            sw = rng.randint(4, 7)
            p.rect(max(54, x + 1), y, min(114, x + sw - 1) - max(54, x + 1) + 1, 3, rng.choice(STONE))
            x += sw
        row += 1
    for y in range(30, FLOOR_Y):
        for x in range(ARCH_X0 - 1, ARCH_X1 + 2):
            if _in_arch(x, y):
                p.px(x, y, INSIDE)
            elif _in_arch(x - 1, y) or _in_arch(x + 1, y) or _in_arch(x, y + 1):
                p.px(x, y, HEARTH_EDGE)                   # a rim around the opening
    for y in range(ARCH_CY - ARCH_R + 1, ARCH_CY + 4):      # soot at the top of the opening
        for x in range(ARCH_X0, ARCH_X1 + 1):
            if _in_arch(x, y) and (y - (ARCH_CY - ARCH_R)) < 6 - abs(x - 84) * 0.1:
                p.px(x, y, SOOT)
    p.rect(50, FLOOR_Y - 4, 68, 5, HEARTH)                # hearth
    p.hline(50, 117, FLOOR_Y + 1, HEARTH_EDGE)
    # andirons
    for ax in (75, 93):
        p.rect(ax, FLOOR_Y - 8, 1, 4, (40, 40, 44))
        p.rect(ax - 1, FLOOR_Y - 9, 3, 1, (60, 60, 66))
    p.rect(50, 27, 68, 3, WOOD)                           # mantel shelf
    p.hline(50, 117, 26, WOOD_HI)
    p.hline(51, 116, 30, WOOD_DK)
    for bx in (54, 112):                                  # brackets
        p.rect(bx, 31, 2, 3, WOOD_DK)
    # the mantel clock: a wooden case with a round top and a cream face
    p.rect(CLOCK_CX - 5, CLOCK_CY - 2, 11, 8, WOOD_DK)
    p.ellipse(CLOCK_CX, CLOCK_CY - 1, 5.5, 5, WOOD_DK)
    p.ellipse(CLOCK_CX, CLOCK_CY - 1, 4.5, 4, WOOD)
    p.rect(CLOCK_CX - 4, CLOCK_CY - 1, 9, 7, WOOD)
    p.ellipse(CLOCK_CX, CLOCK_CY - 1, 3.4, 3.4, CREAM)
    p.px(CLOCK_CX, CLOCK_CY - 4, BRASS)                     # twelve o'clock
    p.rect(CLOCK_CX - 2, CLOCK_CY + 3, 5, 3, INSIDE)          # the pendulum window
    p.rect(CLOCK_CX - 6, CLOCK_CY + 6, 13, 1, WOOD_HI)
    # candles (the flames move, drawn each frame)
    for cx in CANDLES:
        p.rect(cx - 1, 19, 3, 7, CANDLE)
        p.px(cx - 1, 19, (230, 80, 80))
        p.rect(cx - 2, 26, 5, 1, BRASS)
    # Chatty's armchair, the rug, the cocoa
    cx, cy = CHAIR_X, CHAIR_Y
    p.rect(cx + 3, cy, 32, 24, CHAIR_DK)                  # back
    p.rect(cx + 4, cy + 1, 30, 22, CHAIR)
    for bx in range(cx + 8, cx + 32, 7):                   # tufted buttons
        p.px(bx, cy + 6, CHAIR_DK)
        p.px(bx + 3, cy + 12, CHAIR_DK)
    p.rect(cx + 6, cy + 22, 26, 7, CHAIR_HI)              # seat cushion
    p.rect(cx, cy + 14, 7, 19, CHAIR_DK)                  # arms
    p.rect(cx + 31, cy + 14, 7, 19, CHAIR_DK)
    p.rect(cx + 1, cy + 14, 5, 3, CHAIR_HI)
    p.rect(cx + 32, cy + 14, 5, 3, CHAIR_HI)
    p.rect(cx + 1, cy + 28, 36, 8, CHAIR_DK)              # skirt
    p.rect(cx + 2, cy + 29, 34, 6, CHAIR)
    for lx in (cx + 3, cx + 33):
        p.rect(lx, cy + 36, 2, 3, WOOD_DK)
    p.ellipse(84, 82, 26, 5.5, RUG_EDGE)                   # a braided rug
    p.ellipse(84, 82, 24, 4.2, RUG)
    p.ellipse(84, 82, 17, 2.6, _mix(RUG, RUG_EDGE, 0.35))
    p.ellipse(84, 82, 12, 1.6, RUG)
    # Tiny's ball of yarn on the rug (he's on Chatty's lap, drawn each frame)
    yx, yy = YARN_X, YARN_Y
    p.ellipse(yx, yy, 2.6, 2.4, YARN)
    p.line(yx - 2, yy - 1, yx + 1, yy + 2, YARN_HI)
    p.line(yx - 1, yy - 2, yx + 2, yy + 1, YARN_HI)
    for k, (dx, dy) in enumerate(((-3, 2), (-4, 3), (-6, 3), (-7, 2), (-9, 2), (-10, 3))):
        p.px(yx + dx, yy + dy, YARN)                       # a loose strand trailing off
    if holiday_on:
        _decorate(p, rng, christmas)
    else:
        _bookshelf(p, rng)
    return data


def _decorate(p: Paint, rng, christmas: bool):
    # garland along the mantel with berries
    for x in range(50, 118):
        y = 28 + round(math.sin(x * 0.55))
        p.px(x, y, GARLAND)
        p.px(x, y + 1, GARLAND_DK if x % 3 else GARLAND)
        if x % 6 == 2:
            p.px(x, y - 1, GARLAND)
        if x % 9 == 4:
            p.px(x, y + 1, BERRY)
    # stockings, one for everyone
    for k, sx in enumerate(STOCKING_X):
        col, cuff, toe = STOCKING_COLORS[k]
        p.px(sx + 2, 31, BRASS)                            # the hook
        p.rect(sx, 32, 6, 2, cuff)
        p.rect(sx + 1, 34, 4, 6, col)
        p.rect(sx + 1, 40, 6, 3, col)
        p.rect(sx + 5, 40, 2, 3, toe)
        p.rect(sx + 1, 41, 1, 2, toe)                       # heel
        if k == 6:                                          # Tiny's: a white paw print
            p.px(sx + 3, 37, CAT_WHITE)
            p.px(sx + 2, 36, CAT_WHITE)
            p.px(sx + 4, 36, CAT_WHITE)
        elif k == 3:                                        # Lightning's: a little bolt
            p.px(sx + 3, 35, (255, 220, 80))
            p.px(sx + 2, 36, (255, 220, 80))
            p.px(sx + 3, 37, (255, 220, 80))
        if christmas:                                       # full on Christmas Day
            p.rect(sx, 32, 6, 1, cuff)
            p.px(sx + 1, 30, (220, 40, 50))                 # a candy cane peeking out
            p.px(sx + 1, 31, CREAM)
            p.px(sx + 2, 29, (220, 40, 50))
            p.px(sx + 4, 31, rng.choice(LIGHTS))            # and a present
            p.px(sx + 4, 30, rng.choice(LIGHTS))
    # the tree: stacked tiers, a trunk and a skirt
    for y in range(TREE_TOP + 2, TREE_BOTTOM):
        tier = (y - TREE_TOP) % 14
        half = (y - TREE_TOP) * 0.33 - (2.2 if tier < 3 and y > TREE_TOP + 12 else 0) + tier * 0.12
        x0, x1 = round(TREE_CX - half), round(TREE_CX + half)
        p.hline(x0, x1, y, TREE)
        p.hline(x0, x0 + max(1, (x1 - x0) // 4), y, TREE_DK)
        if tier == 13 or y % 3 == 0:
            p.px(x1, y, TREE_HI)
            p.px(x0 - 1, y + 1, TREE_DK)
    p.rect(TREE_CX - 2, TREE_BOTTOM, 5, 4, TRUNK)
    p.ellipse(TREE_CX, TREE_BOTTOM + 4, 16, 2.5, (180, 36, 44))
    for k in range(-14, 15, 4):
        p.px(TREE_CX + k, TREE_BOTTOM + 4, CREAM)
    # ornaments
    for _ in range(9):
        y = rng.randint(TREE_TOP + 10, TREE_BOTTOM - 4)
        half = (y - TREE_TOP) * 0.3 - 2
        x = round(TREE_CX + rng.uniform(-half, half))
        col = rng.choice([(200, 40, 60), (70, 110, 220), (210, 170, 60), (180, 70, 200)])
        p.rect(x, y, 2, 2, col)
        p.px(x, y, _mix(col, (255, 255, 255), 0.5))
    # presents
    for bx, bw, bh, col, rib in ((121, 9, 6, (60, 110, 210), (240, 210, 90)),
                                 (131, 6, 4, (210, 60, 70), CREAM),
                                 (145, 10, 7, (70, 160, 90), (220, 60, 70)),
                                 (150, 6, 4, (230, 190, 70), (200, 40, 60))):
        y = FLOOR_Y + 3 - bh
        p.rect(bx, y, bw, bh, col)
        p.rect(bx + bw // 2, y, 1, bh, rib)
        p.rect(bx, y + bh // 2, bw, 1, rib)
        p.px(bx + bw // 2 - 1, y - 1, rib)
        p.px(bx + bw // 2 + 1, y - 1, rib)


def _bookshelf(p: Paint, rng):
    x0, y0, x1, y1 = 124, 16, 154, FLOOR_Y
    p.rect(x0, y0, x1 - x0, y1 - y0, SHELF)
    p.rect(x0 + 2, y0 + 2, x1 - x0 - 4, y1 - y0 - 3, WOOD_DK)
    for sy in range(y0 + 14, y1 - 2, 14):
        p.rect(x0 + 2, sy, x1 - x0 - 4, 2, SHELF)
        x = x0 + 3
        while x < x1 - 4:
            bw = rng.randint(2, 3)
            bh = rng.randint(8, 11)
            p.rect(x, sy - bh, bw, bh, rng.choice(BOOKS))
            x += bw + (1 if rng.random() < 0.2 else 0)
    # a potted plant on top
    p.rect(x0 + 11, y0 - 5, 8, 5, (176, 96, 60))
    for k in range(7):
        p.px(x0 + 12 + k, y0 - 6 - (k % 3), TREE_HI)
        p.px(x0 + 13 + k // 2, y0 - 8 - (k % 2), TREE)


# ---------------------------------------------------------------- the room, animated

class Fireside:
    """Chatty's fireside room: call draw() each frame; until is when she comes back."""

    def __init__(self, now: float, until: float, rng: Optional[random.Random] = None):
        self.rng = rng or random.Random()
        self.started = now
        self.until = until
        self.leaving = False
        self.pic = Pixels(W, H, BG, smooth=False)
        self.heat = [[0] * FIRE_W for _ in range(FIRE_H)]
        self.sparks = []          # [x, y, life]
        self.snow = [[self.rng.uniform(0, WINDOW[2]), self.rng.uniform(0, WINDOW[3]), self.rng.uniform(2, 5)]
                     for _ in range(14)]
        self.lights = _tree_lights(random.Random(11))
        self._base = None         # (key, [bytearrays at a few glow levels])
        self.last_step = 0.0
        self.next_sleigh = now + self.rng.uniform(20, 60)
        self.sleigh_at = 0.0
        self.tail_at = now + 3.0
        self.kick_at = now + 4.0
        self.ping = None          # (node, when): a node just checked in; her antenna lights up
        for _ in range(30):       # start with a fire already going
            self._step_fire(1.0)

    # --- time
    def alive(self, now: float) -> bool:
        return now < self.until

    def leave(self, now: float) -> None:
        self.until = min(self.until, now + OFF_GRACE)
        self.leaving = True

    def strength(self, now: float) -> float:
        """1 = a full fire; it burns down over the last minute (or the few seconds after "put it out")."""
        left = self.until - now
        span = OFF_GRACE if self.leaving else EMBERS_SECONDS
        if left >= span:
            return 1.0
        return max(0.0, left / span)

    def ping_from(self, node: str, now: float) -> None:
        """A node's heartbeat came in (fireside:ping:<node>): her antenna glows its color."""
        self.ping = ((node or "").strip().lower()[:20], now)

    def status(self, now: float) -> str:
        return "By the fire - tap to leave" if self.strength(now) > 0.2 else "The fire is burning down"

    # --- the fire
    def _step_fire(self, strength: float):
        rnd = self.rng.random
        heat = self.heat
        src = int(36 * min(1.0, 0.25 + 0.75 * strength))
        bottom = heat[-1]
        mid = (FIRE_W - 1) / 2
        for x in range(FIRE_W):
            off = abs(x - mid) / mid                 # hottest in the middle, over the logs
            v = src - int(off * off * 26)
            bottom[x] = max(0, v - (4 if rnd() < 0.25 else 0))
        for y in range(FIRE_H - 1):
            row, below = heat[y], heat[y + 1]
            for x in range(FIRE_W):
                r = rnd()
                sx = x + (1 if r < 0.2 else -1 if r < 0.4 else 0)    # flames lick sideways
                if 0 <= sx < FIRE_W:
                    v = below[sx] - (1 if r < 0.66 else 2 if r < 0.95 else 4)
                else:
                    v = 0
                row[x] = v if v > 0 else 0
        if strength > 0.3 and rnd() < 0.25:
            self.sparks.append([FIRE_X + self.rng.uniform(6, FIRE_W - 6), FIRE_Y + FIRE_H - 8, 1.0])

    def _base_for(self, now: float):
        d = time.localtime(now)
        key = (holiday(now), d.tm_mon == 12 and d.tm_mday == 25)
        if self._base is None or self._base[0] != key:
            room = build_room(*key)
            self._base = (key, [_glow(room, k) for k in (0.0, 0.33, 0.66, 1.0)])
        return self._base[1]

    # --- drawing
    def draw(self, c, w: float, h: float, now: float, face=None) -> None:
        strength = self.strength(now)
        if now - self.last_step >= 1 / FPS - 0.005:
            self._step_fire(strength)
            self.last_step = now
        levels = self._base_for(now)
        flick = 0.5 + 0.3 * math.sin(now * 7.3) + 0.2 * math.sin(now * 12.9 + 1.3)
        glow = max(0.0, min(1.0, flick * strength))
        data = self.pic.data
        data[:] = levels[min(3, int(glow * 3.99))]
        p = Paint(data)
        self._draw_fire(p, strength, now)
        self._draw_window(p, now)
        self._draw_candles(p, now)
        self._draw_clock(p, now)
        if self._base[0][0]:
            self._draw_tree(p, now)
        self._draw_chatty(p, now, face)
        self.pic.version += 1
        scale = min(w / W, h / H)
        dw, dh = W * scale, H * scale
        fn = getattr(c, "pixels", None)
        if fn:
            fn(self.pic, (0, 0, W, H), ((w - dw) / 2, (h - dh) / 2, dw, dh))

    def _draw_fire(self, p: Paint, strength: float, now: float):
        pal = FIRE_PALETTE
        d = p.d
        for y in range(FIRE_H):
            row = self.heat[y]
            yy = FIRE_Y + y
            for x in range(FIRE_W):
                v = row[x]
                if v > 5 and _in_arch(FIRE_X + x, yy):
                    i = (yy * W + FIRE_X + x) * 3
                    d[i:i + 3] = pal[v]
        # the logs, glowing at the edges
        lx, ly = FIRE_X + 3, FLOOR_Y - 7
        p.rect(lx, ly, 18, 3, LOG)
        p.rect(lx + 2, ly - 2, 14, 2, LOG)
        p.px(lx, ly + 1, LOG_END)
        p.px(lx + 17, ly + 1, LOG_END)
        p.px(lx + 2, ly - 1, LOG_END)
        p.px(lx + 15, ly - 1, LOG_END)
        for k in range(6):
            if math.sin(now * (3 + k) + k * 2.1) > 0.2 - 0.6 * (1 - strength):
                p.px(lx + 2 + k * 3, ly + (k % 2) * 2 - 1, EMBER)
        # sparks rising out of the fire
        keep = []
        for s in self.sparks:
            s[1] -= 0.6
            s[0] += self.rng.uniform(-0.4, 0.4)
            s[2] -= 0.05
            if s[2] > 0 and _in_arch(round(s[0]), round(s[1])):
                p.px(round(s[0]), round(s[1]), _mix((255, 120, 30), (255, 240, 180), s[2]))
                keep.append(s)
        self.sparks = keep[-12:]

    def _draw_window(self, p: Paint, now: float):
        wx, wy, ww, wh = WINDOW
        if snowy(now):
            for f in self.snow:
                y = (f[1] + now * f[2]) % (wh - 4)
                x = (f[0] + math.sin(now * 0.7 + f[2]) * 1.5) % ww
                if round(x) != ww // 2 and round(y) != wh // 2:
                    p.px(wx + x, wy + y, SNOW)
        d = time.localtime(now)
        eve = d.tm_mon == 12 and d.tm_mday == 24 and d.tm_hour >= 18
        if eve and not self.sleigh_at and now >= self.next_sleigh:
            self.sleigh_at = now
        if self.sleigh_at:
            t = (now - self.sleigh_at) / 7.0
            if t >= 1:
                self.sleigh_at = 0.0
                self.next_sleigh = now + self.rng.uniform(90, 240)
            else:
                x = wx + ww + 2 - t * (ww + 18)
                y = wy + 9 - math.sin(t * math.pi) * 4
                self._sleigh(p, x, y)

    @staticmethod
    def _sleigh(p: Paint, x: float, y: float):
        wx, wy, ww, wh = WINDOW

        def dot(dx, dy, col=SLEIGH):
            xx, yy = round(x + dx), round(y + dy)
            if wx <= xx < wx + ww and wy <= yy < wy + wh - 4:
                p.px(xx, yy, col)
        for k in (0, 4):                                    # two reindeer, leaping
            dot(k, 0); dot(k + 1, 0); dot(k + 2, 0); dot(k, -1); dot(k, 1); dot(k + 2, 1)
        dot(-1, -1, NOSE)                                   # leading the way
        for dx in range(3, 10):
            dot(dx, -0 if dx < 8 else -1)                   # the reins
        for dx in range(8, 13):
            dot(dx, 1); dot(dx, 2)                          # the sleigh
        dot(12, 0); dot(8, 3); dot(12, 3)

    def _draw_candles(self, p: Paint, now: float):
        for k, cx in enumerate(CANDLES):
            sway = round(math.sin(now * 5.1 + k * 2) * 0.6)
            tall = 2 + (1 if math.sin(now * 9.7 + k) > 0.3 else 0)
            for dy in range(tall):
                p.px(cx + (sway if dy == tall - 1 else 0), 18 - dy, FLAME if dy < tall - 1 else FLAME_TIP)
            p.px(cx, 18, (255, 150, 40))

    def _draw_clock(self, p: Paint, now: float):
        d = time.localtime(now)
        cx, cy = CLOCK_CX, CLOCK_CY - 1
        m = d.tm_min * math.pi / 30
        hr = ((d.tm_hour % 12) + d.tm_min / 60) * math.pi / 6
        p.line(cx, cy, cx + math.sin(m) * 3, cy - math.cos(m) * 3, (40, 30, 24))
        p.line(cx, cy, cx + math.sin(hr) * 2, cy - math.cos(hr) * 2, (120, 30, 30))
        p.px(cx, cy, (40, 30, 24))
        swing = round(math.sin(now * math.pi) * 1.4)        # one swing a second
        p.px(cx + swing, CLOCK_CY + 5, BRASS)
        p.px(cx + swing // 2, CLOCK_CY + 4, (120, 100, 60))

    def _draw_tree(self, p: Paint, now: float):
        for x, y, k, phase in self.lights:
            on = math.sin(now * 1.8 + phase) > -0.35
            col = LIGHTS[(k + int(now / 6)) % len(LIGHTS)]
            p.px(round(x), y, col if on else _mix(col, TREE_DK, 0.7))
        tw = 0.5 + 0.5 * math.sin(now * 3)
        star = _mix(STAR_GOLD, (255, 255, 230), tw)
        sx, sy = TREE_CX, TREE_TOP
        for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1), (-1, 1), (1, 1)):
            p.px(sx + dx, sy + dy, star)
        if tw > 0.8:
            p.px(sx - 2, sy, star); p.px(sx + 2, sy, star); p.px(sx, sy - 2, star)

    def _antenna_color(self, now: float, col):
        """Soft glow in her own color; a node's color for a moment when it checks in."""
        if self.ping and 0 <= now - self.ping[1] < PING_SECONDS:
            k = 1 - (now - self.ping[1]) / PING_SECONDS
            node_col = NODE_COLORS.get(self.ping[0], (255, 255, 255))
            return _mix(_mix(col, WALL, 0.5), node_col, 0.4 + 0.6 * k)
        return _mix(col, WALL, 0.2 + 0.15 * math.sin(now * 1.3))

    def _draw_chatty(self, p: Paint, now: float, face=None):
        """Her, as a little robot: her own screen for a head (same eyes, same moods), a body like
        her speakerphone, stubby arms holding her cocoa, boots dangling off the cushion, a glowing
        antenna, her scarf, and Tiny curled up on her lap."""
        state = getattr(face, "state", "idle")
        col = tuple(getattr(face, "color", (225, 240, 236)))
        openness = getattr(face, "open", 1.0) * (1 - getattr(face, "blink", 0.0))
        gaze = getattr(face, "gaze", (0, 0))[0] + getattr(face, "drift", (0, 0))[0]
        gx = round(max(-1, min(1, gaze)))
        level = getattr(face, "level", 0.0)
        asleep = state in ("sleepy", "resting")
        love = state in ("love", "love_talk")
        talking = state.endswith("_talk") or state == "speaking"
        bob = 0 if asleep else round(0.5 + 0.5 * math.sin(now * 1.1))    # a little breathing bob
        hx, hy = HEAD_X, HEAD_Y + bob

        # her legs and boots, dangling off the front of the cushion; one kicks now and then
        if now >= self.kick_at + 1.0:
            self.kick_at = now + self.rng.uniform(4, 10)
        kick = 0 <= now - self.kick_at < 1.0 and not asleep
        for k, lx in enumerate((BODY_X + 7, BODY_X + 14)):
            swing = round(math.sin((now - self.kick_at) * 9)) if kick and k == 1 else 0
            for y in range(BODY_Y + 8, BODY_Y + 15):
                p.px(lx + (swing if y > BODY_Y + 12 else 0), y, LIMB)
            p.rect(lx - 1 + swing, BODY_Y + 15, 3, 2, BOOT)
            p.px(lx + 2 + swing, BODY_Y + 16, BOOT)

        # her body: a speakerphone puck, a blue light ring on top, a grille on the front
        bx, by = BODY_X, BODY_Y + bob
        p.ellipse(bx + 10.5, by + 1.5, 11, 2.5, PUCK_TOP)
        p.rect(bx, by + 2, 22, 6, PUCK)
        p.ellipse(bx + 10.5, by + 7.5, 11, 1.6, PUCK)
        for x in range(bx + 2, bx + 20):
            p.px(x, by + 2, LED if not talking or (x + int(now * 12)) % 4 else _mix(LED, (255, 255, 255), 0.6))
        for y in (by + 4, by + 6):
            for x in range(bx + 3 + (y % 2), bx + 19, 2):
                p.px(x, y, GRILLE)

        # the antenna, glowing at the tip
        ax = hx + HEAD_W // 2
        for y in range(hy - 4, hy):
            p.px(ax, y, ANTENNA)
        tip = self._antenna_color(now, col)
        p.rect(ax - 1, hy - 6, 2, 2, tip)
        if self.ping and 0 <= now - self.ping[1] < PING_SECONDS * 0.6:
            for dx, dy in ((-2, -5), (1, -5), (-1, -7), (0, -7)):
                p.px(ax + dx, hy + dy, _mix(tip, WALL, 0.5))

        # her head: her own screen, with her own eyes and moods
        p.rect(hx, hy, HEAD_W, HEAD_H, BEZEL)
        p.hline(hx + 1, hx + HEAD_W - 2, hy, BEZEL_HI)
        p.rect(hx + 1, hy + 1, HEAD_W - 2, HEAD_H - 2, SCREEN)
        ey = hy + 3
        for ex in (hx + 4 + gx, hx + HEAD_W - 7 + gx):
            if love:                                         # happy ^ ^ eyes
                p.px(ex, ey + 2, col); p.px(ex + 1, ey + 1, col); p.px(ex + 2, ey + 2, col)
            elif asleep or openness < 0.25:
                p.hline(ex, ex + 2, ey + 2, col)
            else:
                tall = max(2, round(4 * min(1.1, openness)))
                p.rect(ex, ey + 4 - tall, 3, tall, col)
                p.px(ex + 1, ey + 4 - tall, _mix(col, (255, 255, 255), 0.6))   # a glint
        my, mx = hy + 9, hx + HEAD_W // 2
        if talking and level > 0.08:
            p.rect(mx - 2, my - 1, 4, 1 + round(level * 1.6), col)
        elif state == "listening":
            p.rect(mx - 1, my - 1, 2, 2, col)
        elif state == "thinking" or asleep:
            p.hline(mx - 1, mx, my, col)
        else:                                                # a smile
            p.hline(mx - 2, mx + 1, my, col)
            p.px(mx - 3, my - 1, col)
            p.px(mx + 2, my - 1, col)
        if love:
            p.px(hx + 2, hy + 8, (255, 128, 178)); p.px(hx + HEAD_W - 3, hy + 8, (255, 128, 178))

        # her scarf at the neck, one end hanging down over her body
        for k in range(HEAD_W + 2):
            p.px(hx - 1 + k, hy + HEAD_H, SCARF if (k // 2) % 2 == 0 else CREAM)
            p.px(hx - 1 + k, hy + HEAD_H + 1, SCARF)
        for k in range(4):
            p.px(hx + 2, hy + HEAD_H + 2 + k, SCARF if k % 2 == 0 else CREAM)
            p.px(hx + 3, hy + HEAD_H + 2 + k, SCARF)

        # Tiny, curled up on her lap (his tail twitches in his sleep)
        self._draw_tiny(p, now, bx + 4, by + 5)

        # her stubby arms: one hugging Tiny, one holding her cocoa
        p.px(bx - 1, by + 3, LIMB); p.px(bx - 1, by + 4, LIMB); p.px(bx, by + 5, LIMB); p.px(bx + 1, by + 6, LIMB)
        rx = bx + 22
        p.px(rx, by + 4, LIMB); p.px(rx + 1, by + 3, LIMB); p.px(rx + 1, by + 2, LIMB)
        mx0, my0 = rx, by - 3 - (1 if talking and level > 0.5 else 0)
        if asleep:                                           # dozing: the mug rests on the arm of the chair
            mx0, my0 = CHAIR_X + 33, CHAIR_Y + 10
        p.rect(mx0, my0, 4, 4, MUG)
        p.rect(mx0 + 1, my0, 2, 1, COCOA)
        p.px(mx0 + 4, my0 + 1, MUG); p.px(mx0 + 4, my0 + 2, MUG)
        for k in range(3):                                   # steam
            y = (now * 3 + k * 2.5) % 7
            p.px(mx0 + 2 + round(math.sin(now * 2 + k + y) * 0.8), my0 - 1 - round(y),
                 _mix(STEAM, WALL, y / 7) if y > 4 else STEAM)

        if asleep:                                            # z's drifting up
            for k in range(2):
                t = ((now * 0.5) + k * 0.5) % 1.0
                zx, zy = hx + HEAD_W + 1 + round(t * 4), hy - round(t * 8)
                zc = _mix(Z_COLOR, WALL, t)
                p.hline(zx, zx + 2, zy, zc); p.px(zx + 1, zy + 1, zc); p.hline(zx, zx + 2, zy + 2, zc)

    def _draw_tiny(self, p: Paint, now: float, tx: int, ty: int):
        """Tiny the tuxedo cat, asleep in a curl: black, a white chest and paws, a pink nose."""
        p.ellipse(tx + 8, ty + 2, 6, 2.4, CAT)
        p.ellipse(tx + 2, ty + 1.5, 2.6, 2.3, CAT)              # head
        p.px(tx, ty - 1, CAT); p.px(tx + 4, ty - 1, CAT)       # ears
        p.px(tx, ty - 2, CAT); p.px(tx + 4, ty - 2, CAT)
        p.hline(tx, tx + 1, ty + 1, (100, 100, 108))          # sleepy eyes
        p.hline(tx + 3, tx + 4, ty + 1, (100, 100, 108))
        p.px(tx + 2, ty + 2, CAT_PINK)                         # nose
        p.px(tx + 1, ty + 3, CAT_WHITE); p.px(tx + 2, ty + 3, CAT_WHITE); p.px(tx + 3, ty + 3, CAT_WHITE)
        p.px(tx + 5, ty + 4, CAT_WHITE); p.px(tx + 7, ty + 4, CAT_WHITE)     # paws
        if now >= self.tail_at + 1.2:
            self.tail_at = now + self.rng.uniform(3, 9)
        up = 0 <= now - self.tail_at < 1.2 and math.sin((now - self.tail_at) * 8) > 0
        t0 = tx + 14
        p.px(t0, ty + 3, CAT)
        p.px(t0 + 1, ty + (2 if up else 3), CAT)
        p.px(t0 + 2, ty + (1 if up else 2), CAT)
        p.px(t0 + 2, ty + (0 if up else 1), CAT_WHITE if up else CAT)


def _glow(room: bytearray, k: float) -> bytearray:
    """A copy of the room warmed by the fire's light (k 0..1), strongest near the hearth."""
    out = bytearray(room)
    if k <= 0:
        return out
    cx, cy = (ARCH_X0 + ARCH_X1) / 2, FLOOR_Y - 6
    for y in range(28, H):
        for x in range(10, W - 10):
            dist = ((x - cx) / 62) ** 2 + ((y - cy) / 30) ** 2
            if dist >= 1 or _in_arch(x, y):
                continue
            a = (1 - dist) * 0.22 * k
            i = (y * W + x) * 3
            r, g, b = out[i], out[i + 1], out[i + 2]
            out[i] = min(255, int(r + (255 - r) * a * 0.9))
            out[i + 1] = min(255, int(g + (170 - g) * a * 0.6)) if g < 170 else g
            out[i + 2] = int(b * (1 - a * 0.4))
    return out


if __name__ == "__main__":
    import sys
    for line in sys.argv[1:] or ["light the fire", "put out the fire", "who are the stockings for"]:
        kind = asked(line)
        print(f"{line!r} -> {kind}: {reply_for(kind) if kind else '(not about the fire)'}")
