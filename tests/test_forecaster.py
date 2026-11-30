import calendar
import os
import random
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ["TZ"] = "UTC"
time.tzset()
os.environ["CHATTY_NIGHT_MODE"] = "0"
for k in list(os.environ):
    if k.startswith("CHATTY_FORECAST"):
        os.environ.pop(k)
import forecaster  # noqa: E402

NOON = float(calendar.timegm((2026, 11, 30, 12, 0, 0)))   # a Monday, noon (UTC in these tests)


def _iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def _period(name, start, hours=12, short="Sunny", pop=0, temp=60, day=True, wind="5 mph", detail=""):
    return {"name": name, "startTime": _iso(start), "endTime": _iso(start + hours * 3600),
            "isDaytime": day, "temperature": temp, "temperatureUnit": "F", "windSpeed": wind,
            "shortForecast": short, "detailedForecast": detail,
            "probabilityOfPrecipitation": {"unitCode": "wmoUnit:percent", "value": pop}}


def _week(**changes):
    """This Afternoon (started), Tonight 6 PM, Tuesday 6 AM, Tuesday Night 6 PM, Wednesday."""
    base = [dict(name="This Afternoon", start=NOON - 3600, hours=7),
            dict(name="Tonight", start=NOON + 6 * 3600, day=False, temp=45),
            dict(name="Tuesday", start=NOON + 18 * 3600),
            dict(name="Tuesday Night", start=NOON + 30 * 3600, day=False, temp=45),
            dict(name="Wednesday", start=NOON + 42 * 3600)]
    for i, kw in changes.items():
        base[int(i[1:])].update(kw)
    return [_period(**b) for b in base]


class Rig:
    def __init__(self, periods=None, alerts=(), night=False, tucked=False):
        self.periods = periods or _week()
        self.notes, self.alerts, self.night, self.tucked = [], list(alerts), night, tucked
        self.posts = []
        self.d = forecaster.Desk(fetch=lambda: self.periods, alerts=lambda: self.alerts,
                                 tucked_in=lambda now: self.tucked, notice=self.notes.append,
                                 publish=lambda t, b: self.posts.append((t, b)),
                                 phone=lambda text: None, is_night=lambda now: self.night,
                                 state_file=None, rain_hours=3)


def test_finds_storms_freeze_wind_heat_and_skips_started_periods():
    ps = _week(p0=dict(short="Thunderstorms", pop=90),                         # under way: not ours
               p2=dict(short="Showers And Thunderstorms Likely", pop=60),
               p3=dict(temp=28, wind="15 to 20 mph", detail="Gusts as high as 45 mph."),
               p4=dict(temp=103, short="Sunny"))
    kinds = [(e.name, e.kind) for e in forecaster.notable(ps, NOON)]
    assert ("This Afternoon", "storms") not in kinds
    assert ("Tuesday", "storms") in kinds
    assert ("Tuesday Night", "freeze") in kinds and ("Tuesday Night", "wind") in kinds
    assert all(e.start < NOON + 36 * 3600 for e in forecaster.notable(ps, NOON))
    assert ("Wednesday", "heat") in [(e.name, e.kind) for e in forecaster.notable(ps, NOON, hours=48)]


def test_severe_heavy_snow_and_ice_words():
    ps = _week(p1=dict(short="Thunderstorms", pop=70, detail="Some storms could be severe."),
               p2=dict(short="Heavy Rain", pop=80),
               p3=dict(short="Freezing Rain", pop=50))
    got = {(e.name, e.kind): e for e in forecaster.notable(ps, NOON)}
    assert ("Tonight", "severe") in got
    assert got[("Tuesday", "rain")].heavy
    assert ("Tuesday Night", "ice") in got and ("Tuesday Night", "rain") not in got
    ps = _week(p2=dict(short="Snow Likely", pop=70))
    assert [e.kind for e in forecaster.notable(ps, NOON)] == ["snow"]
    # a small chance is no news
    assert forecaster.notable(_week(p2=dict(short="Slight Chance Rain", pop=20)), NOON) == []


def test_said_once_with_notice_in_the_daytime():
    r = Rig(_week(p2=dict(short="Thunderstorms Likely", pop=70)))
    r.d.check_once(NOON)
    assert len(r.notes) == 1 and r.notes[0].startswith("Forecast: tomorrow storms 70%")
    assert r.d.due("active", NOON + 10) is None          # busy: later
    text = r.d.due("sleep", NOON + 20)
    assert "Tomorrow: thunderstorms, about a 70 percent chance." in text
    assert r.d.due("sleep", NOON + 30) is None
    for k in range(1, 4):                                  # still in the forecast: no nagging
        r.d.check_once(NOON + k * 1800)
    assert len(r.notes) == 1 and r.d.due("sleep", NOON + 4 * 1800) is None
    assert r.posts and r.posts[-1][0] == "chatty/forecast/outlook"
    assert r.posts[-1][1]["events"][0]["kind"] == "storms"


