"""Conversation skills (2027-01-01, Vincent: "help me improve Chatty's conversation skills"):
callbacks ("How did the job interview go?"), no same line twice in a row, her brain named
once per talk, and a "Still thinking" word when the Pi model takes long."""
import os
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import personality  # noqa: E402
import plans  # noqa: E402
import small_talk  # noqa: E402
import turn_taking as tt  # noqa: E402
import words  # noqa: E402

SRC = os.path.join(os.path.dirname(__file__), "..", "src", "chatty_voice_node.py")
FIRST = lambda lines: lines[0]   # noqa: E731
# a Wednesday, 10 AM local time
WED = datetime(2027, 1, 6, 10, 0).timestamp()


def book(now):
    clock = {"t": now}
    path = os.path.join(tempfile.mkdtemp(), "plans.json")
    return plans.Plans(path=path, enabled=True, clock=lambda: clock["t"], pick=FIRST), clock, path


def test_plans_she_notices():
    cases = {
        "I have a job interview tomorrow": "How did the job interview go?",
        "I've got my dentist appointment at 3": "How did your dentist appointment go?",
        "Guess what, I have a big presentation on Monday": "How did the big presentation go?",
        "I'm going to the gym": "How was the gym?",
        "I'm heading to work": "How was work?",
        "I need to go to the bank": "Did everything go okay at the bank?",
        "I have to go to the dentist tomorrow": "How was the trip to the dentist?",
        "I'm going to the store to get milk": "How was the store?",
        "I'm making lasagna for dinner": "How did the lasagna turn out?",
        "I'm baking cookies tonight": "How did the cookies turn out?",
        "We have a potluck this weekend": "How did the potluck go?",
    }
    for said, ask in cases.items():
        plan = plans.parse(said, WED)
        assert plan and plan["ask"] == ask, (said, plan)


def test_not_plans():
    for said in ("I have a cat", "I'm going to bed", "I have a question", "I'm making sure it works",
                 "I have a funeral tomorrow", "I'm going to the hospital, I'm hurt",
                 "do I have a meeting tomorrow?", "I have a call", "what time is it",
                 "I'm making progress", "I have surgery on friday"):
        assert plans.parse(said, WED) is None, said


def test_when_she_asks():
    day = 24 * 3600
    due = lambda s: datetime.fromtimestamp(plans.parse(s, WED)["due"])   # noqa: E731
    assert due("I have a job interview tomorrow") == datetime(2027, 1, 7, 17, 0)
    assert due("I have a test tomorrow morning") == datetime(2027, 1, 7, 12, 0)
    assert due("I have a date tonight") == datetime(2027, 1, 7, 9, 0)      # the next morning
    assert due("I have a game on friday") == datetime(2027, 1, 8, 17, 0)
    assert due("I have a party this weekend") == datetime(2027, 1, 10, 17, 0)   # Sunday
    assert plans.parse("I'm going to the gym", WED)["due"] - WED == 45 * 60
    assert plans.parse("I have a meeting", WED)["due"] - WED < day


def test_good_luck_or_have_fun():
    assert plans.ack(plans.parse("I have a job interview tomorrow", WED), FIRST).startswith("Good luck")
    assert "Have fun" in plans.ack(plans.parse("I'm going to a concert tonight", WED), FIRST)
    assert "smoothly" in plans.ack(plans.parse("I'm going to the doctor", WED), FIRST)
    assert "work" in plans.ack(plans.parse("I'm heading to work", WED), FIRST)
    assert "delicious" in plans.ack(plans.parse("I'm making chili", WED), FIRST)


def test_asked_once_when_due_then_reaction():
    b, clock, path = book(WED)
    assert b.note("I have a job interview tomorrow").startswith("Good luck")
    assert b.due() is None and b.greeting() is None            # not yet
    # a restart keeps it (owner-only file)
    again = plans.Plans(path=path, enabled=True, clock=lambda: clock["t"], pick=FIRST)
    assert len(again.items) == 1
    assert oct(os.stat(path).st_mode & 0o777) == "0o600"
    clock["t"] = datetime(2027, 1, 7, 18, 0).timestamp()
    line = b.greeting()
    assert line == "Hi! Before I forget: how did the job interview go?"
    assert b.greeting() is None                                  # only once
    assert b.answer("It went great, I think I got the job") == plans.GOOD_LINES[0]
    assert b.answer("it went great") is None                     # only right after she asked


