"""
Her own words on the Number Board (records.py): she writes the patter herself.

Vincent asked (2026-12-02) to give her the freedom to choose what she says when she runs
the numbers, with that energetic data-analyst charisma. So the facts stay in code and the
words are hers: records.py works out the numbers and which ones are records (it never
guesses), then her brain (the bigger brain on the VPS when it's up, else the Pi's own
model; never the paid cloud) writes an opener, one line per slide, a bottom line and one
word for the board. Free: no API costs.

Kept honest by checking every line before she says it (the Chatty Constitution, no
flattery):
  - every number in it must be one of that slide's real numbers (digits and number words);
  - "record", "highest", "longest"... only where records.py found one, never "ever",
    "all-time" or "in history" (her book only goes back so far);
  - no real person's name or channel: her own voice, inspired by a style, not a copy;
  - short enough to say (CHATTY_PATTER_WORDS, 30 words a line).
A line that fails is swapped for the plain template line; nothing she says is unchecked.

Timing: the Pi's model needs about a minute for this, so she writes ahead. Every 10 minutes
a background check looks at today's board; when the numbers changed (at most every 30
minutes) and she's been quiet a while, she writes the new patter. Asked when nothing fresh is
ready, she gives the bigger brain up to CHATTY_PATTER_WAIT (15 s), else the template words.

Settings (in /etc/chatty/secrets.env):
    CHATTY_PATTER=0          plain template words only
    CHATTY_PATTER_PI=0       never use the Pi's own model for it (bigger brain only)
    CHATTY_PATTER_WAIT=15    seconds she waits for the bigger brain when asked
    CHATTY_PATTER_WORDS=30   longest line, in words
Try it on the Pi:  python3 src/patter.py
"""
from __future__ import annotations

import os
import random
import re
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

ENABLED = os.getenv("CHATTY_PATTER", "1") != "0"
USE_PI = os.getenv("CHATTY_PATTER_PI", "1") != "0"


def _num(name: str, default: float, low: float, high: float) -> float:
    try:
        return min(high, max(low, float(os.getenv(name, str(default)))))
    except ValueError:
        return default


WAIT = _num("CHATTY_PATTER_WAIT", 15, 0, 60)
MAX_WORDS = int(_num("CHATTY_PATTER_WORDS", 30, 8, 60))
CHECK_EVERY = 10 * 60
REFRESH = 30 * 60
BACKGROUND_TIMEOUT = 120.0
MAX_TOKENS = 220

SYSTEM = (
    "You are Chatty, a cheerful home voice assistant on a Raspberry Pi. When you present numbers you have "
    "the energy of an excited TV data analyst: punchy, playful, a little dramatic about the numbers, always "
    "kind and always honest. Use your own words; never imitate or name any real person or TV channel. "
    "Use ONLY the numbers in the facts. Never call something a record, the highest or the longest unless "
    "the fact says so, and never say 'ever' or 'all-time'. No emojis. Each line under 25 words, for "
    "speaking aloud.")

NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
    "dozen": 12, "half": 0.5, "quarter": 0.25, "double": 2, "twice": 2, "triple": 3}
SUPERLATIVE = re.compile(r"\b(record\w*|highest|lowest|warmest|coldest|hottest|chilliest|wettest|driest|"
                         r"longest|shortest|most|least|biggest|smallest|best|worst)\b", re.I)
NEVER = re.compile(r"\b(ever|all[- ]time|in history|historic\w*|of all time|enten|harry|cnn|fox|msnbc)\b", re.I)
NUMBER = re.compile(r"(?<![A-Za-z])\d+(?:[.,]\d+)?")    # not the 2 in "CO2"


def numbers_in(text: str) -> List[float]:
    """Every number in the text: digits and number words ('twelve' -> 12)."""
    out = []
    for m in NUMBER.findall(text or ""):
        try:
            out.append(float(m.replace(",", "")))
        except ValueError:
            pass
    words = re.findall(r"[a-z]+", (text or "").lower())
    i = 0
    while i < len(words):
        w = words[i]
        if w in NUMBER_WORDS:
            v = float(NUMBER_WORDS[w])
            nxt = words[i + 1] if i + 1 < len(words) else ""
            if 20 <= v <= 90 and nxt in NUMBER_WORDS and 1 <= NUMBER_WORDS[nxt] <= 9:
                v += NUMBER_WORDS[nxt]        # "seventy-eight" is 78, not 70 and 8
                i += 1
            out.append(v)
        i += 1
    return out


