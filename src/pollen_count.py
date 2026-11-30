"""
The measured pollen count from a local pollen station (optional).

Some allergy clinics run a pollen station certified by the National Allergy Bureau:
each morning someone reads a slide from an air sampler under a microscope and posts
the count (grains or spores per cubic meter of air). That's real, measured data,
better than any model's forecast. When the station publishes it as a plain table
(for example a published Google Sheet, read as CSV), Chatty can read it, with the
station's permission.

How she treats it (Vincent's promise to the station, 2026-11-30):
  - She reads it at most ONCE a day: the first check at or after
    CHATTY_POLLEN_COUNT_TIME (10:00, after the morning count is usually posted).
    A failed read still counts as that day's one try.
  - She credits the station by name whenever she says it (CHATTY_POLLEN_COUNT_NAME).
  - She never republishes it: it's said aloud and shown on her own face only (not
    posted on the node network).
  - If the station asks her to stop: empty CHATTY_POLLEN_COUNT_URL (or
    CHATTY_POLLEN_COUNT=0) and she stops.

The table she understands (the header row can be anywhere; the date is any line
like "Monday, November 30, 2026"):

    Pollen Type,Count,Severity
    Molds,740,Moderate
    Mt cedar,20,Light

"What's the pollen count?" gives today's count when it's posted ("Today's count from
<station>: mountain cedar 20, light, and molds 740, moderate."); a High or Very High
reading puts a notice on her face once. Before it's posted, or for tomorrow, the
Google forecast (pollen.py) answers instead, when that's set up.

Settings (in /etc/chatty/secrets.env only, never in the repo: the address points to a city):
    CHATTY_POLLEN_COUNT_URL=https://...output=csv   the station's published table
    CHATTY_POLLEN_COUNT_NAME=...                    the station's name, said as credit
    CHATTY_POLLEN_COUNT_TIME=10:00                  the once-a-day read, at or after this
    CHATTY_POLLEN_COUNT=0                           off

Try it on the Pi:  python3 src/pollen_count.py   (reads it once now)
"""
from __future__ import annotations

import csv
import io
import os
import re
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional

try:
    import storage
except ImportError:  # running from another folder
    from . import storage  # type: ignore


def url() -> str:
    u = os.getenv("CHATTY_POLLEN_COUNT_URL", "").strip()
    return u if u.startswith("https://") else ""


def enabled() -> bool:
    return bool(url()) and os.getenv("CHATTY_POLLEN_COUNT", "1") != "0"


def station_name() -> str:
    return os.getenv("CHATTY_POLLEN_COUNT_NAME", "").strip()[:60] or "the local pollen station"


def read_minute() -> int:
    raw = os.getenv("CHATTY_POLLEN_COUNT_TIME", "10:00").strip()
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?", raw)
    if not m or int(m.group(1)) > 23 or int(m.group(2) or 0) > 59:
        return 600
    return int(m.group(1)) * 60 + int(m.group(2) or 0)


STATE_FILE = Path(os.getenv("CHATTY_POLLEN_COUNT_STATE",
                            os.path.expanduser("~/.local/share/chatty/pollen_count.json")))
HIGH_WORDS = ("high", "very high", "extreme")
_NAMES = {"mt cedar": "mountain cedar", "mt. cedar": "mountain cedar", "molds": "mold", "mold spores": "mold"}


