"""
Pollen: "Hey Chatty, what's the pollen like today?"

The National Weather Service doesn't track pollen, and the real pollen counts
(grains counted from an air sampler by the allergy stations) have no free feed.
The best no-cost source for a home in the US is Google's Pollen API: a daily
pollen forecast for tree, grass and weed pollen on the Universal Pollen Index
(0 none, 1 very low, 2 low, 3 moderate, 4 high, 5 very high), with the plants
behind it (oak, juniper, ragweed...). It's a model's forecast, not a count from
a sampler, and Chatty says "forecast" so nobody mistakes it for one.

Cost: Google's Maps Platform gives each "Pro" product 5,000 free requests a
month. Chatty asks at most CHATTY_POLLEN_MAX_DAY (4) times a day (normally every
CHATTY_POLLEN_EVERY = 8 hours, so about 90 a month), and the last answer is kept
on disk (~/.local/share/chatty/pollen.json) so a restart doesn't ask again. Google
needs a billing account on the project, so also set a daily quota in the Google
Cloud console (Pollen API, e.g. 20 per day): then it can never cost anything.

The key lives in /etc/chatty/secrets.env (CHATTY_POLLEN_KEY), is sent in a header
(never in the address, so it never shows in a log) and is never printed. Off when
there's no key. Her location is sent rounded to about a kilometer (pollen is
regional anyway).

What she does with it:
  - "What's the pollen count?", "how's the pollen tomorrow?", "is it a bad allergy
    day?" answer with the forecast (hat on).
  - The morning briefing adds a line when today is high or very high
    (CHATTY_POLLEN_HIGH, 4): "Pollen is high today, mostly oak and juniper."
  - Retained MQTT `chatty/pollen` for the display nodes: {"date": "2026-04-02",
    "tree": 4, "grass": 1, "weed": 0, "top": ["Oak", "Juniper"], "category": "High",
    "ts": .., "source": "Google Pollen API forecast"}

Settings (in /etc/chatty/secrets.env):
    CHATTY_POLLEN_KEY=...      a Google Cloud API key with the Pollen API turned on
    CHATTY_POLLEN=0            off even with a key
    CHATTY_POLLEN_EVERY=8      hours between lookups (4-24)
    CHATTY_POLLEN_MAX_DAY=4    never more lookups than this in a day
    CHATTY_POLLEN_HIGH=4       index (0-5) the morning briefing mentions

Try it on the Pi:  python3 src/pollen.py
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

try:
    import storage
except ImportError:  # running from another folder
    from . import storage  # type: ignore


def _num(name: str, default: float, low: float, high: float) -> float:
    try:
        return min(high, max(low, float(os.getenv(name, str(default)))))
    except ValueError:
        return default


def key() -> str:
    return os.getenv("CHATTY_POLLEN_KEY", "").strip()


def enabled() -> bool:
    return bool(key()) and os.getenv("CHATTY_POLLEN", "1") != "0"


EVERY = _num("CHATTY_POLLEN_EVERY", 8, 4, 24) * 3600
MAX_DAY = int(_num("CHATTY_POLLEN_MAX_DAY", 4, 1, 12))
HIGH = int(_num("CHATTY_POLLEN_HIGH", 4, 1, 5))
URL = "https://pollen.googleapis.com/v1/forecast:lookup"
TOPIC = "chatty/pollen"
STATE_FILE = Path(os.getenv("CHATTY_POLLEN_STATE", os.path.expanduser("~/.local/share/chatty/pollen.json")))
TYPES = ("tree", "grass", "weed")
LEVELS = ["none", "very low", "low", "moderate", "high", "very high"]


def _location() -> Tuple[float, float]:
    import weather_lookup
    lat, lon = weather_lookup.location()
    return round(lat, 2), round(lon, 2)


def fetch(days: int = 2, timeout: float = 15) -> dict:
    """Google's pollen forecast for Chatty's spot (raises on any problem)."""
    lat, lon = _location()
    query = urllib.parse.urlencode({"location.latitude": f"{lat:.2f}", "location.longitude": f"{lon:.2f}",
                                    "days": days, "languageCode": "en", "plantsDescription": "false"})
    req = urllib.request.Request(f"{URL}?{query}", headers={"X-Goog-Api-Key": key(),
                                                            "User-Agent": "ChattyNode/0.2"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse(data: dict) -> List[dict]:
    """[{"date": "2026-04-02", "tree": 4, "grass": 1, "weed": None, "plants": [["Oak", 4], ...]}]
    None = out of season (no index given)."""
    days = []
    for d in (data or {}).get("dailyInfo") or []:
        try:
            dt = d.get("date") or {}
            day = {"date": f"{int(dt['year']):04d}-{int(dt['month']):02d}-{int(dt['day']):02d}"}
        except (KeyError, TypeError, ValueError):
            continue
        for t in TYPES:
            day[t] = None
        for info in d.get("pollenTypeInfo") or []:
            code = str(info.get("code", "")).lower()
            value = (info.get("indexInfo") or {}).get("value")
            if code in TYPES and isinstance(value, (int, float)):
                day[code] = max(0, min(5, int(value)))
        plants = []
        for info in d.get("plantInfo") or []:
            value = (info.get("indexInfo") or {}).get("value")
            name = str(info.get("displayName") or "").strip()
            if name and isinstance(value, (int, float)) and value >= 1:
                plants.append([name[:30], max(0, min(5, int(value)))])
        plants.sort(key=lambda p: -p[1])
        day["plants"] = plants[:6]
        days.append(day)
    return days


def top(day: dict) -> int:
    return max([day.get(t) or 0 for t in TYPES])


def _date(now: float, ahead: int = 0) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(now + ahead * 86400))


def _plants(day: dict, at_least: int = 3) -> List[str]:
    return [n for n, v in day.get("plants") or [] if v >= at_least][:2]


def describe(day: dict, when: str = "today") -> str:
    """'Pollen forecast for today: tree pollen is high, mostly oak and juniper. Grass is low,
    and weeds are very low.'"""
    have = [(t, day.get(t)) for t in TYPES if day.get(t) is not None]
    if not have:
        return f"Pollen is out of season {when}: nothing in the forecast."
    peak = top(day)
    if peak <= 1:
        return f"Pollen is {LEVELS[peak]} {when}. A good day to be outside."
    have.sort(key=lambda tv: -tv[1])
    first, rest = have[0], have[1:]
    names = _plants(day)
    line = f"Pollen forecast for {when}: {first[0]} pollen is {LEVELS[first[1]]}"
    if names:
        line += ", mostly " + " and ".join(n.lower() for n in names)
    line += "."
    if rest:
        words = [f"{'weeds' if t == 'weed' else t} {'are' if t == 'weed' else 'is'} {LEVELS[v]}" for t, v in rest]
        line += " " + (words[0][0].upper() + words[0][1:]) + ("" if len(words) == 1 else ", and " + words[1]) + "."
    if peak >= 4:
        line += " If you have allergies, keep the windows closed."
    return line