def test_leaves_soon_rain_to_rain_watch_and_alerts_to_alerts():
    r = Rig(_week(p1=dict(short="Rain Likely", pop=90)))
    r.d.check_once(NOON + 4 * 3600)       # tonight starts in 2 hours: rain_watch's job
    assert r.notes == [] and r.d.due("sleep", NOON + 4 * 3600) is None
    r = Rig(_week(p1=dict(temp=27)), alerts=["Freeze Warning"])
    r.d.check_once(NOON)
    assert r.notes == []
    r = Rig(_week(p3=dict(wind="25 to 35 mph")), alerts=["Wind Advisory"])
    r.d.check_once(NOON)
    assert r.notes == []


def test_night_notice_only_for_soon_things():
    r = Rig(_week(p2=dict(short="Thunderstorms", pop=60), p3=dict(temp=25)), night=True)
    r.d.check_once(NOON)                   # (pretend it's night) Tuesday 18 h away, Tuesday Night 30 h
    assert r.notes == [] and r.d.due("sleep", NOON) is None
    r.d.check_once(NOON + 7 * 3600)        # now Tuesday is 11 h away: a notice
    assert len(r.notes) == 1 and "storms" in r.notes[0]
    r.night = False
    r.d.check_once(NOON + 21 * 3600)       # 9 AM Tuesday: the freeze tonight gets said
    text = r.d.due("sleep", NOON + 21 * 3600 + 5)
    assert text and "Tonight: a freeze" in text and "thunderstorms" not in text


def test_bedtime_counts_tomorrow_as_told():
    r = Rig(_week(p2=dict(short="Thunderstorms", pop=60)), tucked=True)
    r.d.check_once(NOON + 10 * 3600)        # 10 PM, after the wind-down
    assert r.notes == []
    r.tucked = False
    r.d.check_once(NOON + 21 * 3600 - 7200)  # next morning
    assert r.d.due("sleep", NOON + 19 * 3600) is None


def test_briefing_line_says_tonight_and_desk_does_not_repeat():
    r = Rig(_week(p1=dict(temp=29), p2=dict(short="Thunderstorms", pop=60)), night=True)
    morning = NOON - 4.5 * 3600            # 7:30 AM
    r.d.check_once(morning)
    said, short = r.d.briefing_line(morning)
    assert said.startswith("Forecast heads-up.") and "Tonight: a freeze, with a low around 29." in said
    assert "Cover the tender plants." in said and "freeze" in short
    r.night = False
    r.d.check_once(morning + 1800 * 4)     # 9:30: only Tuesday's storms are new
    text = r.d.due("sleep", morning + 1800 * 4 + 5)
    assert "thunderstorms" in text and "freeze" not in text


def test_answer_and_asked():
    r = Rig()
    r.d.check_once(NOON)
    assert r.d.answer(NOON).startswith("Nothing big in the next 36 hours")
    r = Rig(_week(p3=dict(temp=30)))
    r.d.check_once(NOON)
    assert "Tomorrow night: a freeze" in r.d.answer(NOON)
    bad = forecaster.Desk(fetch=lambda: 1 / 0, state_file=None)
    bad.check_once(NOON)
    assert "can't reach" in bad.answer(NOON)
    assert forecaster.asked("any big weather coming")
    assert forecaster.asked_hat("put on your forecaster hat")
    assert not forecaster.asked("what's the weather")
    assert not forecaster.asked_hat("put on your hat")


def test_when_words_and_screen():
    random.seed(1)
    e = forecaster.Event("wind", NOON + 30 * 3600, "Tuesday Night", 0, 45)
    assert forecaster.when_words(e, NOON) == "tomorrow night"
    e2 = forecaster.Event("heat", NOON + 66 * 3600, "Thursday", 0, 104)
    assert forecaster.when_words(e2, NOON) == "Thursday"
    assert forecaster.screen_text([e, e2], NOON) == \
        "Forecast: tomorrow night gusts 45 mph · Thursday heat, high 104"


def test_remembers_across_restarts(tmp=None):
    import tempfile
    path = os.path.join(tempfile.mkdtemp(), "forecaster.json")
    ps = _week(p2=dict(short="Thunderstorms", pop=60))
    d = forecaster.Desk(fetch=lambda: ps, notice=lambda t: None, is_night=lambda now: False,
                        state_file=forecaster.Path(path), rain_hours=3)
    d.check_once(NOON)
    assert d.due("sleep", NOON + 5)
    d2 = forecaster.Desk(fetch=lambda: ps, notice=lambda t: None, is_night=lambda now: False,
                         state_file=forecaster.Path(path), rain_hours=3)
    d2.check_once(NOON + 1800)
    assert d2.due("sleep", NOON + 1805) is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