def test_reactions():
    r = lambda t: plans.reaction(t, FIRST)   # noqa: E731
    assert r("it went great") == plans.GOOD_LINES[0]
    assert r("not bad at all") == plans.GOOD_LINES[0]
    assert r("it was awful") == plans.BAD_LINES[0]
    assert r("it got cancelled") == plans.MOVED_LINES[0]
    assert r("it was okay I guess") == plans.MIXED_LINES[0]
    assert r("what time is it") is None and r("is it going to rain?") is None


def test_answer_window_runs_out():
    b, clock, _ = book(WED)
    b.note("I'm going to the gym")
    clock["t"] += 3600
    assert b.ask() == "How was the gym?"
    clock["t"] += plans.ANSWER_SECONDS + 1
    assert b.answer("it was great") is None


def test_back_asks_about_the_errand():
    b, clock, _ = book(WED)
    b.note("I'm heading to the store")
    clock["t"] += 10 * 60                      # back sooner than due: ask anyway
    assert small_talk.is_back("I'm back") and not small_talk.is_back("I'm going out")
    assert b.welcome_back() == "How was the store?"
    assert b.welcome_back() is None
    b.note("I have a test tomorrow")           # not an errand: waits for its time
    assert b.welcome_back() is None


def test_old_plans_expire_and_forget():
    b, clock, _ = book(WED)
    b.note("I have a job interview tomorrow")
    clock["t"] += 5 * 24 * 3600
    assert b.due() is None and b.items == []
    b.note("I have a job interview tomorrow")
    b.note("I'm making chili")
    assert "job interview" in b.command("what are my plans") and "chili" in b.command("what are my plans")
    assert b.command("forget my plans").startswith("Okay")
    assert b.items == [] and b.command("what are my plans").startswith("You haven't")


def test_keeps_a_few():
    b, _, _ = book(WED)
    for dish in ("chili", "soup", "bread", "pie", "cake", "stew", "tacos"):
        b.note(f"I'm making {dish}")
    assert len(b.items) == plans.KEEP and b.items[-1]["what"] == "tacos"


def test_off():
    b = plans.Plans(path=os.path.join(tempfile.mkdtemp(), "p.json"), enabled=False)
    assert b.note("I have a job interview tomorrow") is None and b.greeting() is None


def test_pick_avoids_repeats():
    pool = ["a", "b", "c", "d"]
    seen = [words.pick(pool) for _ in range(200)]
    assert all(x != y for x, y in zip(seen, seen[1:]))
    # of 4 lines the last 2 are skipped: never the same within 3 picks
    assert all(len({seen[i], seen[i + 1], seen[i + 2]}) == 3 for i in range(len(seen) - 2))
    two = [words.pick(["x", "y"]) for _ in range(10)]
    assert all(x != y for x, y in zip(two, two[1:]))
    assert words.pick(["only"]) == "only"


def test_brain_named_once_per_talk():
    tw = tt.ThinkingWords()
    assert tw.before("talk1", "local") == "full"
    assert tw.before("talk1", "local") == "short"
    assert tw.before("talk1", "remote") == "full"       # a different brain is named again
    assert tw.before("talk2", "remote") == "full"       # a new conversation starts fresh
    assert personality.SHORT_THINKING_LINES and personality.STILL_THINKING_LINES
    assert not any("brain" in x for x in personality.SHORT_THINKING_LINES)


def test_voice_node_wiring():
    src = open(SRC).read()
    # plans come after small talk, before ELIZA and the models
    i = src.index("reply = plan_book.note(prompt)")
    assert src.index("reply = chit_chat(prompt)") < i < src.index("reply = eliza.about(prompt)")
    # her answer right after the callback, and "forget my plans" before memory's own "forget ..."
    j = src.index("plan_book.command(prompt) or plan_book.answer(prompt)")
    assert j < src.index("mem = memory.handle(prompt, speaker)")
    # the callback greeting: daytime, not from the panel, not when she wakes from rest
    wake = src[src.index("def wake_up("):src.index("def callback_due(")]
    assert wake.index('good_morning()') < wake.index("callback_due(source)")
    assert "not quiet_hours.is_night()" in src[src.index("def callback_due("):]
    # "still thinking" only around the Pi model, once, while it works
    assert "_nudge=nudge" in src and "nudge = (turn_taking.STILL_THINKING_SECONDS, still_thinking)" in src
    assert "welcome_back()" in src[src.index("def chit_chat("):src.index("def still_thinking(")]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