def allowed_numbers(slide: dict) -> set:
    got = set()
    for field in ("big", "line", "said", "unit"):
        got.update(numbers_in(str(slide.get(field, ""))))
    return {round(v, 2) for v in got}


def _has_record(slide: dict) -> bool:
    return bool(SUPERLATIVE.search(slide.get("said", "")) or SUPERLATIVE.search(slide.get("line", "")))


def line_ok(text: str, allowed: set, superlatives: bool) -> bool:
    """Is this line safe to say? Only real numbers, no made-up records, short, her own voice."""
    t = (text or "").strip()
    if not t or len(t.split()) > MAX_WORDS or len(t) > 260:
        return False
    if NEVER.search(t) or (not superlatives and SUPERLATIVE.search(t)):
        return False
    if re.search(r"[*#<>{}\[\]_`|\\]", t):     # markdown or code bits: not for speaking
        return False
    return all(round(v, 2) in allowed or v == 1 for v in numbers_in(t))   # "this one!" is fine


def build_prompt(show: dict) -> str:
    lines = ["Today's Number Board facts:"]
    for i, s in enumerate(show["slides"], 1):
        lines.append(f"{i}. {s['label']}: {s['said']}")
    word, said = show["verdict"]
    ordinary = word == "STEADY"
    lines.append("Bottom line: " + ("an ordinary, steady day. Don't hype it." if ordinary
                                    else re.sub(r"^.*?(Bottom line: |The bottom line\? )", "", said)))
    lines.append("")
    lines.append("Write exactly these lines, nothing else:")
    lines.append("INTRO: <a short excited opener, no numbers>")
    for i in range(1, len(show["slides"]) + 1):
        lines.append(f"{i}: <your lively line about fact {i}, using its numbers>")
    lines.append("BOTTOM: <your bottom line, no numbers>")
    lines.append("WORD: <one word that sums up the day>")
    return "\n".join(lines)


def parse(text: str, show: dict) -> Dict[str, object]:
    """Her draft -> {'intro', 'lines': {i: text}, 'bottom', 'word'}, each only if it passed the checks."""
    got: Dict[str, object] = {"lines": {}}
    slides = show["slides"]
    every = set()
    for s in slides:
        every |= allowed_numbers(s)
    nums_none = {float(n) for n in range(1, len(slides) + 1)}
    for raw in (text or "").splitlines():
        m = re.match(r"\s*\**\s*(INTRO|BOTTOM|WORD|\d)\s*\**\s*[:.)\-]\s*(.+)$", raw, re.I)
        if not m:
            continue
        tag, body = m.group(1).upper(), m.group(2).strip().strip('"').strip()
        if tag == "WORD":
            w = re.sub(r"[^A-Za-z]", "", body.split()[0] if body.split() else "")
            if 2 <= len(w) <= 8 and not NEVER.search(w) and not SUPERLATIVE.search(w):
                got["word"] = w.upper()
        elif tag == "INTRO":
            if line_ok(body, {round(v, 2) for v in nums_none}, False):
                got["intro"] = body
        elif tag == "BOTTOM":
            if line_ok(body, set(), False):
                got["bottom"] = body
        else:
            i = int(tag)
            if 1 <= i <= len(slides) and i not in got["lines"]:
                s = slides[i - 1]
                if line_ok(body, allowed_numbers(s), _has_record(s)):
                    got["lines"][i] = body
    return got


def key_for(show: dict) -> tuple:
    return tuple((s["kind"], s["big"], s["line"]) for s in show.get("slides", []))


