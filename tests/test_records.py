"""Her record book and the Number Board: 'run the numbers' (src/records.py, src/number_board.py)."""
import os
import random
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ["CHATTY_RECORDS_SPELL"] = "0"
os.environ["CHATTY_NIGHT_MODE"] = "0"
import records  # noqa: E402
import number_board  # noqa: E402

DAY = 86400


def noon(day):
    """Noon on 2026-03-<day> (local time)."""
    return time.mktime((2026, 3, day, 12, 0, 0, 0, 0, -1))


def _book(path=None, seed=1):
    return records.RecordBook(clock=lambda: noon(20), rng=random.Random(seed),
                              state_file=path or Path(tempfile.mkdtemp()) / "r.json")


def _day(book, day, temp=None, rain_total=None, pressure=None, co2=None, nodes=("greenhouse",)):
    t = noon(day)
    for name in nodes:
        body = {}
        if name == "greenhouse":
            for v in ([temp] if temp is None or not isinstance(temp, tuple) else list(temp)):
                b = {"metrics": {"air_temperature_f": v, "air_pressure_hpa": pressure, "co2_ppm": co2}}
                book.on_data("greenhouse", b, t)
            continue
        if name == "rain":
            body = {"rain_mm": rain_total}
        book.on_data(name, body, t)


def test_highs_and_lows_per_day():
    b = _book()
    _day(b, 1, temp=(50, 71.5, 44))
    d = b.days[records.day_key(noon(1))]
    assert d["t_hi"] == 71.5 and d["t_lo"] == 44
    b.on_data("greenhouse", {"air_temperature_f": 500}, noon(1))     # a glitch is no record
    assert b.days[records.day_key(noon(1))]["t_hi"] == 71.5


def test_warmest_in_n_days():
    b = _book()
    _day(b, 5, temp=(80,))
    for d in range(6, 20):
        _day(b, d, temp=(70,))
    _day(b, 20, temp=(78,))
    s = [x for x in b.slides(noon(20), count=9) if x["kind"] == "warm"][0]
    assert s["line"] == "Warmest in 15 days", s
    assert "since March 5th" in s["said"]
    assert s["big"] == "78" and s["arrow"] == "up"


def test_whole_book_record_needs_history():
    b = _book()
    for d in range(16, 20):
        _day(b, d, temp=(70,))
    _day(b, 20, temp=(90,))
    s = [x for x in b.slides(noon(20), count=9) if x["kind"] == "warm"][0]
    assert s["line"] == "Warmest in my book"
    # only one day before: no record claimed, just yesterday
    b2 = _book()
    _day(b2, 19, temp=(70,))
    _day(b2, 20, temp=(90,))
    s2 = [x for x in b2.slides(noon(20), count=9) if x["kind"] == "warm"][0]
    assert s2["line"] == "Up 20° from yesterday", s2


def test_rain_counts_rises_and_dry_streak():
    b = _book()
    b.on_data("rain", {"rain_mm": 10}, noon(10))     # first reading: a starting point only
    b.on_data("rain", {"rain_mm": 13}, noon(10) + 60)
    assert b.days[records.day_key(noon(10))]["rain_mm"] == 3
    b.on_data("rain", {"rain_mm": 0}, noon(10) + 120)  # gauge reset: no rain, a new start
    assert b.days[records.day_key(noon(10))]["rain_mm"] == 3
    for d in range(11, 21):
        b.on_data("rain", {"rain_mm": 0}, noon(d))
    s = [x for x in b.slides(noon(20), count=9) if x["kind"] == "dry"][0]
    assert s["big"] == "10" and "10 dry days in a row" in s["said"]


def test_missing_rain_day_ends_streak():
    b = _book()
    for d in (15, 16, 18, 19, 20):     # nothing from the gauge on the 17th
        b.on_data("rain", {"rain_mm": 0}, noon(d))
    s = [x for x in b.slides(noon(20), count=9) if x["kind"] == "dry"][0]
    assert s["big"] == "3"


