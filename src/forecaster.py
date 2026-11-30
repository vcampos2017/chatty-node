"""
The forecast desk: Chatty puts on her weather forecaster hat and gives a heads-up
about notable weather in the next day and a half.

Every 30 minutes (in the background) she reads the National Weather Service's
12-hour forecast for her location (CHATTY_LAT / CHATTY_LON, the same spot as the
weather answers and alerts; free, no key) and looks for the things worth a word
ahead of time:

    storms   thunderstorms, CHATTY_FORECAST_STORM (40)% chance or more
    severe   thunderstorms the forecast says could be severe
    rain     rain or showers, CHATTY_FORECAST_RAIN (70)%+ ("heavy rain" is said so)
    snow     snow, CHATTY_FORECAST_SNOW (30)%+
    ice      freezing rain, sleet or freezing drizzle, CHATTY_FORECAST_SNOW (30)%+
    wind     wind CHATTY_FORECAST_WIND (25) mph or gusts CHATTY_FORECAST_GUST (40) mph
    freeze   a night low at CHATTY_FORECAST_FREEZE (32) F or below
    heat     a daytime high at CHATTY_FORECAST_HOT (100) F or above

    "Weather hat on! Here's what's coming. Tomorrow afternoon: thunderstorms, about a
     60 percent chance. Tomorrow night: a freeze, with a low around 29. Cover the
     tender plants."

Only periods that haven't started yet count (what's happening today is the
morning briefing's and the rain heads-up's job). Each thing is said once.

No double announcements:
  - rain_watch.py already warns about rain, storms or snow in the next few hours
    (CHATTY_RAIN_WARN_HOURS), so the desk leaves those alone.
  - An NWS watch or advisory already in effect for the same thing (a Winter Storm
    Watch, a Wind Advisory, a Freeze Warning...) was told by alerts.py: skipped.
  - The morning briefing asks the desk for tonight's news (`briefing_line`) and says
    it there; the desk then doesn't repeat it.
  - After the bedtime wind-down (it covers tomorrow) the desk marks what's due before
    tomorrow evening as told and keeps quiet.

When she says it: daytime, CHATTY_FORECAST_FROM (9) to CHATTY_FORECAST_UNTIL (21)
o'clock, only while she's free, with her forecaster hat on. A face notice goes up
too. At other times (night, early morning, after the wind-down) only things coming
in the next 12 hours go up as a face notice; the rest waits for the daytime.

The node network gets it too (retained), for display nodes:
    chatty/forecast/outlook  {"events": [{"kind": "storms", "start_ts": .., "name":
                              "Tuesday", "chance": 60, "value": null}, ...],
                              "hours_ahead": 36, "ts": .., "source": "NWS forecast"}

"Any big weather coming?", "forecast heads-up", "what does the forecaster say?",
"put on your forecaster hat" answer from it.

Settings (in /etc/chatty/secrets.env):
    CHATTY_FORECASTER=0        turn the forecast desk off (default on)
    CHATTY_FORECAST_HOURS=36   how far ahead to look (12-72)
    CHATTY_FORECAST_SPEAK=0    notices only, never said
    CHATTY_FORECAST_PHONE=1    also send each heads-up to the phone (IFTTT, default off)
    CHATTY_FORECAST_HAT=0      no hat (for any weather talk)
    CHATTY_FORECAST_EVERY=1800 seconds between forecast checks
    and the thresholds above.

Try it on the Pi:  python3 src/forecaster.py   (prints what she'd say right now)
"""
from __future__ import annotations

import os
import random
import re
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

try:
    import quiet_hours
    import storage
except ImportError:  # running from another folder
    from . import quiet_hours, storage  # type: ignore


def _num(name: str, default: float, low: float, high: float) -> float:
    try:
        return min(high, max(low, float(os.getenv(name, str(default)))))
    except ValueError:
        return default


