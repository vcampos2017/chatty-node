"""
Chatty's record book and her Number Board ("Hey Chatty, run the numbers").

Vincent asked (2026-12-01) for more of a TV data analyst's flair: high energy, big
numbers on a board, today held up against history, records and streaks, and a clear
bottom line. These are her own words and her own segment, inspired by that style but
not copying anyone: no one's name, no one's catchphrases.

The record book: one small line per day, made from the readings the nodes already send
over the node network (nothing new is fetched, nothing goes to the cloud):
    greenhouse  air_temperature_f high / low, air_pressure_hpa high / low, co2_ppm average
    rain        the gauge's running total (rain_mm / rain_in): each rise counts for that day
    lightning   each new last_strike.ts is one strike
    any node    who checked in that day (attendance)
Kept in ~/.local/share/chatty/records.json (owner-only, about 200 bytes a day, 400 days).

The Number Board: up to 3 slides, the most interesting first ("Greenhouse high: 78 F,
warmest in 12 days"), each said while it shows on her face (face message `numbers:`,
see number_board.py), then a bottom line, sometimes with the verdict spelled out
("D. R. Y."). Honest by design (the Chatty Constitution, no flattery): a record is only
called a record when the book really covers it, a young book gets small print ("my book
is only 4 days old"), and an ordinary day is called ordinary.

"Run the numbers", "crunch the numbers", "number board", "any records today?",
"what's in your record book?", "today's numbers".

The Matrix clock shows the board too (2026-12-31): every CHATTY_RECORDS_SHARE minutes (10) at
most, when the slides changed (else every 30 min), the top slides go out retained on MQTT
`chatty/numbers` as tiny 3-line cards the 32-pixel-wide panel can show as they are:
    {"ts": ..., "cards": [{"lines": ["HIGH", "78F", "12DAY"], "arrow": "up", "rec": false}, ...],
     "word": "WARM"}        (word: the bottom line, "" on an ordinary day)
Each line is at most 5 letters. The words are the template's, never the brain's (patter.py).

One line in the morning briefing (yesterday's) and the bedtime wind-down (today's), only when the
day's top number is noteworthy (a record, a long streak): "From my record book: ...". Nothing on an
ordinary day.

Settings (in /etc/chatty/secrets.env):
    CHATTY_RECORDS=0          turn the record book and the board off
    CHATTY_RECORDS_SPELL=0.5  how often the bottom line's word is spelled out (0..1)
    CHATTY_RECORDS_SHARE=10   minutes between chatty/numbers posts (0 = don't post)
    CHATTY_RECORDS_NODE / _RAIN_NODE / _LIGHTNING_NODE   node names (greenhouse, rain, lightning)
Try it on the Pi:  python3 src/records.py
"""
from __future__ import annotations

import os
import random
import re
import threading
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import storage

ENABLED = os.getenv("CHATTY_RECORDS", "1") != "0"
GREENHOUSE = os.getenv("CHATTY_RECORDS_NODE", "greenhouse").strip() or "greenhouse"
RAIN = os.getenv("CHATTY_SKY_RAIN_NODE", os.getenv("CHATTY_RECORDS_RAIN_NODE", "rain")).strip() or "rain"
LIGHTNING = os.getenv("CHATTY_RECORDS_LIGHTNING_NODE", "lightning").strip() or "lightning"
try:
    SPELL = min(1.0, max(0.0, float(os.getenv("CHATTY_RECORDS_SPELL", "0.5"))))
except ValueError:
    SPELL = 0.5

try:
    SHARE_EVERY = max(0.0, float(os.getenv("CHATTY_RECORDS_SHARE", "10"))) * 60
except ValueError:
    SHARE_EVERY = 600.0
SHARE_TOPIC = "chatty/numbers"
SHARE_REFRESH = 30 * 60   # the same cards again after this, so the board knows they're current
KEEP_DAYS = 400
DAY = 86400
SAVE_EVERY = 10 * 60
MM_PER_IN = 25.4
WET_MM = 0.25            # less than this in a day is a dry day (one gauge tip is 0.28 mm)
YOUNG_BOOK = 7           # fewer days than this: "small print"
STATE_FILE = Path(os.getenv("CHATTY_RECORDS_STATE",
                            os.path.expanduser("~/.local/share/chatty/records.json")))

FIELDS = {"air_temperature_f": (-40, 140), "air_pressure_hpa": (800, 1100), "co2_ppm": (100, 10000)}