def apply(show: dict, words: Optional[dict], spell_chance: float = 0.5,
          rng: Optional[random.Random] = None) -> dict:
    """The presentation with her own words wherever they passed (template words elsewhere)."""
    if not words:
        return show
    rng = rng or random.Random()
    out = dict(show)
    out["slides"] = [dict(s) for s in show["slides"]]
    if words.get("intro"):
        out["intro"] = words["intro"]
    for i, s in enumerate(out["slides"], 1):
        if words.get("lines", {}).get(i):
            s["said"] = words["lines"][i]
    board, said = show["verdict"]
    if words.get("bottom"):
        word = board
        if words.get("word") and board != "STEADY":
            word = words["word"]
        if board != "STEADY" and rng.random() < spell_chance:
            import records
            shown, spoken = records.spell(word)
            out["verdict"] = (shown, f"The bottom line? {spoken} {words['bottom']}")
        else:
            out["verdict"] = (word, words["bottom"])
    out["own_words"] = True
    return out


class Writer:
    """Writes and keeps her patter for the current board."""

    def __init__(self, book, write: Optional[Callable] = None, idle: Callable[[], bool] = lambda: True,
                 clock: Callable[[], float] = time.time):
        self.book, self.idle, self.clock = book, idle, clock
        self.write = write or _write
        self.lock = threading.Lock()
        self.cache: Optional[Tuple[tuple, dict, float]] = None
        self.tried_at = -1e12
        self.busy = False

    def draft(self, show: dict, timeout: float, remote_only: bool) -> Optional[dict]:
        """Ask her brain once; keep what passed the checks."""
        if not ENABLED or not show.get("slides"):
            return None
        with self.lock:
            if self.busy:
                return None
            self.busy = True
        try:
            got = self.write(build_prompt(show), SYSTEM, MAX_TOKENS, timeout, remote_only)
        except Exception as e:  # noqa: BLE001
            print("Patter: couldn't write:", repr(e), flush=True)
            got = None
        finally:
            with self.lock:
                self.busy = False
        if not got:
            return None
        text, model = got
        words = parse(text, show)
        kept = len(words["lines"]) + bool(words.get("intro")) + bool(words.get("bottom"))
        print(f"Patter: {model} wrote {kept} of {len(show['slides']) + 2} lines that passed the checks",
              flush=True)
        if not kept:
            return None
        with self.lock:
            self.cache = (key_for(show), words, self.clock())
        return words

    def words_for(self, show: dict, wait: float = WAIT) -> Optional[dict]:
        """Her words for this board: ready ones, or the bigger brain within `wait` seconds."""
        if not ENABLED or not show.get("slides"):
            return None
        with self.lock:
            c = self.cache
        if c and c[0] == key_for(show):
            return c[1]
        if wait > 0:
            return self.draft(show, wait, remote_only=True)
        return None

    def check(self) -> None:
        """Background: new numbers on the board -> write fresh words while she's quiet."""
        now = self.clock()
        if not ENABLED or now - self.tried_at < REFRESH or not self.idle():
            return
        show = self.book.presentation(now)
        if not show.get("slides"):
            return
        with self.lock:
            if self.cache and self.cache[0] == key_for(show):
                return
        self.tried_at = now
        self.draft(show, BACKGROUND_TIMEOUT, remote_only=not USE_PI)

    def run_forever(self) -> None:
        time.sleep(300)
        while True:
            try:
                self.check()
            except Exception as e:  # noqa: BLE001
                print("Patter: check failed:", repr(e), flush=True)
            time.sleep(CHECK_EVERY)

    def start(self) -> None:
        if ENABLED:
            threading.Thread(target=self.run_forever, daemon=True, name="patter").start()


def _write(prompt, system, max_tokens, timeout, remote_only):
    import local_llm
    return local_llm.write(prompt, system, max_tokens=max_tokens, timeout=timeout, remote_only=remote_only)


if __name__ == "__main__":
    import records
    book = records.RecordBook()
    show = book.presentation()
    if not show["slides"]:
        print(show["empty"])
        raise SystemExit
    print(build_prompt(show))
    print("--- asking her brain (this can take a minute on the Pi) ---")
    w = Writer(book)
    words = w.draft(show, BACKGROUND_TIMEOUT, remote_only=not USE_PI)
    final = apply(show, words)
    print("Her own words:" if words else "Template words (her draft didn't pass):")
    print(" ", final["intro"])
    for s in final["slides"]:
        print(" ", s["said"])
    print(" ", final["verdict"][1], f"[board: {final['verdict'][0]}]")