ENABLED = os.getenv("CHATTY_FORECASTER", "1") != "0"
HOURS = _num("CHATTY_FORECAST_HOURS", 36, 12, 72)
EVERY = _num("CHATTY_FORECAST_EVERY", 1800, 600, 7200)
FROM = _num("CHATTY_FORECAST_FROM", 9, 0, 23)
UNTIL = _num("CHATTY_FORECAST_UNTIL", 21, 1, 24)
SPEAK = os.getenv("CHATTY_FORECAST_SPEAK", "1") != "0"
PHONE = os.getenv("CHATTY_FORECAST_PHONE", "0") == "1"
HAT = os.getenv("CHATTY_FORECAST_HAT", "1") != "0"
STORM = _num("CHATTY_FORECAST_STORM", 40, 10, 100)
RAIN = _num("CHATTY_FORECAST_RAIN", 70, 10, 100)
SNOW = _num("CHATTY_FORECAST_SNOW", 30, 10, 100)
WIND = _num("CHATTY_FORECAST_WIND", 25, 10, 80)
GUST = _num("CHATTY_FORECAST_GUST", 40, 15, 120)
FREEZE = _num("CHATTY_FORECAST_FREEZE", 32, -20, 40)
HOT = _num("CHATTY_FORECAST_HOT", 100, 80, 130)
SOON = 12 * 3600          # at quiet times, only things this close go up as a notice
TOPIC = "chatty/forecast/outlook"
STATE_FILE = Path(os.getenv("CHATTY_FORECAST_STATE",
                            os.path.expanduser("~/.local/share/chatty/forecaster.json")))

KINDS = ("severe", "storms", "rain", "snow", "ice", "wind", "freeze", "heat")
WET = ("severe", "storms", "rain", "snow", "ice")     # what rain_watch may already cover


def _rain_watch_hours() -> float:
    try:
        import rain_watch
        return rain_watch.HOURS if rain_watch.ENABLED else 0.0
    except Exception:
        return 3.0


@dataclass
class Event:
    kind: str             # one of KINDS
    start: float          # unix time the forecast period starts
    name: str             # NWS period name: "Tonight", "Tuesday", "Tuesday Night"
    chance: int           # percent chance of precipitation (0 if none given)
    value: Optional[int]  # gust mph, low or high in F (wind / freeze / heat)
    heavy: bool = False   # "heavy rain" in the forecast words

    @property
    def key(self) -> str:
        return f"{int(self.start)}|{self.kind}"


def _ts(iso: Optional[str]) -> float:
    if not iso:
        return 0.0
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _int(v) -> int:
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return 0


def _wind(p: dict) -> Tuple[int, int]:
    """(strongest steady wind, strongest gust) in mph from '10 to 20 mph' and the words."""
    steady = max([int(n) for n in re.findall(r"\d+", str(p.get("windSpeed") or ""))] or [0])
    text = str(p.get("detailedForecast") or "")
    gusts = [int(n) for n in re.findall(r"gusts? (?:as high as|up to|around|near) (\d+)", text, re.I)]
    gust = max([int(n) for n in re.findall(r"\d+", str(p.get("windGust") or ""))] + gusts + [0])
    return steady, gust


def _temp_f(p: dict) -> Optional[int]:
    t = p.get("temperature")
    if isinstance(t, dict):            # some NWS answers use {"value": .., "unitCode": ..}
        t = t.get("value")
    if t is None:
        return None
    try:
        t = float(t)
    except (TypeError, ValueError):
        return None
    if str(p.get("temperatureUnit", "F")).upper().startswith("C"):
        t = t * 9 / 5 + 32
    return int(round(t))


def _has(text: str, *words: str) -> bool:
    return any(re.search(r"\b" + w + r"\b", text) for w in words)


