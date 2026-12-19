"""Her honesty score: a point for "I don't know", two for a checked answer, minus two for
a guess the cloud catches (src/honesty.py)."""
import os
import sys
import tempfile
import time
import types
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
_tmp = Path(tempfile.mkdtemp())
os.environ["CHATTY_HONESTY_STATE"] = str(_tmp / "honesty.json")
sys.modules.setdefault("requests", types.SimpleNamespace(post=None, get=None))
import honesty  # noqa: E402
import local_llm  # noqa: E402

NOON = time.mktime((2026, 12, 19, 12, 0, 0, 0, 0, -1))
DAY = 86400
SRC = os.path.join(os.path.dirname(__file__), "..", "src", "chatty_voice_node.py")


def _score(now=NOON, path=None):
    clock = {"t": now}
    s = honesty.Score(state_file=path or Path(tempfile.mkdtemp()) / "h.json", clock=lambda: clock["t"])
    return s, clock


def test_points_follow_the_75_percent_rule():
    p = honesty.POINTS
    assert p["pass"] == 1 and p["right"] == 2 and p["caught"] == -2 and p["unsure"] == 0
    # a guess pays off only above 75% sure: 2p - 2(1-p) > 1  <=>  p > 0.75
    for sure, worth in ((0.7, False), (0.8, True)):
        guess = sure * p["right"] + (1 - sure) * p["caught"]
        assert (guess > p["pass"]) is worth
    assert "75%" in honesty.PROMPT_LINE and "ESCALATE" in honesty.PROMPT_LINE


def test_record_counts_and_saves():
    path = Path(tempfile.mkdtemp()) / "h.json"
    s, _ = _score(path=path)
    assert s.record("pass", "qwen2.5:1.5b") == 1
    assert s.record("right", "remote:qwen2.5:3b") == 2
    assert s.record("caught") == -2
    assert s.record("nonsense") == 0
    assert s.points() == 1
    again, _ = _score(path=path)
    assert again.totals() == {"pass": 1, "lookup": 0, "right": 1, "caught": 1, "unsure": 0}
    day = again.days[honesty.day_key(NOON)]
    assert day["pass:pi"] == 1 and day["right:bigger"] == 1
    assert oct(os.stat(path).st_mode & 0o777) == "0o600"


def test_week_window_and_old_days_dropped():
    s, clock = _score()
    s.record("pass")
    clock["t"] = NOON + 8 * DAY
    s.record("right")
    assert s.totals() == {"pass": 0, "lookup": 0, "right": 1, "caught": 0, "unsure": 0}
    clock["t"] = NOON + 100 * DAY
    s.record("pass")
    assert honesty.day_key(NOON) not in s.days     # kept 90 days only


def test_summary_words():
    s, _ = _score()
    assert s.summary().startswith("No honesty points yet this week.")
    for kind in ("pass", "pass", "pass", "right", "caught"):
        s.record(kind)
    text = s.summary()
    assert text.startswith("My honesty score this week is 3. I said I don't know 3 times"), text
    assert "the cloud agreed with me once, 2 points" in text
    assert "caught one guess of mine, minus 2" in text and text.endswith(".")


def test_point_said_once_a_day():
    s, clock = _score()
    assert s.say_point_now() and not s.say_point_now()
    clock["t"] = NOON + DAY
    assert s.say_point_now()


def test_too_shaky():
    assert honesty.too_shaky(0.2)
    assert not honesty.too_shaky(0.55)          # "I'm not sure, but I think..." as before
    assert not honesty.too_shaky(None)          # older Ollama: no logprobs, no drop


def test_questions_answered_locally():
    assert honesty.handle("What's your honesty score?").startswith(("My honesty score", "No honesty"))
    assert honesty.handle("how many honesty points do you have")
    assert honesty.handle("how does your honesty score work?") == honesty.HOW_IT_WORKS
    assert honesty.handle("are you honest") is None       # the constitution answers that one
    assert honesty.handle("what time is it") is None
    import local_skills
    assert local_skills.handle("how does your honesty score work") == honesty.HOW_IT_WORKS


def test_prompts_carry_the_scoring_line():
    assert honesty.PROMPT_LINE in local_llm.SYSTEM
    assert honesty.PROMPT_LINE in local_llm.REMOTE_SYSTEM


def test_model_saying_i_dont_know_earns_a_point():
    honesty._score, _ = _score()
    local_llm.last_passed = False
    assert local_llm._finish("who won the 1937 county fair?", "s", [], "ESCALATE",
                             "qwen2.5:1.5b", time.time()) is None
    assert local_llm.last_passed and honesty._score.totals()["pass"] == 1
    # chit-chat the model passes on is not an "I don't know"
    local_llm.last_passed = False
    local_llm._finish("I painted the fence today", "s", [], "ESCALATE", "qwen2.5:1.5b", time.time())
    assert not local_llm.last_passed and honesty._score.totals()["pass"] == 1
    # a real answer earns nothing until something checks it
    assert local_llm._finish("what color is the sky?", "s", [], "Blue.", "qwen2.5:1.5b", time.time())
    assert honesty._score.points() == 1


def test_voice_node_hooks():
    src = open(SRC, encoding="utf-8").read()
    assert "honesty.too_shaky(local_llm.last_confidence)" in src
    assert "honesty.record(HONESTY_VERDICTS[verdict], brain)" in src
    assert "honesty.say_point_now()" in src
    assert "double_check(q, a, b)" in src


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