def test_wet_day():
    b = _book()
    b.on_data("rain", {"rain_in": 1.0}, noon(20) - 3600)
    b.on_data("rain", {"rain_in": 1.5}, noon(20))
    s = [x for x in b.slides(noon(20), count=9) if x["kind"] == "wet"][0]
    assert s["big"] == "0.50" and "0.5 inches" in s["said"]


def test_lightning_strikes_counted_once():
    b = _book()
    t = noon(20)
    b.on_data("lightning", {"last_strike": {"ts": t - 9000}}, t)     # old one seen at start
    b.on_data("lightning", {"last_strike": {"ts": t - 10}}, t)
    b.on_data("lightning", {"last_strike": {"ts": t - 10}}, t + 5)   # same strike again
    b.on_data("lightning", {"last_strike": {"ts": t}}, t + 6)
    assert b.days[records.day_key(t)]["strikes"] == 2


def test_presentation_honest_and_ordinary():
    b = _book()
    _day(b, 19, temp=(70,))
    _day(b, 20, temp=(70.4,))
    p = b.presentation(noon(20))
    assert p["slides"] and p["verdict"][0] == "STEADY"
    assert "ordinary" in p["verdict"][1]
    assert p["small_print"].startswith("Small print: my record book only goes back 2 days, to March 19th")
    text = b.answer(noon(20))
    assert "70 degrees" in text


def test_empty_board():
    b = _book()
    p = b.presentation(noon(20))
    assert p["slides"] == [] and "empty" in p["empty"]


def test_spelled_verdict():
    old = records.SPELL
    records.SPELL = 1.0
    try:
        b = _book()
        _day(b, 5, temp=(80,))
        for d in range(6, 20):
            _day(b, d, temp=(70,))
        _day(b, 20, temp=(78,))
        p = b.presentation(noon(20))
        assert p["verdict"][0] == "W-A-R-M"
        assert p["verdict"][1].startswith("The bottom line? W. A. R. M. The greenhouse")
    finally:
        records.SPELL = old


def test_saved_and_loaded():
    path = Path(tempfile.mkdtemp()) / "r.json"
    b = _book(path)
    _day(b, 19, temp=(60, 70))
    b.on_data("rain", {"rain_mm": 4}, noon(19))
    b.save(noon(19))
    b2 = _book(path)
    assert b2.days[records.day_key(noon(19))]["t_hi"] == 70
    assert b2.rain_total == 4
    assert oct(path.stat().st_mode & 0o777) == "0o600"


def test_face_message_round_trip():
    s = records.Slide(kind="warm", label="Greenhouse high", big="78", unit="°F",
                      line="Warmest in 12 days | oops", arrow="up")
    msg = records.face_message(s, 1, 3)
    key, _, value = msg.partition(":")
    assert key == "numbers"
    got = number_board.parse(value, now=100)
    assert got["big"] == "78" and got["unit"] == "°F" and got["arrow"] == "up"
    assert got["i"] == 1 and got["n"] == 3 and got["line"].startswith("Warmest in 12 days")
    v = number_board.parse(records.face_message(verdict=("D-R-Y", "x")).partition(":")[2], now=100)
    assert v["kind"] == "verdict" and v["big"] == "D-R-Y"
    assert number_board.parse("off") == {}
    assert number_board.parse("slide|x") is None
    assert len(msg.encode()) < 1024


def test_face_shows_and_hides_board():
    import face_model
    face = face_model.FaceModel(800, 480, rng=random.Random(1))
    T = 1_000_000.0
    face.set_numbers("slide|1|3|up|78|°F|Greenhouse high|Warmest in 12 days", now=T)
    assert face.numbers_on(T + 1)
    face.set_numbers("off", now=T + 2)
    assert face.numbers_on(T + 3)                       # sliding away
    assert not face.numbers_on(T + 2 + number_board.OFF_GRACE + 0.1)
    face.set_numbers("verdict|DRY", now=T + 10)
    assert not face.numbers_on(T + 10 + number_board.SHOW_SECONDS + 1)   # never sticks


