import calendar
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ["TZ"] = "UTC"
time.tzset()
for k in list(os.environ):
    if k.startswith("CHATTY_POLLEN"):
        os.environ.pop(k)
os.environ["CHATTY_POLLEN_COUNT_NAME"] = "the Test Clinic"
import pollen  # noqa: E402
import pollen_count  # noqa: E402

DAY = float(calendar.timegm((2026, 11, 30, 0, 0, 0)))   # Monday, midnight (UTC in these tests)

SHEET = """Today’s Local Pollen Count,,
Test Allergy Pollen Report,,
,,
"Monday, November 30, 2026",,
,,
Pollen Type,Count,Severity
Molds,740,Moderate
Mt cedar,20,Light
"""


def test_parse_the_published_table():
    rec = pollen_count.parse(SHEET)
    assert rec == {"date": "2026-11-30", "items": [["Molds", 740, "Moderate"], ["Mt cedar", 20, "Light"]]}
    assert pollen_count.parse("nothing,here\n1,2\n") is None
    big = SHEET.replace("Mt cedar,20,Light", 'Mt cedar,"3,450",High')
    assert pollen_count.parse(big)["items"][1] == ["Mt cedar", 3450, "High"]


def test_describe_credits_the_station():
    rec = pollen_count.parse(SHEET)
    said = pollen_count.describe(rec, DAY + 11 * 3600)
    assert said == "Today's pollen count from the Test Clinic: mold 740, moderate; and mountain cedar 20, light."
    later = pollen_count.describe(rec, DAY + 2 * 86400 + 3600)
    assert later.startswith("Monday's pollen count from the Test Clinic: mold 740")
    high = pollen_count.parse(SHEET.replace("Mt cedar,20,Light", "Mt cedar,3450,High"))
    assert "keep the windows closed" in pollen_count.describe(high, DAY + 11 * 3600)
    assert pollen_count.screen_text(high) == "Pollen count: mold 740 (moderate), mountain cedar 3,450 (high)"


class Rig:
    def __init__(self, text=SHEET, state_file=None):
        self.calls, self.text, self.notes = 0, text, []

        def fetch():
            self.calls += 1
            if isinstance(self.text, Exception):
                raise self.text
            return self.text
        self.s = pollen_count.Station(fetch=fetch, notice=self.notes.append, state_file=state_file,
                                      on=lambda: True)


def test_reads_only_once_a_day_after_the_read_time():
    r = Rig()
    assert not r.s.check(DAY + 9 * 3600)            # 9 AM: before 10:00
    assert r.calls == 0
    assert r.s.check(DAY + 10 * 3600 + 60)
    for k in range(1, 20):                          # the rest of the day: no more reads
        r.s.check(DAY + 10 * 3600 + k * 600)
    assert r.calls == 1
    assert r.s.today(DAY + 15 * 3600)["items"][0][1] == 740
    r.s.check(DAY + 86400 + 10 * 3600 + 5)          # next day: one more
    assert r.calls == 2


def test_a_failed_read_still_counts_as_the_days_one_try():
    r = Rig(text=OSError("down"))
    assert not r.s.check(DAY + 10 * 3600 + 1)
    r.text = SHEET
    assert not r.s.check(DAY + 11 * 3600)
    assert r.calls == 1


def test_high_count_puts_a_notice_up():
    r = Rig(SHEET.replace("Mt cedar,20,Light", "Mt cedar,3450,High"))
    r.s.check(DAY + 10 * 3600 + 1)
    assert r.notes == ["Pollen count: mold 740 (moderate), mountain cedar 3,450 (high)"]
    quiet = Rig()
    quiet.s.check(DAY + 10 * 3600 + 1)
    assert quiet.notes == []


def test_remembers_the_days_read_across_restarts():
    path = Path(tempfile.mkdtemp()) / "pollen_count.json"
    a = Rig(state_file=path)
    a.s.check(DAY + 10 * 3600 + 1)
    b = Rig(state_file=path)
    b.s.check(DAY + 12 * 3600)
    assert b.calls == 0 and b.s.today(DAY + 12 * 3600)


def test_pollen_answer_prefers_the_measured_count():
    r = Rig()
    p = pollen.Pollen(fetch=lambda: {}, clock=lambda: DAY + 12 * 3600, state_file=None,
                      on=lambda: False, station=r.s)
    assert p.answer("what's the pollen count") == "Today's pollen count isn't posted yet. I'll read it later this morning."
    r.s.check(DAY + 10 * 3600 + 1)
    assert p.answer("what's the pollen count").startswith("Today's pollen count from the Test Clinic: mold 740")
    assert "only get the measured pollen count for today" in p.answer("pollen tomorrow")
    nothing = pollen.Pollen(fetch=lambda: {}, clock=lambda: DAY, state_file=None, on=lambda: False)
    assert nothing.answer("pollen") == pollen.NO_KEY


def test_needs_an_https_address():
    os.environ["CHATTY_POLLEN_COUNT_URL"] = "http://example.invalid/sheet.csv"
    assert not pollen_count.enabled()
    os.environ["CHATTY_POLLEN_COUNT_URL"] = "https://example.invalid/sheet.csv"
    assert pollen_count.enabled()
    os.environ["CHATTY_POLLEN_COUNT"] = "0"
    assert not pollen_count.enabled()
    os.environ.pop("CHATTY_POLLEN_COUNT")
    os.environ.pop("CHATTY_POLLEN_COUNT_URL")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
