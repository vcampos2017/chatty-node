"""Turn-taking (2026-12-30, Vincent: "she says what's up, waits for me, nothing, goes dark";
talks felt choppy with awkward pauses): she keeps listening after asking you something, a
short quiet follow-up window after answers (TV guards), one "didn't catch that" retry, and
long replies start playing after the first sentence is ready."""
import os
import sys
import threading
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import personality  # noqa: E402
import tts_piper  # noqa: E402
import turn_taking as tt  # noqa: E402

SRC = os.path.join(os.path.dirname(__file__), "..", "src", "chatty_voice_node.py")


def test_her_question_gets_the_longer_window():
    assert tt.asks_back("I'm doing great. How about you?")
    assert tt.asks_back('Want me to say it again?" ')
    assert not tt.asks_back("It's 72 degrees.")
    assert not tt.asks_back("")
    assert tt.window("How about you?", followup_seconds=5, asked_seconds=8) == (8, True)
    assert tt.window("It's sunny.", followup_seconds=5, asked_seconds=8) == (5, False)


def test_no_window_after_goodbyes_panel_or_silence():
    assert tt.window("Okay, I'll be right here.", ends_talk=True, followup_seconds=5) == (0, False)
    assert tt.window("How about you?", panel=True, followup_seconds=5, asked_seconds=8) == (0, False)
    assert tt.window("", followup_seconds=5) == (0, False)
    # follow-ups off: only her own questions keep her listening
    assert tt.window("It's sunny.", followup_seconds=0, asked_seconds=8) == (0, False)
    assert tt.window("How about you?", followup_seconds=0, asked_seconds=8) == (8, True)


def test_goodbye_lines_are_recognized_after_cleaning():
    lines = personality.GOODBYES + personality.THANKS_REPLIES
    for g in lines:
        assert tt.is_goodbye(g, lines)
        assert tt.is_goodbye(g.upper() + " ", lines)
    assert not tt.is_goodbye("It's 72 degrees.", lines)


def test_followup_tv_guards():
    assert tt.followup_fits("what about tomorrow", max_words=12)
    assert tt.followup_fits("im good", max_words=12)
    assert not tt.followup_fits("uh", max_words=12)
    assert not tt.followup_fits("", max_words=12)
    assert not tt.followup_fits("and in other news tonight the city council voted to approve "
                                "the new budget for next year", max_words=12)
    assert not tt.followup_fits("what about tomorrow", ran_long=True, max_words=12)


def test_retry_only_once_and_only_when_something_was_heard():
    assert tt.should_retry(True, retried=False, followup=False) == tt.RETRY_LISTEN
    assert not tt.should_retry(False, retried=False, followup=False)    # silence: quiet as before
    assert not tt.should_retry(True, retried=True, followup=False)      # once per wake
    assert not tt.should_retry(True, retried=False, followup=True)      # never after an answer
    assert tt.heard_sound(1500, 100, loud_min=400)
    assert not tt.heard_sound(300, 50, loud_min=400)       # too quiet
    assert not tt.heard_sound(900, 400, loud_min=400)      # a noisy room, nothing above it
    assert all(line.endswith("?") for line in tt.RETRY_LINES)


def test_chunks_keep_short_bits_together():
    assert tts_piper.chunks("Hi! What's up?", 20) == ["Hi! What's up?"]
    parts = tts_piper.chunks("The moon is about 239,000 miles away. That is about 30 Earths "
                             "lined up. Neat, huh?", 20)
    assert parts == ["The moon is about 239,000 miles away.",
                     "That is about 30 Earths lined up. Neat, huh?"]
    assert tts_piper.chunks("It's 3.5 feet tall.", 20) == ["It's 3.5 feet tall."]
    assert tts_piper.chunks("", 20) == []


def test_next_part_is_made_while_the_first_plays():
    events, lock = [], threading.Lock()
    here = Path(__file__)
    tts_piper.PIPER_BIN = tts_piper.PIPER_MODEL = tts_piper.PIPER_CONFIG = here
    made_second = threading.Event()

    def synth(text):
        with lock:
            events.append(("make", text[:9]))
        if text.startswith("That"):
            made_second.set()
        return "/nonexistent/" + text[:4]

    def play(wav, envelope, on_level):
        with lock:
            events.append(("play", wav))
        if wav.endswith("The "):
            assert made_second.wait(2), "the second part wasn't being made during the first"

    tts_piper.synthesize, tts_piper.play = synth, play
    tts_piper.speak("The moon is about 239,000 miles away. That is about 30 Earths lined up.")
    assert events[0] == ("make", "The moon ")
    assert [e for e in events if e[0] == "play"] == [("play", "/nonexistent/The "),
                                                     ("play", "/nonexistent/That")]


def test_a_failed_part_still_raises():
    tts_piper.synthesize = lambda text: (_ for _ in ()).throw(RuntimeError("Piper failed: x"))
    tts_piper.play = lambda *a: None
    try:
        tts_piper.speak("Hello there, this is long enough.")
    except RuntimeError as e:
        assert "Piper failed" in str(e)
    else:
        raise AssertionError("expected the Piper error")


def test_voice_node_wiring():
    src = open(SRC).read()
    assert "import turn_taking" in src
    assert "CHATTY_FOLLOWUP_SECONDS\", \"0\"" not in src          # the old always-off window
    # every handled utterance ends with after_turn(), and a confirmed yes too
    i = src.index("def handle_command(")
    body = src[i:src.index("def _handle_command(")]
    assert "turn_taking.followup_fits" in body and "after_turn()" in body
    j = src.index("def confirmed():")
    assert "after_turn()" in src[j:src.index("def declined():")]
    # after_turn leaves yes/no questions, resting and Red Alert alone, and skips the panel
    k = src.index("def after_turn():")
    after = src[k:src.index("def ", k + 10)]
    assert 'mode != "sleep" or red.on' in after and 'wake_source == "panel"' in after
    # the timeout: quiet end of a follow-up, one retry, then the old quiet sleep
    assert "turn_taking.should_retry(heard, retried, in_followup)" in src
    assert "say(pick(turn_taking.RETRY_LINES))" in src
    assert "retried = False" in src[src.index("def _woke("):src.index("def wake_and_answer(")]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