def _num(d: dict, key: str) -> Optional[float]:
    low, high = FIELDS[key]
    try:
        v = float(d.get(key))
    except (TypeError, ValueError):
        return None
    return v if low <= v <= high else None       # a sensor glitch never makes a record


def _total_mm(d: dict) -> Optional[float]:
    for key, scale in (("rain_mm", 1.0), ("rain_in", MM_PER_IN)):
        if d.get(key) is not None:
            try:
                return float(d[key]) * scale
            except (TypeError, ValueError):
                return None
    return None


def day_key(ts: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def _date_words(key: str) -> str:
    """'2026-11-19' -> 'November 19th'."""
    try:
        t = time.strptime(key, "%Y-%m-%d")
    except ValueError:
        return key
    d = t.tm_mday
    suffix = "th" if 10 <= d % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(d % 10, "th")
    return f"{time.strftime('%B', t)} {d}{suffix}"


def _inches(mm: float) -> str:
    inch = mm / MM_PER_IN
    if inch < 0.05:
        return "a trace"
    return f"{inch:.2f}".rstrip("0").rstrip(".") + (" inch" if abs(inch - 1) < 0.005 else " inches")


def spell(word: str) -> Tuple[str, str]:
    """('D-R-Y', 'D. R. Y.'): how the word shows on the board and how she says it."""
    letters = [ch for ch in word.upper() if ch.isalpha()]
    return "-".join(letters), " ".join(ch + "." for ch in letters)


class Slide(dict):
    """kind, label, big, unit, line, arrow (up/down/level/''), said, score, word, bottom."""


class RecordBook:
    """Feed it node readings with on_data(); ask it for the board with presentation()."""

    def __init__(self, clock: Callable[[], float] = time.time,
                 state_file: Optional[Path] = STATE_FILE, rng: Optional[random.Random] = None):
        self.clock, self.state_file = clock, state_file
        self.rng = rng or random.Random()
        self.lock = threading.RLock()     # the slide makers ask book_days() while holding it
        self.days: Dict[str, dict] = {}
        self.rain_total: Optional[float] = None
        self.strike_ts: Optional[float] = None
        self.saved_at = -1e12
        self.dirty = False
        self._load()

    # ----- remembering -----
    def _load(self) -> None:
        if not self.state_file:
            return
        d = storage.load_json(self.state_file, {}) or {}
        try:
            days = d.get("days", {})
            self.days = {str(k): dict(v) for k, v in days.items()
                         if isinstance(v, dict) and re.fullmatch(r"\d{4}-\d\d-\d\d", str(k))}
            rt, st = d.get("rain_total"), d.get("strike_ts")
            self.rain_total = float(rt) if rt is not None else None
            self.strike_ts = float(st) if st is not None else None
        except (TypeError, ValueError, AttributeError):
            self.days = {}

    def save(self, now: Optional[float] = None) -> None:
        now = self.clock() if now is None else now
        with self.lock:
            self.saved_at, self.dirty = now, False
            keep = sorted(self.days)[-KEEP_DAYS:]
            self.days = {k: self.days[k] for k in keep}
            data = {"days": self.days, "rain_total": self.rain_total, "strike_ts": self.strike_ts}
        if not self.state_file:
            return
        try:
            storage.save_json(self.state_file, data)
        except OSError as e:
            print("Records: couldn't save:", repr(e), flush=True)

    # ----- input from the node network -----
    def _today(self, now: float) -> dict:
        key = day_key(now)
        day = self.days.get(key)
        if day is None:
            day = self.days[key] = {"nodes": []}
            if len(self.days) > 1:
                self.dirty = True          # a new day: save yesterday's line soon
        return day

    @staticmethod
    def _hi_lo(day: dict, name: str, v: float) -> None:
        hi, lo = day.get(name + "_hi"), day.get(name + "_lo")
        day[name + "_hi"] = v if hi is None else max(hi, v)
        day[name + "_lo"] = v if lo is None else min(lo, v)

    def on_data(self, name: str, body: dict, now: Optional[float] = None) -> None:
        if not ENABLED or not isinstance(body, dict):
            return
        now = self.clock() if now is None else now
        m = body.get("metrics") if isinstance(body.get("metrics"), dict) else body
        with self.lock:
            day = self._today(now)
            if name not in day["nodes"] and len(day["nodes"]) < 24:
                day["nodes"].append(name)
                self.dirty = True
            if name == GREENHOUSE:
                t, p, co2 = (_num(m, "air_temperature_f"), _num(m, "air_pressure_hpa"), _num(m, "co2_ppm"))
                if t is not None:
                    self._hi_lo(day, "t", round(t, 1))
                if p is not None:
                    self._hi_lo(day, "p", round(p, 1))
                if co2 is not None:
                    day["co2_sum"] = round(day.get("co2_sum", 0) + co2)
                    day["co2_n"] = day.get("co2_n", 0) + 1
            elif name == RAIN:
                total = _total_mm(m)
                if total is not None:
                    day.setdefault("rain_mm", 0.0)
                    last, self.rain_total = self.rain_total, total
                    if last is not None and 0 < total - last < 200:   # a reset is a new start
                        day["rain_mm"] = round(day["rain_mm"] + total - last, 2)
                        self.dirty = True
            elif name == LIGHTNING:
                strike = m.get("last_strike")
                ts = strike.get("ts") if isinstance(strike, dict) else None
                if isinstance(ts, (int, float)) and ts != self.strike_ts:
                    first = self.strike_ts is None
                    self.strike_ts = float(ts)
                    if not first and now - ts < 3600:     # an old strike seen at start isn't new
                        day["strikes"] = day.get("strikes", 0) + 1
                        self.dirty = True
            due = self.dirty or now - self.saved_at >= SAVE_EVERY
        if due:
            self.save(now)

    # ----- looking things up -----
    def _before(self, key: str) -> List[Tuple[str, dict]]:
        """Days before `key`, newest first."""
        return [(k, self.days[k]) for k in sorted(self.days, reverse=True) if k < key]

    @staticmethod
    def _gap(a: str, b: str) -> int:
        ta = time.mktime(time.strptime(a, "%Y-%m-%d"))
        tb = time.mktime(time.strptime(b, "%Y-%m-%d"))
        return int(round(abs(ta - tb) / 86400))

    def _since(self, key: str, field: str, value: float, higher: bool) -> Tuple[Optional[str], int]:
        """(the last earlier day that matched or beat `value`, how many earlier days had the field)."""
        n, found = 0, None
        for k, d in self._before(key):
            v = d.get(field)
            if v is None:
                continue
            n += 1
            if found is None and (v >= value if higher else v <= value):
                found = k
        return found, n

    def book_days(self) -> int:
        with self.lock:
            return len(self.days)

    def first_day(self) -> Optional[str]:
        with self.lock:
            return min(self.days) if self.days else None

    # ----- the slides -----
    def _extreme(self, key: str, day: dict, field: str, higher: bool) -> Optional[Slide]:
        v = day.get(field)
        if v is None:
            return None
        found, n = self._since(key, field, v, higher)
        word, kind = ("warmest", "warm") if higher else ("coldest", "cold")
        label = "Greenhouse high" if higher else "Greenhouse low"
        what = "got up to" if higher else "got down to"
        said = f"The greenhouse {what} {v:.0f} degrees today."
        prev = next((d.get(field) for _, d in self._before(key) if d.get(field) is not None), None)
        diff = None if prev is None else v - prev
        arrow = "" if diff is None else ("up" if diff >= 1 else "down" if diff <= -1 else "level")
        if n == 0:
            line, score = "Day one in my book", 0.5
            said += " That's the first one in my record book, so nothing to beat yet."
        elif found is None and n >= 3:
            line, score = f"{word.capitalize()} in my book", 4 + n
            said += f" That's the {word} in my whole record book, {n + 1} days of it."
        elif found is not None and self._gap(key, found) >= 3:
            g = self._gap(key, found)
            line, score = f"{word.capitalize()} in {g} days", g
            said += f" That's the {word} in {g} days, since {_date_words(found)}."
        else:
            d = diff or 0
            if abs(d) < 1:
                line, score = "Same as yesterday", 0.5
                said += " About the same as yesterday."
            else:
                line = f"{'Up' if d > 0 else 'Down'} {abs(d):.0f}° from yesterday"
                score = 1 + abs(d) / 3
                said += f" That's {abs(d):.0f} degrees {'warmer' if d > 0 else 'colder'} than yesterday."
        bottom = ("the greenhouse is running warm" if higher else "it's been a chilly one") if score >= 3 else ""
        return Slide(kind=kind, label=label, big=f"{v:.0f}", unit="°F", line=line, arrow=arrow,
                     said=said, score=score, word=kind.upper() if score >= 3 else "", bottom=bottom)

    def _rain(self, key: str, day: dict) -> Optional[Slide]:
        mm = day.get("rain_mm")
        if mm is None:
            return None
        if mm >= WET_MM:
            found, n = self._since(key, "rain_mm", mm, True)
            said = f"The rain gauge caught {_inches(mm)} today."
            if found is None and n >= 3:
                line, score = "Wettest in my book", 5 + n
                said += " That's the wettest day in my whole record book."
            elif found is not None and self._gap(key, found) >= 3:
                g = self._gap(key, found)
                line, score = f"Wettest in {g} days", g
                said += f" Wettest day in {g} days."
            else:
                line, score = "A rainy day", 2
            big = f"{mm / MM_PER_IN:.2f}" if mm < MM_PER_IN else f"{mm / MM_PER_IN:.1f}"
            return Slide(kind="wet", label="Rain today", big=big, unit="in", line=line, arrow="up",
                         said=said, score=score, word="WET", bottom="the rain gauge earned its keep today")
        # a dry day: how long is the dry streak? (a day without gauge readings ends it: no guessing)
        streak, prev = 1, key
        for k, d in self._before(key):
            if self._gap(prev, k) != 1 or d.get("rain_mm") is None or d["rain_mm"] >= WET_MM:
                break
            streak, prev = streak + 1, k
        if streak < 2:
            return None
        best, run, prev = 0, 0, None
        for k in sorted(self.days):
            if k >= key:
                break
            r = self.days[k].get("rain_mm")
            dry = r is not None and r < WET_MM
            run = (run + 1 if prev and self._gap(prev, k) == 1 else 1) if dry else 0
            prev = k
            best = max(best, run)
        said = f"Not a drop in the rain gauge. That's {streak} dry days in a row"
        if streak > best and best >= 2 and self.book_days() >= 10:
            line, score = "Longest dry run in my book", streak + 3
            said += ", the longest dry streak in my record book."
        else:
            line, score = f"{streak} days, no rain", streak * 0.7
            said += "."
        return Slide(kind="dry", label="Dry streak", big=str(streak), unit="days", line=line, arrow="",
                     said=said, score=score, word="DRY", bottom="dry, and still counting")

    def _pressure(self, key: str, day: dict) -> Optional[Slide]:
        lo, hi = day.get("p_lo"), day.get("p_hi")
        if lo is None or hi is None:
            return None
        found, n = self._since(key, "p_lo", lo, False)
        swing = hi - lo
        said = f"The barometer bottomed out at {lo:.0f} millibars today"
        if found is not None and self._gap(key, found) >= 3:
            g = self._gap(key, found)
            line, score = f"Lowest in {g} days", g * 0.8
            said += f", the lowest in {g} days."
        elif found is None and n >= 3:
            line, score = "Lowest in my book", 3 + n * 0.8
            said += ", the lowest in my whole record book."
        else:
            line, score = f"Swing of {swing:.0f} mb today", swing / 2
            said += f", with a swing of {swing:.0f} millibars."
        return Slide(kind="pressure", label="Pressure low", big=f"{lo:.0f}", unit="mb", line=line,
                     arrow="down" if swing >= 1 else "level", said=said, score=score, word="",
                     bottom="the air pressure is the story to watch")

    def _co2(self, key: str, day: dict) -> Optional[Slide]:
        n = day.get("co2_n")
        if not n:
            return None
        avg = day["co2_sum"] / n
        week = [d["co2_sum"] / d["co2_n"] for k, d in self._before(key)[:7] if d.get("co2_n")]
        said = f"Carbon dioxide in the greenhouse averaged {avg:.0f} parts per million today"
        if len(week) >= 3:
            base = sum(week) / len(week)
            pct = (avg - base) / base * 100 if base else 0
            if abs(pct) < 5:
                line, score = "Right on its usual", 0.5
                said += ", right about its usual."
            else:
                line, score = f"{'+' if pct > 0 else '-'}{abs(pct):.0f}% vs last week", abs(pct) / 6
                said += f", {abs(pct):.0f} percent {'higher' if pct > 0 else 'lower'} than the week before."
            arrow = "up" if pct >= 5 else "down" if pct <= -5 else "level"
        else:
            line, score, arrow = "Still learning its usual", 0.3, ""
            said += "."
        return Slide(kind="co2", label="Greenhouse CO2", big=f"{avg:.0f}", unit="ppm", line=line, arrow=arrow,
                     said=said, score=score, word="", bottom="the plants have something to breathe about")

    def _strikes(self, key: str, day: dict) -> Optional[Slide]:
        s = day.get("strikes", 0)
        if not s:
            return None
        found, n = self._since(key, "strikes", s, True)
        said = f"The lightning detector counted {s} strike{'s' if s != 1 else ''} today"
        if found is not None and self._gap(key, found) >= 3:
            g = self._gap(key, found)
            line, score = f"Most in {g} days", g + 2
            said += f", the most in {g} days."
        else:
            line, score = "Stormy day", 3
            said += "."
        return Slide(kind="strikes", label="Lightning", big=str(s), unit="strikes", line=line, arrow="up",
                     said=said, score=score, word="ZAP", bottom="the sky put on a show")

    def _attendance(self, key: str, day: dict) -> Optional[Slide]:
        names = set(day.get("nodes", []))
        if not names:
            return None
        week = set()
        for _, d in self._before(key)[:7]:
            week |= set(d.get("nodes", []))
        regulars = week or names
        streak = 1 if regulars <= names else 0
        if streak:
            prev = key
            for k, d in self._before(key):
                if self._gap(prev, k) != 1 or not regulars <= set(d.get("nodes", [])):
                    break
                streak, prev = streak + 1, k
        n = len(names & regulars) if week else len(names)
        said = f"{n} of my {len(regulars)} regular nodes checked in today"
        if streak >= 2:
            line, score = f"Perfect attendance, {streak} days", streak * 0.4
            said += f". That's perfect attendance {streak} days running."
        elif n < len(regulars):
            missing = sorted(regulars - names)
            line, score = f"Missing: {', '.join(missing)[:20]}", 1.5
            said += f". Missing today: {', '.join(missing)}."
        else:
            line, score = "Everyone's here", 0.4
            said += "."
        return Slide(kind="nodes", label="Node roll call", big=f"{n}/{len(regulars)}", unit="nodes", line=line,
                     arrow="", said=said, score=score, word="", bottom="")

    def _weeks(self, key: str) -> Optional[Slide]:
        """Then and now: this week's average greenhouse high against the week before."""
        days = [(k, d) for k, d in [(key, self.days.get(key, {}))] + self._before(key)]
        this = [d["t_hi"] for k, d in days if d.get("t_hi") is not None and self._gap(key, k) < 7]
        last = [d["t_hi"] for k, d in days if d.get("t_hi") is not None and 7 <= self._gap(key, k) < 14]
        if len(this) < 4 or len(last) < 4:
            return None
        a, b = sum(this) / len(this), sum(last) / len(last)
        d = a - b
        said = (f"Then and now: the greenhouse highs averaged {a:.0f} degrees this week, against {b:.0f} "
                f"the week before.")
        return Slide(kind="weeks", label="This week vs last", big=f"{'+' if d >= 0 else '-'}{abs(d):.0f}°",
                     unit="", line=f"{a:.0f}° now, {b:.0f}° then", arrow="up" if d >= 1 else "down" if d <= -1 else "level",
                     said=said, score=abs(d) / 2, word="", bottom="")

    def slides(self, now: Optional[float] = None, count: int = 3) -> List[Slide]:
        now = self.clock() if now is None else now
        key = day_key(now)
        with self.lock:
            day = dict(self.days.get(key, {}))
            if not day:
                return []
            found = [self._extreme(key, day, "t_hi", True), self._extreme(key, day, "t_lo", False),
                     self._rain(key, day), self._pressure(key, day), self._co2(key, day),
                     self._strikes(key, day), self._weeks(key), self._attendance(key, day)]
        found = [s for s in found if s is not None]
        found.sort(key=lambda s: -s["score"])
        return found[:count]

    # ----- the segment -----
    def presentation(self, now: Optional[float] = None) -> dict:
        """{'intro', 'slides', 'verdict': (board text, spoken), 'small_print', 'empty'}."""
        now = self.clock() if now is None else now
        if not ENABLED:
            return {"slides": [], "empty": "My record book is turned off."}
        shown = self.slides(now)
        days = self.book_days()
        if not shown:
            return {"slides": [], "empty": "My number board is empty so far today. Once the greenhouse or the "
                                           "rain gauge sends me a reading, I'll have numbers to run."}
        n = len(shown)
        intro = self.rng.choice([
            f"Okay, I've got {n} number{'s' if n != 1 else ''} for you. Let's go to the board!",
            "Number time! Let me pull up the board.",
            f"Let's run the numbers. {n} on the board today.",
            "Ooh, I love this part. To the board!"])
        top = shown[0]
        if top["score"] >= 3 and top["bottom"]:
            word = top["word"]
            if word and self.rng.random() < SPELL:
                board, spoken = spell(word)
                said = f"The bottom line? {spoken} {top['bottom'][0].upper()}{top['bottom'][1:]}."
            else:
                board, said = word or "BOTTOM LINE", f"Bottom line: {top['bottom']}."
        else:
            board, said = "STEADY", "Bottom line: a pretty ordinary day by the numbers. And ordinary is fine with me."
        small = ""
        if days < YOUNG_BOOK:
            first = self.first_day()
            small = (f"Small print: my record book only goes back {days} day{'s' if days != 1 else ''}"
                     + (f", to {_date_words(first)}" if first and days > 1 else "")
                     + ", so these are short records.")
        return {"intro": intro, "slides": shown, "verdict": (board, said), "small_print": small, "empty": ""}

    def headline(self, now: Optional[float] = None, yesterday: bool = False) -> Tuple[str, str]:
        """(spoken, short): the day's one noteworthy number for the morning briefing (yesterday's)
        or the bedtime wind-down (today's). ('', '') on an ordinary day: no filler."""
        if not ENABLED:
            return "", ""
        now = self.clock() if now is None else now
        # weather and sky only: perfect attendance every night would get old fast
        shown = [x for x in self.slides(now - DAY if yesterday else now, count=9)
                 if x["kind"] not in ("nodes", "weeks") and x["score"] >= 3]
        if not shown:
            return "", ""
        top = shown[0]
        said = top["said"]
        if yesterday:
            said = said.replace("than yesterday", "than the day before").replace(" today", " yesterday")
        short = f"{top['label']}: {top['big']}{top['unit'] if top['unit'] in ('°F', 'in', 'mb') else ''}"
        return f"From my record book: {said}", f"{short} ({top['line'].lower()})"

    def morning_line(self) -> Tuple[str, str]:
        return self.headline(yesterday=True)

    def bedtime_line(self) -> str:
        return self.headline()[0]

    def answer(self, now: Optional[float] = None) -> str:
        """The whole segment as one block of words (for the panel and the log)."""
        p = self.presentation(now)
        if not p["slides"]:
            return p["empty"]
        parts = [p["intro"]] + [s["said"] for s in p["slides"]] + [p["verdict"][1]]
        if p["small_print"]:
            parts.append(p["small_print"])
        return " ".join(parts)


# ----- the Matrix clock's cards (chatty/numbers) -----

TOP = {"warm": "HIGH", "cold": "LOW", "wet": "RAIN", "dry": "DRY", "pressure": "MB",
       "co2": "CO2", "strikes": "ZAPS", "nodes": "NODES", "weeks": "WEEK"}
TAG = {"wet": "RAINY", "dry": "DAYS", "strikes": "STORM", "nodes": "HERE", "co2": "USUAL",
       "weeks": "VS WK"}


def _fit(text: str) -> str:
    """At most 5 board letters (terminalio on a 32-pixel-wide panel), no degree sign."""
    t = str(text or "").replace("°", "").upper()
    return re.sub(r"[^A-Z0-9+\-./!% ]", "", t).strip()[:5]


def _days(n: int) -> str:
    return f"{n}DAYS" if n < 10 else f"{n}DAY" if n < 100 else f"{n}D"


def board_card(slide: Slide) -> dict:
    """One slide as 3 short lines for the Matrix clock: what, the number, how it compares."""
    kind, line = slide.get("kind", ""), str(slide.get("line", ""))
    big = str(slide.get("big", "")).replace("°", "")
    if kind in ("warm", "cold") or (kind == "weeks" and big):
        big += "F"
    elif kind == "wet":
        big = big.rstrip('"')
    rec = "in my book" in line and not line.startswith(("Day one", "Still"))
    m_days = re.search(r"in (\d+) days", line)
    m_move = re.match(r"(Up|Down) (\d+)", line)
    m_pct = re.match(r"([+-]\d+%)", line)
    m_run = re.match(r"(?:Perfect attendance, )?(\d+) days", line.replace("Perfect attendance, ", ""))
    if rec:
        tag = "REC!"
    elif m_days:
        tag = _days(int(m_days.group(1)))
    elif m_move:
        tag = ("UP " if m_move.group(1) == "Up" else "DN ") + m_move.group(2)
    elif m_pct:
        tag = m_pct.group(1)
    elif line.startswith("Same"):
        tag = "SAME"
    elif line.startswith("Day one"):
        tag = "DAY 1"
    elif line.startswith("Missing"):
        tag = "MISS"
    elif line.startswith("Swing"):
        tag = "SWING"
    elif line.startswith("Still"):
        tag = "NEW"
    elif line.startswith("Perfect") and m_run:
        tag = _days(int(m_run.group(1)))
    else:
        tag = TAG.get(kind, "TODAY")
    return {"lines": [_fit(TOP.get(kind, kind)), _fit(big), _fit(tag)],
            "arrow": slide.get("arrow", "") if slide.get("arrow") in ("up", "down", "level") else "",
            "rec": bool(rec)}


class Sharer:
    """Posts the board for the Matrix clock (retained chatty/numbers), now and then."""

    def __init__(self, book: "RecordBook", publish: Callable[[str, dict], object],
                 every: float = SHARE_EVERY, count: int = 3):
        self.book, self.publish, self.every, self.count = book, publish, every, count
        self.sent_at = -1e12
        self.last: Optional[tuple] = None

    def body(self, now: float) -> dict:
        shown = self.book.slides(now, self.count) if ENABLED else []
        cards = [board_card(s) for s in shown]
        top = shown[0] if shown else None
        word = _fit(top["word"]) if top and top["score"] >= 3 and top.get("word") else ""
        return {"ts": int(now), "cards": cards, "word": word}

    def tick(self, now: Optional[float] = None) -> bool:
        """Post if it's time. True when something went out. Never raises."""
        if self.every <= 0 or self.publish is None:
            return False
        now = self.book.clock() if now is None else now
        if now - self.sent_at < self.every:
            return False
        try:
            body = self.body(now)
            same = self.last == (body["cards"], body["word"])
            if same and now - self.sent_at < SHARE_REFRESH:
                return False
            if self.publish(SHARE_TOPIC, body) is False:
                return False          # broker not connected: try again next time
        except Exception as e:     # the record book must never stop the voice node
            print("Record book: couldn't post the board:", repr(e), flush=True)
            return False
        self.sent_at, self.last = now, (body["cards"], body["word"])
        return True


def face_message(slide: Optional[Slide] = None, index: int = 0, total: int = 0,
                 verdict: Optional[Tuple[str, str]] = None) -> str:
    """The `numbers:` face message for one slide or the bottom line (see number_board.py)."""
    def clean(s: str, n: int) -> str:
        return re.sub(r"[|\n\r]", " ", str(s or ""))[:n]
    if verdict is not None:
        return f"numbers:verdict|{clean(verdict[0], 16)}"
    s = slide or {}
    return "numbers:slide|{}|{}|{}|{}|{}|{}|{}".format(
        index, total, clean(s.get("arrow"), 5), clean(s.get("big"), 8), clean(s.get("unit"), 6),
        clean(s.get("label"), 24), clean(s.get("line"), 30))


def asked(prompt: str) -> bool:
    """'Run the numbers', 'crunch the numbers', 'number board', 'any records today?',
    'what's in your record book?', 'today's numbers'."""
    p = (prompt or "").lower()
    return bool(re.search(
        r"\b(run|crunch|show me|give me|go over) (the |some |today'?s |your )?(numbers|stats)\b|"
        r"\bnumbers? board\b|\brecord book\b|\bany (new )?records?\b|\bbreak any records\b|"
        r"\b(today'?s|the day'?s) (numbers|stats)\b|\bby the numbers\b", p))


if __name__ == "__main__":
    book = RecordBook()
    print("Record book is", "on" if ENABLED else "off (CHATTY_RECORDS=0)")
    print("Days in the book:", book.book_days(), "from", book.first_day())
    today = book.days.get(day_key(time.time()))
    print("Today so far:", today)
    p = book.presentation()
    for i, s in enumerate(p["slides"], 1):
        print(f"  slide {i}: {s['label']}: {s['big']} {s['unit']} ({s['line']}) score {s['score']:.1f}")
        print("     ", face_message(s, i, len(p["slides"])))
    print("Said:", book.answer())
