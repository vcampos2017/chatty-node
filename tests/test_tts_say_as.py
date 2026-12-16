"""Piper respellings: "Mm-hmm" is said the way it sounds, not spelled out as "M H M"."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tts_piper  # noqa: E402


def test_mm_hmm_spellings_are_respelled():
    for raw in ["Mm-hmm!", "mm hmm", "Mmhmm.", "Mhm", "MM-HMM, I'm listening."]:
        out = tts_piper.for_speech(raw)
        assert tts_piper.MM_HMM in out, (raw, out)


def test_her_lines_with_mm_hmm():
    assert tts_piper.for_speech("Mm-hmm. Please go on.") == f"{tts_piper.MM_HMM}. Please go on."
    assert tts_piper.for_speech("Mm-hmm, I'm listening.") == f"{tts_piper.MM_HMM}, I'm listening."


def test_ordinary_words_left_alone():
    for raw in ["Hmm, let me think.", "Hmm...", "I'm home", "mmm, pie", "hum a tune", "him"]:
        assert tts_piper.for_speech(raw) == raw, raw


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
