"""The USB speakerphone can vanish for a moment (2026-11-30: "Cannot get card index for
PowerConf ... No such device" right after the cloud offer, then "Oops, something hiccuped").
Playback waits a few seconds for it; if it stays gone the words still go to the panel/log and
the turn goes on instead of turning into an error."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tts_piper  # noqa: E402

GONE = ("ALSA lib confmisc.c:165:(snd_config_get_card) Cannot get card index for PowerConf\n"
        "aplay: main:850: audio open error: No such device\n")
SRC = os.path.join(os.path.dirname(__file__), "..", "src", "chatty_voice_node.py")


def _fake(results):
    calls = []

    def once(path, envelope, on_level):
        calls.append(path)
        return results.pop(0) if results else None
    return once, calls


def _patch(results, wait=4.0):
    once, calls = _fake(results)
    tts_piper._play_once = once
    tts_piper.SPEAKER_WAIT = wait
    tts_piper.time.sleep = lambda s: None
    return calls


def test_blip_then_back_plays():
    calls = _patch([GONE, GONE, None])
    tts_piper.play("x.wav", [], None)
    assert len(calls) == 3


def test_stays_gone_is_speaker_missing():
    calls = _patch([GONE] * 100, wait=0.0)
    try:
        tts_piper.play("x.wav", [], None)
    except tts_piper.SpeakerMissing as e:
        assert "No such device" in str(e)
    else:
        raise AssertionError("expected SpeakerMissing")
    assert len(calls) == 1
    assert issubclass(tts_piper.SpeakerMissing, RuntimeError)


def test_other_aplay_errors_still_raise_at_once():
    calls = _patch(["aplay: unsupported format"])
    try:
        tts_piper.play("x.wav", [], None)
    except tts_piper.SpeakerMissing:
        raise AssertionError("not a missing speaker")
    except RuntimeError as e:
        assert "unsupported format" in str(e)
    assert len(calls) == 1


def test_say_keeps_going_without_the_speaker():
    src = open(SRC).read()
    i = src.index("def say(text: str")
    body = src[i:src.index("\ndef ", i + 10)]
    assert "except SpeakerMissing" in body and "speak(text)" in body
    assert "SpeakerMissing" in src[:src.index("def speak(")]   # imported from tts_piper


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
