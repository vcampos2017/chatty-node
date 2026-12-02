"""Her own words on the Number Board, checked before she says them (src/patter.py)."""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import patter  # noqa: E402
import records  # noqa: E402


def _show(ordinary=False):
    slides = [
        records.Slide(kind="warm", label="Greenhouse high", big="78", unit="°F", line="Warmest in 12 days",
                      arrow="up", said="The greenhouse got up to 78 degrees today. That's the warmest in 12 days, "
                                       "since March 5th.", score=12, word="WARM", bottom="the greenhouse is running warm"),
        records.Slide(kind="co2", label="Greenhouse CO2", big="640", unit="ppm", line="+8% vs last week",
                      arrow="up", said="Carbon dioxide in the greenhouse averaged 640 parts per million today, "
                                       "8 percent higher than the week before.", score=1.3, word="", bottom=""),
    ]
    verdict = ("STEADY", "Bottom line: a pretty ordinary day.") if ordinary else \
        ("WARM", "Bottom line: the greenhouse is running warm.")
    return {"intro": "Number time!", "slides": slides, "verdict": verdict, "small_print": "", "empty": ""}


GOOD = """INTRO: Oh, you're going to love this board!
1: Seventy-eight degrees in the greenhouse! Warmest in 12 days, folks, the tomatoes are basking!
2: CO2 at 640, up 8 percent on last week. The plants are breathing deep!
BOTTOM: Warm, cozy, and growing. That's the story of the day!
WORD: Toasty"""


def test_good_draft_kept():
    got = patter.parse(GOOD, _show())
    assert got["intro"].startswith("Oh, you're going")
    assert set(got["lines"]) == {1, 2}
    assert got["bottom"].startswith("Warm, cozy")
    assert got["word"] == "TOASTY"


def test_made_up_number_rejected():
    got = patter.parse("1: 81 degrees, warmest in 30 days!\n2: CO2 at 640, up 8 percent.", _show())
    assert 1 not in got["lines"] and 2 in got["lines"]
    got = patter.parse("1: Seventy-nine degrees, wow!", _show())     # number words are checked too
    assert 1 not in got["lines"]


def test_no_records_where_there_are_none():
    got = patter.parse("2: CO2 at 640, the highest yet!", _show())
    assert 2 not in got["lines"]
    got = patter.parse("1: 78 degrees, the warmest ever!", _show())    # 'ever' never: the book is short
    assert 1 not in got["lines"]
    got = patter.parse("1: 78 degrees, warmest in 12 days!", _show())
    assert 1 in got["lines"]


def test_intro_and_bottom_have_no_stats_or_names():
    got = patter.parse("INTRO: 5 huge numbers tonight!\nBOTTOM: Biggest day in history!", _show())
    assert "intro" not in got and "bottom" not in got
    got = patter.parse("INTRO: Live from the CNN data wall!", _show())
    assert "intro" not in got
    got = patter.parse("INTRO: Two numbers, and this one's a doozy!", _show())
    assert "intro" in got


def test_long_or_markdown_lines_rejected():
    long = "1: " + " ".join(["wow"] * 40) + " 78"
    assert 1 not in patter.parse(long, _show())["lines"]
    assert 1 not in patter.parse("1: **78** degrees!", _show())["lines"]


def test_apply_mixes_her_words_and_templates():
    show = _show()
    words = patter.parse("INTRO: Board time!\n1: 81 degrees!\n2: CO2 640, up 8 percent!\n"
                         "BOTTOM: Toasty and thriving.\nWORD: toasty", show)
    out = patter.apply(show, words, spell_chance=0.0, rng=random.Random(1))
    assert out["intro"] == "Board time!"
    assert out["slides"][0]["said"].startswith("The greenhouse got up to 78")   # template kept
    assert out["slides"][1]["said"] == "CO2 640, up 8 percent!"
    assert out["verdict"] == ("TOASTY", "Toasty and thriving.")
    assert show["intro"] == "Number time!"                                      # original untouched
    spelled = patter.apply(show, words, spell_chance=1.0, rng=random.Random(1))
    assert spelled["verdict"] == ("T-O-A-S-T-Y", "The bottom line? T. O. A. S. T. Y. Toasty and thriving.")


def test_ordinary_day_stays_ordinary():
    show = _show(ordinary=True)
    assert "Don't hype it" in patter.build_prompt(show)
    words = patter.parse("BOTTOM: Calm and steady, just how I like it.\nWORD: WOW", show)
    out = patter.apply(show, words, spell_chance=1.0)
    assert out["verdict"] == ("STEADY", "Calm and steady, just how I like it.")


def test_prompt_lists_facts_and_format():
    p = patter.build_prompt(_show())
    assert "1. Greenhouse high: The greenhouse got up to 78" in p
    assert "INTRO:" in p and "2:" in p and "WORD:" in p


class _Book:
    def __init__(self, show):
        self.show = show

    def presentation(self, now=None):
        return self.show


def test_writer_caches_and_background():
    show = _show()
    calls = []

    def write(prompt, system, max_tokens, timeout, remote_only):
        calls.append(remote_only)
        assert "never imitate or name any real person" in system
        return GOOD, "remote:test"

    now = [1000.0]
    w = patter.Writer(_Book(show), write=write, idle=lambda: True, clock=lambda: now[0])
    w.check()                                      # background writes it
    assert len(calls) == 1
    assert w.words_for(show, wait=0)["word"] == "TOASTY"
    w.check()                                      # same numbers: nothing new to write
    assert len(calls) == 1
    other = _show()
    other["slides"][0] = dict(other["slides"][0], big="80")
    assert w.words_for(other, wait=0) is None      # stale: template words, no waiting
    assert w.words_for(other, wait=5) is not None  # asked: the bigger brain gets a moment
    assert calls[-1] is True


def test_writer_waits_for_quiet_and_survives_failures():
    def broken(*a):
        raise RuntimeError("down")
    w = patter.Writer(_Book(_show()), write=broken, idle=lambda: False)
    w.check()
    assert w.cache is None and w.tried_at < 0       # not quiet: didn't even try
    w.idle = lambda: True
    w.check()
    assert w.cache is None
    assert w.words_for(_show(), wait=1) is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
