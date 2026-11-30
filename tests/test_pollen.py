import calendar
import json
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
import pollen  # noqa: E402

NOON = float(calendar.timegm((2026, 4, 2, 12, 0, 0)))


def _type(code, value, cat):
    info = {"code": code, "displayName": code.title(), "inSeason": value is not None}
    if value is not None:
        info["indexInfo"] = {"code": "UPI", "value": value, "category": cat}
    return info


def _plant(name, value):
    return {"code": name.upper(), "displayName": name, "inSeason": True,
            "indexInfo": {"code": "UPI", "value": value, "category": "x"}}


def _google(tree=4, grass=1, weed=None, plants=(("Oak", 4), ("Juniper", 3), ("Birch", 1))):
    day = lambda d: {"date": {"year": 2026, "month": 4, "day": d},
                     "pollenTypeInfo": [_type("TREE", tree, "High"), _type("GRASS", grass, "Very Low"),
                                        _type("WEED", weed, "None")],
                     "plantInfo": [_plant(n, v) for n, v in plants]}
    return {"regionCode": "US", "dailyInfo": [day(2), day(3)]}


class Rig:
    def __init__(self, data=None, on=True, state_file=None):
        self.calls = 0
        self.data = data or _google()
        self.posts = []

        def fetch():
            self.calls += 1
            if isinstance(self.data, Exception):
                raise self.data
            return self.data
        self.p = pollen.Pollen(fetch=fetch, publish=lambda t, b: self.posts.append((t, b)),
                               clock=lambda: NOON, state_file=state_file, on=lambda: on)


def test_parse_and_describe():
    days = pollen.parse(_google())
    assert days[0]["date"] == "2026-04-02" and days[0]["tree"] == 4 and days[0]["weed"] is None
    assert days[0]["plants"][0] == ["Oak", 4]
    said = pollen.describe(days[0])
    assert said.startswith("Pollen forecast for today: tree pollen is high, mostly oak and juniper.")
    assert "Grass is very low." in said and "keep the windows closed" in said
    assert pollen.describe(pollen.parse(_google(tree=1, grass=0))[0]) == "Pollen is very low today. A good day to be outside."
    assert "out of season" in pollen.describe(pollen.parse(_google(tree=None, grass=None))[0])


def test_answer_briefing_and_news():
    r = Rig()
    assert r.p.refresh(NOON) and r.calls == 1
    assert "tree pollen is high" in r.p.answer("what's the pollen like")
    assert r.p.answer("pollen tomorrow").startswith("Pollen forecast for tomorrow")
    said, short = r.p.briefing_line(NOON)
    assert said.startswith("Pollen is high today, mostly oak and juniper.") and short == "Pollen high"
    topic, body = r.posts[-1]
    assert topic == "chatty/pollen" and body["tree"] == 4 and body["top"][:2] == ["Oak", "Juniper"]
    low = Rig(_google(tree=2))
    low.p.refresh(NOON)
    assert low.p.briefing_line(NOON) == ("", "")


def test_few_lookups_and_a_daily_cap():
    r = Rig()
    r.p.refresh(NOON)
    r.p.refresh(NOON + 3600)                 # still fresh: no new lookup
    assert r.calls == 1
    r.data = RuntimeError("down")
    for k in range(10):                      # failing all day: never more than the cap
        r.p.refresh(NOON + 9 * 3600 + k, force=True)
    assert r.calls == pollen.MAX_DAY


def test_no_key_is_honest_and_quiet():
    r = Rig(on=False)
    assert r.p.answer("pollen count") == pollen.NO_KEY and r.calls == 0
    assert r.p.briefing_line(NOON) == ("", "")
    assert not r.p.refresh(NOON)


def test_kept_on_disk_so_restarts_dont_ask_again():
    path = Path(tempfile.mkdtemp()) / "pollen.json"
    a = Rig(state_file=path)
    a.p.refresh(NOON)
    assert oct(os.stat(path).st_mode & 0o777) == "0o600"
    assert "CHATTY_POLLEN_KEY" not in path.read_text()
    b = Rig(state_file=path)
    b.p.refresh(NOON + 60)
    assert b.calls == 0 and "high" in b.p.answer("pollen")


def test_key_goes_in_a_header_not_the_address():
    seen = {}

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps(_google()).encode()

    def fake_open(req, timeout=0):
        seen["url"], seen["key"] = req.full_url, req.get_header("X-goog-api-key")
        return Resp()

    os.environ["CHATTY_POLLEN_KEY"] = "secret-test-key"
    real = pollen.urllib.request.urlopen
    pollen.urllib.request.urlopen = fake_open
    try:
        pollen.fetch()
    finally:
        pollen.urllib.request.urlopen = real
        os.environ.pop("CHATTY_POLLEN_KEY")
    assert seen["key"] == "secret-test-key" and "secret" not in seen["url"]
    assert "location.latitude=" in seen["url"] and "days=2" in seen["url"]


def test_asked():
    assert pollen.asked("what's the pollen count")
    assert pollen.asked("is it a bad allergy day")
    assert pollen.asked("how are my allergies today")
    assert not pollen.asked("i have allergies to cats")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