def fetch(timeout: float = 15) -> str:
    req = urllib.request.Request(url(), headers={"User-Agent": "ChattyNode/0.2 (once a day, home use)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(200_000).decode("utf-8", "replace")


def _parse_date(text: str) -> Optional[str]:
    text = re.sub(r"\s+", " ", text.strip().strip('"'))
    for fmt in ("%A, %B %d, %Y", "%B %d, %Y", "%m/%d/%Y", "%Y-%m-%d", "%A, %b %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _number(text: str) -> Optional[int]:
    t = (text or "").replace(",", "").strip()
    try:
        return int(round(float(t)))
    except ValueError:
        return None


def parse(text: str) -> Optional[dict]:
    """{"date": "2026-11-30" or None, "items": [["Molds", 740, "Moderate"], ...]} or None."""
    rows = list(csv.reader(io.StringIO(text or "")))
    date, items, in_table = None, [], False
    for row in rows:
        cells = [c.strip() for c in row]
        if not any(cells):
            if items:
                break           # the table ended
            continue
        if date is None and not in_table:
            for c in cells:
                d = _parse_date(c) if c else None
                if d:
                    date = d
                    break
        low = [c.lower() for c in cells]
        if not in_table and low and "count" in low and any("type" in c or "pollen" in c for c in low):
            in_table = True
            continue
        if in_table and len(cells) >= 2 and cells[0]:
            n = _number(cells[1])
            if n is None:
                if items:
                    break
                continue
            sev = cells[2] if len(cells) > 2 else ""
            items.append([cells[0][:40], max(0, n), sev[:20]])
    if not items:
        return None
    return {"date": date, "items": items[:12]}


def _say_name(name: str) -> str:
    n = name.strip().lower()
    return _NAMES.get(n, n)


def describe(rec: dict, now: float) -> str:
    """'Today's count from STAAMP: mountain cedar 20, light, and mold 740, moderate.'"""
    parts = []
    for name, n, sev in rec.get("items") or []:
        parts.append(f"{_say_name(name)} {n:,}" + (f", {sev.lower()}" if sev else ""))
    if not parts:
        return ""
    joined = parts[0] if len(parts) == 1 else "; ".join(parts[:-1]) + "; and " + parts[-1]
    today = time.strftime("%Y-%m-%d", time.localtime(now))
    if rec.get("date") == today or rec.get("date") is None:
        when = "Today's pollen count"
    else:
        try:
            when = datetime.strptime(rec["date"], "%Y-%m-%d").strftime("%A") + "'s pollen count"
        except ValueError:
            when = "The latest pollen count"
    line = f"{when} from {station_name()}: {joined}."
    if any(str(sev).lower() in HIGH_WORDS for _, _, sev in rec.get("items") or []):
        line += " If you have allergies, keep the windows closed."
    return line


def screen_text(rec: dict) -> str:
    bits = [f"{_say_name(n)} {c:,}" + (f" ({s.lower()})" if s else "") for n, c, s in rec.get("items") or []]
    return ("Pollen count: " + ", ".join(bits))[:300]


def _face_notice(text: str) -> None:
    import face_link
    face_link.notice(text)


class Station:
    """Reads the station's table once a day in the background."""

    def __init__(self, fetch: Callable[[], str] = fetch, clock: Callable[[], float] = time.time,
                 notice: Callable[[str], None] = _face_notice, state_file: Optional[Path] = STATE_FILE,
                 on: Optional[Callable[[], bool]] = None):
        self.fetch, self.clock, self.notice, self.state_file = fetch, clock, notice, state_file
        self.on = on or enabled
        self.lock = threading.Lock()
        self.record: Optional[dict] = None
        self.tried = ""            # the date of the day's one read
        self.error = ""
        d = storage.load_json(state_file, {}) if state_file else {}
        if isinstance(d, dict):
            self.record = d.get("record") if isinstance(d.get("record"), dict) else None
            self.tried = str(d.get("tried") or "")

    def _save(self) -> None:
        if not self.state_file:
            return
        try:
            storage.save_json(self.state_file, {"record": self.record, "tried": self.tried})
        except OSError as e:
            print("Pollen count: couldn't save:", repr(e), flush=True)

    def check(self, now: Optional[float] = None) -> bool:
        """The day's one read, at or after the read time. True if it got a table."""
        now = self.clock() if now is None else now
        if not self.on():
            return False
        lt = time.localtime(now)
        today = time.strftime("%Y-%m-%d", lt)
        with self.lock:
            if self.tried == today or lt.tm_hour * 60 + lt.tm_min < read_minute():
                return False
            self.tried = today          # once a day, even if it fails
            self._save()
        try:
            rec = parse(self.fetch())
        except Exception as e:
            self.error = type(e).__name__ + (f" {e.code}" if hasattr(e, "code") else "")
            print("Pollen count: read failed:", self.error, flush=True)
            return False
        if not rec:
            self.error = "no table"
            print("Pollen count: the table wasn't there today", flush=True)
            return False
        rec["fetched"] = now
        with self.lock:
            self.record, self.error = rec, ""
            self._save()
        print("Pollen count:", screen_text(rec), flush=True)
        if rec.get("date") in (today, None) and any(
                str(s).lower() in HIGH_WORDS for _, _, s in rec["items"]):
            try:
                self.notice(screen_text(rec))
            except Exception as e:
                print("Pollen count: couldn't show the notice:", repr(e), flush=True)
        return True

    def today(self, now: Optional[float] = None) -> Optional[dict]:
        """Today's count, if it's been read and the station dated it today."""
        now = self.clock() if now is None else now
        rec = self.record
        if not rec or not self.on():
            return None
        if rec.get("date") == time.strftime("%Y-%m-%d", time.localtime(now)):
            return rec
        return None

    def latest(self, max_days: int = 4, now: Optional[float] = None) -> Optional[dict]:
        """The last count read, if it's no older than max_days."""
        now = self.clock() if now is None else now
        rec = self.record
        if not rec or not self.on():
            return None
        if now - float(rec.get("fetched", 0) or 0) > max_days * 86400:
            return None
        return rec

    def run_forever(self) -> None:
        while True:
            try:
                self.check()
            except Exception as e:
                print("Pollen count: check failed:", type(e).__name__, flush=True)
            time.sleep(300)

    def start(self) -> None:
        if self.on():
            threading.Thread(target=self.run_forever, daemon=True, name="pollen-count").start()


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import settings
        settings.load()
    except Exception:
        pass
    if not enabled():
        print("No CHATTY_POLLEN_COUNT_URL in /etc/chatty/secrets.env (or CHATTY_POLLEN_COUNT=0), so it's off.")
        sys.exit(0)
    rec = parse(fetch())
    if not rec:
        print("Read it, but couldn't find the count table.")
    else:
        print("Says:", describe(rec, time.time()))
        print("Face:", screen_text(rec))