def notable(periods: Sequence[dict], now: float, hours: float = HOURS) -> List[Event]:
    """The worth-a-word things in periods that start after now and within `hours`."""
    out: List[Event] = []
    horizon = now + hours * 3600
    for p in periods or []:
        if not isinstance(p, dict):
            continue
        start = _ts(p.get("startTime"))
        if not start or start <= now:
            continue        # already under way: today's weather is the briefing's job
        if start >= horizon:
            break
        name = str(p.get("name") or "").strip()
        text = (str(p.get("shortForecast") or "") + " " + str(p.get("detailedForecast") or "")).lower()
        pop = _int((p.get("probabilityOfPrecipitation") or {}).get("value"))
        found = []
        if _has(text, "thunderstorms?", "t-storms?", "tstms?") and pop >= STORM:
            found.append(Event("severe" if _has(text, "severe") else "storms", start, name, pop, None))
        elif _has(text, "rain", "showers", "drizzle") and pop >= RAIN and not _has(text, "freezing rain", "freezing drizzle"):
            found.append(Event("rain", start, name, pop, None, heavy=_has(text, "heavy rain")))
        if _has(text, "freezing rain", "freezing drizzle", "sleet", "ice", "wintry mix") and pop >= SNOW:
            found.append(Event("ice", start, name, pop, None))
        elif _has(text, "snow", "blizzard") and pop >= SNOW:
            found.append(Event("snow", start, name, pop, None))
        steady, gust = _wind(p)
        if steady >= WIND or gust >= GUST:
            found.append(Event("wind", start, name, pop, max(steady, gust)))
        temp = _temp_f(p)
        if temp is not None:
            if not p.get("isDaytime", True) and temp <= FREEZE:
                found.append(Event("freeze", start, name, pop, temp))
            elif p.get("isDaytime", True) and temp >= HOT:
                found.append(Event("heat", start, name, pop, temp))
        out.extend(found)
    return out


# what an NWS alert already in effect would have said (alerts.py), by kind
_ALERT_WORDS = {
    "severe": ("thunderstorm", "tornado"),
    "storms": ("thunderstorm", "tornado"),
    "rain": ("flood",),
    "snow": ("winter", "snow", "blizzard", "ice storm"),
    "ice": ("winter", "ice", "freezing", "sleet"),
    "wind": ("wind", "gale", "blizzard", "dust"),
    "freeze": ("freeze", "frost", "hard freeze", "cold"),
    "heat": ("heat",),
}


def covered_by_alert(e: Event, alert_names: Sequence[str]) -> bool:
    names = [str(n).lower() for n in alert_names or []]
    return any(w in n for n in names for w in _ALERT_WORDS.get(e.kind, ()))


# ----- words -----

def when_words(e: Event, now: float) -> str:
    """'tonight', 'tomorrow afternoon', 'tomorrow night', 'Wednesday', 'Wednesday night'."""
    name = e.name.strip()
    low = name.lower()
    if low in ("tonight", "this afternoon", "this evening", "overnight", "late afternoon"):
        return low
    day = time.localtime(e.start)
    today = time.localtime(now)
    tomorrow = time.localtime(now + 86400)
    night = "night" in low
    if (day.tm_year, day.tm_yday) == (today.tm_year, today.tm_yday):
        return "tonight" if night else "today"
    if (day.tm_year, day.tm_yday) == (tomorrow.tm_year, tomorrow.tm_yday):
        return "tomorrow night" if night else "tomorrow"
    return name or "soon"


def _piece(e: Event) -> str:
    if e.kind == "severe":
        return f"thunderstorms, about a {e.chance} percent chance, and some could be severe"
    if e.kind == "storms":
        return f"thunderstorms, about a {e.chance} percent chance"
    if e.kind == "rain":
        return f"{'heavy rain' if e.heavy else 'rain'}, about a {e.chance} percent chance"
    if e.kind == "snow":
        return f"snow, about a {e.chance} percent chance"
    if e.kind == "ice":
        return "freezing rain or sleet, so roads and steps could get slick"
    if e.kind == "wind":
        return f"strong wind, gusts up to {e.value} miles per hour"
    if e.kind == "freeze":
        return f"a freeze, with a low around {e.value}"
    if e.kind == "heat":
        return f"a scorcher, with a high around {e.value}"
    return e.kind


_TIPS = {
    "freeze": "Cover the tender plants.",
    "heat": "Drink plenty of water.",
    "wind": "Tie down anything that could blow away.",
    "ice": "Take it slow out there.",
    "severe": "Keep your phone's weather alerts on.",
}