def test_asked():
    for q in ("run the numbers", "crunch the numbers", "show me the numbers", "any records today",
              "did we break any records", "what's in your record book", "today's numbers",
              "show me your number board"):
        assert records.asked(q), q
    for q in ("what's the weather", "what is seven times eight", "how many nodes are online",
              "bedtime numbers please"):
        assert not records.asked(q), q


def test_board_cards_fit_the_matrix_panel():
    S = records.Slide
    cases = [
        (S(kind="warm", big="78", line="Warmest in 12 days", arrow="up"), ["HIGH", "78F", "12DAY"], False),
        (S(kind="cold", big="31", line="Coldest in my book", arrow="down"), ["LOW", "31F", "REC!"], True),
        (S(kind="warm", big="70", line="Up 4° from yesterday", arrow="up"), ["HIGH", "70F", "UP 4"], False),
        (S(kind="wet", big='0.42"', line="A rainy day", arrow="up"), ["RAIN", "0.42", "RAINY"], False),
        (S(kind="dry", big="6", line="6 days, no rain", arrow=""), ["DRY", "6", "DAYS"], False),
        (S(kind="pressure", big="1004", line="Lowest in 9 days", arrow="down"), ["MB", "1004", "9DAYS"], False),
        (S(kind="co2", big="640", line="+12% vs last week", arrow="up"), ["CO2", "640", "+12%"], False),
        (S(kind="nodes", big="4/5", line="Missing: rain", arrow=""), ["NODES", "4/5", "MISS"], False),
        (S(kind="nodes", big="5/5", line="Perfect attendance, 14 days"), ["NODES", "5/5", "14DAY"], False),
        (S(kind="weeks", big="+3°", line="74° now, 71° then", arrow="up"), ["WEEK", "+3F", "VS WK"], False),
        (S(kind="warm", big="70", line="Day one in my book"), ["HIGH", "70F", "DAY 1"], False),
    ]
    for slide, lines, rec in cases:
        card = records.board_card(slide)
        assert card["lines"] == lines, (slide, card)
        assert card["rec"] is rec and all(len(x) <= 5 for x in card["lines"])


def test_board_is_shared_now_and_then():
    book = _book()
    for d in range(1, 20):
        _day(book, d, temp=60 + d % 3)
    _day(book, 20, temp=90)
    sent = []
    sharer = records.Sharer(book, lambda topic, body: sent.append((topic, body)), every=600)
    t = noon(20)
    assert sharer.tick(t) and sent[0][0] == "chatty/numbers"
    body = sent[0][1]
    assert body["cards"][0]["lines"][:2] == ["HIGH", "90F"] and body["word"] == "WARM"
    assert not sharer.tick(t + 60)                    # too soon
    assert not sharer.tick(t + 700)                   # nothing changed
    assert sharer.tick(t + records.SHARE_REFRESH + 1)  # refreshed after half an hour
    down = records.Sharer(book, lambda topic, body: False, every=600)
    assert not down.tick(t) and down.sent_at < 0      # broker away: tries again next time
    off = records.Sharer(book, lambda topic, body: 1 / 0, every=600)
    assert not off.tick(t)                            # never raises


def test_headline_for_briefing_and_bedtime():
    book = _book()
    for d in range(1, 20):
        _day(book, d, temp=60 + d % 3)
    _day(book, 20, temp=90)
    said, short = book.headline(noon(20))
    assert said.startswith("From my record book: The greenhouse got up to 90 degrees today."), said
    assert short.startswith("Greenhouse high: 90°F (")
    y, _ = book.headline(noon(21), yesterday=True)          # the next morning
    assert "90 degrees yesterday" in y and " today" not in y, y
    assert book.headline(noon(19)) == ("", "")                # an ordinary day: nothing
    assert book.bedtime_line() == said or book.bedtime_line() == ""   # clock is noon(20) in _book


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