def news(day: dict, now: float) -> dict:
    return {"date": day.get("date"), **{t: day.get(t) for t in TYPES},
            "top": _plants(day, 1), "category": LEVELS[top(day)].title(),
            "ts": int(now), "source": "Google Pollen API forecast"}


ASK = re.compile(r"\bpollen\b|\bhay ?fever\b|"
                 r"\ballerg(y|ies)\b.*\b(day|season|today|tomorrow|outside|forecast|count|level|bad|high)\b|"
                 r"\b(bad|high|rough) (day )?for (my )?allerg(y|ies)\b")


def asked(prompt: str) -> bool:
    return bool(ASK.search((prompt or "").lower()))


NO_KEY = ("The weather service doesn't track pollen, so I don't have a pollen forecast yet. "
          "It needs a free Google pollen key in my settings; the steps are in my notes.")


class Pollen:
    """Keeps the pollen forecast fresh in a background thread (a few lookups a day)."""

    def __init__(self, fetch: Callable[[], dict] = fetch, publish: Optional[Callable[[str, dict], object]] = None,
                 clock: Callable[[], float] = time.time, state_file: Optional[Path] = STATE_FILE,
                 on: Optional[Callable[[], bool]] = None, station=None):
        self.fetch, self.publish, self.clock = fetch, publish, clock
        self.station = station          # pollen_count.Station: the measured count, when set up
        self.on = on or enabled
        self.state_file = state_file
        self.lock = threading.Lock()
        self.days: List[dict] = []
        self.fetched = 0.0
        self.tries: Dict[str, int] = {}      # date -> lookups that day
        self.error = ""
        if state_file:
            d = storage.load_json(state_file, {})
            if isinstance(d, dict):
                self.days = d.get("days") if isinstance(d.get("days"), list) else []
                self.fetched = float(d.get("fetched", 0) or 0)
                self.tries = d.get("tries") if isinstance(d.get("tries"), dict) else {}

    def _save(self) -> None:
        if not self.state_file:
            return
        try:
            storage.save_json(self.state_file, {"days": self.days, "fetched": self.fetched, "tries": self.tries})
        except OSError as e:
            print("Pollen: couldn't save:", repr(e), flush=True)

    def refresh(self, now: Optional[float] = None, force: bool = False) -> bool:
        """Look it up if the last answer is old (or not for today). False when skipped or failed."""
        now = self.clock() if now is None else now
        if not self.on():
            return False
        today = _date(now)
        stale = now - self.fetched >= EVERY or not any(d.get("date") == today for d in self.days)
        if not (stale or force):
            return False
        with self.lock:
            self.tries = {k: v for k, v in self.tries.items() if k >= _date(now, -2)}
            if self.tries.get(today, 0) >= MAX_DAY:
                return False      # the daily cap keeps it inside Google's free allowance
            self.tries[today] = self.tries.get(today, 0) + 1
        try:
            days = parse(self.fetch())
        except Exception as e:
            # the reason only (an HTTP code or a timeout); the key is never in it
            self.error = type(e).__name__ + (f" {e.code}" if hasattr(e, "code") else "")
            print("Pollen: lookup failed:", self.error, flush=True)
            with self.lock:
                self._save()
            return False
        with self.lock:
            if days:
                self.days, self.error = days, ""
            self.fetched = now
            self._save()
        day = self.day(now)
        if day and self.publish:
            try:
                self.publish(TOPIC, news(day, now))
            except Exception as e:
                print("Pollen: couldn't post:", repr(e), flush=True)
        return bool(days)

    def day(self, now: Optional[float] = None, ahead: int = 0) -> Optional[dict]:
        now = self.clock() if now is None else now
        want = _date(now, ahead)
        with self.lock:
            return next((dict(d) for d in self.days if d.get("date") == want), None)

    def run_forever(self) -> None:
        time.sleep(45)
        while True:
            try:
                self.refresh()
            except Exception as e:
                print("Pollen: check failed:", type(e).__name__, flush=True)
            time.sleep(1800)       # only looks it up when the last answer is old

    def start(self) -> None:
        if self.on():
            threading.Thread(target=self.run_forever, daemon=True, name="pollen").start()

    # ----- "Hey Chatty, what's the pollen like?" -----
    def answer(self, prompt: str = "", now: Optional[float] = None) -> str:
        now = self.clock() if now is None else now
        tomorrow = "tomorrow" in (prompt or "").lower()
        measured = self.station.today(now) if self.station and not tomorrow else None
        if measured:
            import pollen_count
            return pollen_count.describe(measured, now)     # the real count beats a forecast
        if not self.on():
            last = self.station.latest(now=now) if self.station and not tomorrow else None
            if last:
                import pollen_count
                return pollen_count.describe(last, now) + " Today's count isn't posted yet."
            if self.station and self.station.on():
                if tomorrow:
                    return "I only get the measured pollen count for today, so I can't say about tomorrow yet."
                return "Today's pollen count isn't posted yet. I'll read it later this morning."
            return NO_KEY
        day = self.day(now, 1 if tomorrow else 0)
        if day is None:
            self.refresh(now, force=True)
            day = self.day(now, 1 if tomorrow else 0)
        if day is None:
            return "I couldn't get the pollen forecast just now. I'll try again later."
        return describe(day, "tomorrow" if tomorrow else "today")

    # ----- the morning briefing's share -----
    def briefing_line(self, now: Optional[float] = None) -> Tuple[str, str]:
        """Only on a high pollen day: ('Pollen is high today, mostly oak.', 'Pollen high')."""
        now = self.clock() if now is None else now
        if not self.on():
            return "", ""
        day = self.day(now)
        if not day or top(day) < HIGH:
            return "", ""
        level = LEVELS[top(day)]
        names = _plants(day)
        said = f"Pollen is {level} today" + (", mostly " + " and ".join(n.lower() for n in names) if names else "")
        return said + ". If you have allergies, keep the windows closed.", f"Pollen {level}"


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import settings
        settings.load()
    except Exception:
        pass
    if not enabled():
        print("No CHATTY_POLLEN_KEY in /etc/chatty/secrets.env (or CHATTY_POLLEN=0), so pollen is off.")
        sys.exit(0)
    p = Pollen(state_file=None)
    if p.refresh(force=True):
        print("Today:", describe(p.day()))
        tomorrow = p.day(ahead=1)
        if tomorrow:
            print("Tomorrow:", describe(tomorrow, "tomorrow"))
        print("Briefing line:", p.briefing_line()[0] or "(not a high pollen day)")
    else:
        print("The lookup failed:", p.error or "no data")