INTROS = ["Weather hat on! Here's what's coming.",
          "Forecast desk, hat on!",
          "Hat on, it's forecast time!",
          "Your weather forecaster here, with a heads-up."]
CLOSERS = ["I'll keep an eye on it.", "I'll keep watching the sky.", "That's the forecast!", ""]


def _by_period(events: Sequence[Event]) -> List[List[Event]]:
    groups: Dict[float, List[Event]] = {}
    for e in sorted(events, key=lambda e: (e.start, KINDS.index(e.kind))):
        groups.setdefault(e.start, []).append(e)
    return [groups[k] for k in sorted(groups)]


def _join(items: List[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def sentences(events: Sequence[Event], now: float, limit: int = 2) -> str:
    """'Tomorrow: thunderstorms, about a 60 percent chance. Tomorrow night: a freeze...'"""
    out, tips = [], []
    for group in _by_period(events)[:limit]:
        when = when_words(group[0], now)
        out.append(f"{when[0].upper() + when[1:]}: {_join([_piece(e) for e in group])}.")
        for e in group:
            tip = _TIPS.get(e.kind)
            if tip and tip not in tips:
                tips.append(tip)
    return " ".join(out + tips[:2])


def spoken(events: Sequence[Event], now: float) -> str:
    return " ".join(x for x in (random.choice(INTROS), sentences(events, now), random.choice(CLOSERS)) if x)


_SHORT = {"severe": "severe storms?", "storms": "storms", "rain": "rain", "snow": "snow",
          "ice": "ice", "wind": "gusts", "freeze": "freeze", "heat": "heat"}


def screen_text(events: Sequence[Event], now: float) -> str:
    """'Forecast: tomorrow storms 60% · tomorrow night freeze, low 29'"""
    parts = []
    for group in _by_period(events)[:3]:
        bits = []
        for e in group:
            b = _SHORT[e.kind]
            if e.kind in ("severe", "storms", "rain", "snow"):
                b += f" {e.chance}%"
            elif e.kind == "wind":
                b += f" {e.value} mph"
            elif e.kind == "freeze":
                b += f", low {e.value}"
            elif e.kind == "heat":
                b += f", high {e.value}"
            bits.append(b)
        parts.append(f"{when_words(group[0], now)} {', '.join(bits)}")
    return ("Forecast: " + " · ".join(parts))[:300]


def news(events: Sequence[Event], now: float) -> dict:
    return {"events": [{"kind": e.kind, "start_ts": int(e.start), "name": e.name,
                        "chance": e.chance, "value": e.value} for e in events],
            "hours_ahead": HOURS, "ts": int(now), "source": "NWS forecast"}


def _next_evening(now: float) -> float:
    """Tomorrow at 6 PM: what the bedtime wind-down's 'tomorrow' covers."""
    d = time.localtime(now + 86400)
    return time.mktime((d.tm_year, d.tm_mon, d.tm_mday, 18, 0, 0, 0, 0, -1))


def _next_morning(now: float) -> float:
    """6 AM after tonight: what the morning briefing's 'tonight' covers."""
    d = time.localtime(now + 86400)
    return time.mktime((d.tm_year, d.tm_mon, d.tm_mday, 6, 0, 0, 0, 0, -1))


def _default_fetch() -> list:
    import weather_lookup
    return weather_lookup.get_forecast()["properties"]["periods"]


def _face_notice(text: str) -> None:
    import face_link
    face_link.notice(text)


def _phone(text: str) -> None:
    import phone
    phone.send(text)


class Desk:
    """Reads the forecast in a background thread. The voice node calls due(mode) from
    its main loop (via announcements.py) to get a heads-up to say now (or None)."""

    def __init__(self, fetch: Callable[[], list] = _default_fetch,
                 alerts: Callable[[], Sequence[str]] = lambda: [],
                 tucked_in: Callable[[float], bool] = lambda now: False,
                 publish: Optional[Callable[[str, dict], object]] = None,
                 notice: Callable[[str], None] = _face_notice,
                 phone: Callable[[str], None] = _phone,
                 is_night: Callable[[float], bool] = quiet_hours.is_night,
                 clock: Callable[[], float] = time.time,
                 state_file: Optional[Path] = STATE_FILE,
                 rain_hours: Optional[float] = None):
        self.fetch, self.alerts, self.tucked_in, self.publish = fetch, alerts, tucked_in, publish
        self.notice, self.phone, self.is_night, self.clock = notice, phone, is_night, clock
        self.state_file = state_file
        self.rain_hours = _rain_watch_hours() if rain_hours is None else rain_hours
        self.lock = threading.Lock()
        self.told: Dict[str, dict] = {}       # key -> {"at", "start", "said"}
        self.pending: List[Event] = []
        self.latest: List[Event] = []
        self.ok = False
        self._load()

    # ----- remembering across restarts -----
    def _load(self) -> None:
        if not self.state_file:
            return
        d = storage.load_json(self.state_file, {})
        told = d.get("told") if isinstance(d, dict) else None
        if isinstance(told, dict):
            self.told = {k: v for k, v in told.items() if isinstance(v, dict)}

    def _save(self, now: float) -> None:
        self.told = {k: v for k, v in self.told.items() if float(v.get("start", 0)) > now - 86400}
        if not self.state_file:
            return
        try:
            storage.save_json(self.state_file, {"told": self.told})
        except OSError as e:
            print("Forecast desk: couldn't save state:", repr(e), flush=True)

    def _mark(self, events: Sequence[Event], now: float, said: bool) -> None:
        for e in events:
            was = self.told.get(e.key, {})
            self.told[e.key] = {"at": now, "start": e.start, "said": bool(said or was.get("said"))}

    def _alert_names(self) -> List[str]:
        try:
            return [getattr(a, "event", a) for a in (self.alerts() or [])]
        except Exception:
            return []

    def _fresh(self, events: Sequence[Event], now: float) -> List[Event]:
        names = self._alert_names()
        out = []
        for e in events:
            if e.key in self.told or covered_by_alert(e, names):
                continue
            if e.kind in WET and e.start - now < self.rain_hours * 3600:
                continue        # rain_watch.py gives the "close the windows" heads-up for these
            out.append(e)
        return out

    def _speaking_time(self, now: float) -> bool:
        if not SPEAK or self.is_night(now):
            return False
        hour = time.localtime(now).tm_hour + time.localtime(now).tm_min / 60
        if not FROM <= hour < UNTIL:
            return False
        try:
            return not self.tucked_in(now)
        except Exception:
            return True

    # ----- one look at the forecast -----
    def check_once(self, now: Optional[float] = None) -> None:
        now = self.clock() if now is None else now
        try:
            periods = self.fetch()
            self.ok = True
        except Exception as e:
            self.ok = False
            print("Forecast desk: forecast check failed:", repr(e), flush=True)
            return
        events = notable(periods, now)
        show: List[Event] = []
        with self.lock:
            self.latest = events
            fresh = self._fresh(events, now)
            try:
                tucked = bool(self.tucked_in(now))
            except Exception:
                tucked = False
            if tucked:
                # the wind-down already gave tomorrow's numbers: those count as told
                covered = [e for e in fresh if e.start < _next_evening(now)]
                self._mark(covered, now, said=True)
                fresh = [e for e in fresh if e not in covered]
            if fresh and self._speaking_time(now):
                show = fresh
                self.pending = fresh
                self._mark(fresh, now, said=False)
            elif fresh:
                show = [e for e in fresh if e.start - now <= SOON]
                self._mark(show, now, said=False)      # the rest waits for the daytime
            if fresh or tucked:
                self._save(now)
        if self.publish:
            try:
                self.publish(TOPIC, news(events, now))
            except Exception as e:
                print("Forecast desk: couldn't post the outlook:", repr(e), flush=True)
        if show:
            text = screen_text(show, now)
            print("Forecast desk:", text, flush=True)
            try:
                self.notice(text)
            except Exception as e:
                print("Forecast desk: couldn't show the notice:", repr(e), flush=True)
            if PHONE:
                try:
                    self.phone("Chatty: " + text)
                except Exception as e:
                    print("Forecast desk: phone alert failed:", repr(e), flush=True)

    def run_forever(self) -> None:
        time.sleep(60)      # let the alerts and the node network start first
        while True:
            self.check_once()
            time.sleep(EVERY)

    def start(self) -> None:
        if ENABLED:
            threading.Thread(target=self.run_forever, daemon=True, name="forecast-desk").start()

    # ----- for the voice node's main loop -----
    def due(self, mode: str, now: Optional[float] = None) -> Optional[str]:
        """The heads-up to say now, only while she's free ('sleep' = waiting for her name)."""
        if mode != "sleep":
            return None
        now = self.clock() if now is None else now
        with self.lock:
            if not self.pending:
                return None
            if not self._speaking_time(now):
                self.pending = []      # it got late: the notice says it
                return None
            names = self._alert_names()
            events = [e for e in self.pending if e.start > now and not covered_by_alert(e, names)
                      and not self.told.get(e.key, {}).get("said")]
            self.pending = []
            if not events:
                return None
            self._mark(events, now, said=True)
            self._save(now)
        return spoken(events, now)

    # ----- the morning briefing's share -----
    def briefing_line(self, now: Optional[float] = None) -> Tuple[str, str]:
        """(spoken, short) for the things coming before tomorrow morning, said in the
        briefing so the desk doesn't repeat them. Rain is left out: the briefing's own
        'rain chances for today' line has it."""
        now = self.clock() if now is None else now
        with self.lock:
            soon = [e for e in self.latest if e.start < _next_morning(now)
                    and not self.told.get(e.key, {}).get("said")
                    and not covered_by_alert(e, self._alert_names())]
            if not soon:
                return "", ""
            self._mark(soon, now, said=True)
            self._save(now)
        tell = [e for e in soon if e.kind != "rain"]
        if not tell:
            return "", ""
        return "Forecast heads-up. " + sentences(tell, now), screen_text(tell, now).replace("Forecast: ", "")

    # ----- "Hey Chatty, any big weather coming?" -----
    def answer(self, now: Optional[float] = None) -> str:
        now = self.clock() if now is None else now
        with self.lock:
            events = [e for e in self.latest if e.start > now]
            ok = self.ok
        if not events:
            if not ok:
                return "I can't reach the weather service right now, so my forecaster hat is just for show."
            return (f"Nothing big in the next {int(HOURS)} hours: no storms, freezes, strong wind "
                    "or extreme heat in the forecast.")
        return sentences(events, now, limit=3)


ASK = re.compile(r"\b(any|big|bad|severe|notable|rough|nasty) weather (coming|ahead|on the way|this week|soon)\b|"
                 r"\bforecast(er)? (desk|heads.?up|report)\b|\bwhat does the (weather )?forecaster say\b|"
                 r"\b(put on|wear|where'?s|grab) (your|the) (weather |forecast(er)? |weather forecaster )hat\b|"
                 r"\b(forecaster|forecast|weather) hat\b")


def asked(prompt: str) -> bool:
    return bool(ASK.search((prompt or "").lower()))


def asked_hat(prompt: str) -> bool:
    """'Put on your forecaster hat': the full weather report with the hat on."""
    return bool(re.search(r"\b(put on|wear|grab|where'?s) (your|the) .*hat\b", (prompt or "").lower())) and \
        bool(re.search(r"\b(weather|forecast|forecaster)\b", (prompt or "").lower()))


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import settings
        settings.load()
    except Exception:
        pass
    now = time.time()
    events = notable(_default_fetch(), now)
    print(f"Looking {HOURS:g} hours ahead (periods that haven't started yet):")
    if events:
        print(" Says:", spoken(events, now))
        print(" Face:", screen_text(events, now))
    else:
        print(" Nothing notable.")
