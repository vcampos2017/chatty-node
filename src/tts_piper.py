import array
import os
import re
import sys
import subprocess
import tempfile
import threading
import time
import wave
from pathlib import Path
from typing import Callable, List, Optional

import speaker  # one speaker, taken in turns (the fireside sounds let go first)
import heteronyms  # read / read, close / close... (CHATTY_HETERONYMS)

PIPER_BIN = Path(os.getenv("CHATTY_PIPER_BIN", "/home/pi/chatty/voices/piper/piper"))
PIPER_MODEL = Path(
    os.getenv("CHATTY_PIPER_MODEL", "/home/pi/chatty/voices/piper/voice.onnx")
)
PIPER_CONFIG = Path(
    os.getenv("CHATTY_PIPER_CONFIG", "/home/pi/chatty/voices/piper/voice.onnx.json")
)
ALSA_DEVICE = os.getenv("CHATTY_ALSA_OUT", "plughw:CARD=PowerConf,DEV=0")
# The USB speakerphone can drop off the bus for a moment (seen 2026-11-30: "Cannot get card
# index for PowerConf ... No such device"). Wait this long for it to come back before giving up.
SPEAKER_WAIT = float(os.getenv("CHATTY_SPEAKER_WAIT", "4"))
_GONE = ("No such device", "Cannot get card index")


# Words Piper says wrong as written. Piper's phonemizer spells out a word with no vowels, so
# "Mm-hmm" came out as letters, "M H M" (Vincent, 2026-12-02). Only the spoken text changes;
# the screen, panel and logs still show "Mm-hmm". CHATTY_SAY_MM_HMM sets the spoken spelling
# (try some with: python3 src/tts_piper.py "Um-hum" "Mmm hmm").
MM_HMM = os.getenv("CHATTY_SAY_MM_HMM", "Um-hum")
SAY_AS = [
    (re.compile(r"\b(?:m+[- ]?h+m+|mh+m+)\b", re.I), MM_HMM),   # mm-hmm, mmhmm, mm hmm, mhm
]


def for_speech(text: str) -> str:
    """The text as Piper should get it: words it mispronounces respelled the way they sound,
    and heteronyms ("close the door" / "the storm is close") respelled for this sentence."""
    for pattern, spoken in SAY_AS:
        text = pattern.sub(spoken, text)
    return heteronyms.fix(text)


class SpeakerMissing(RuntimeError):
    """The speaker wasn't there, even after waiting a few seconds. Not a bug in her answer."""


# Long replies are spoken a sentence or two at a time: while she says the first part, Piper
# is already making the next, so she starts talking sooner (2026-12-30, Vincent: "awkward
# pauses"). Parts are at least CHUNK_MIN_CHARS long so short sentences don't sound choppy.
CHUNKS = os.getenv("CHATTY_TTS_CHUNKS", "1") != "0"
CHUNK_MIN_CHARS = int(os.getenv("CHATTY_TTS_CHUNK_MIN", "20"))
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")


def chunks(text: str, min_chars: Optional[int] = None) -> List[str]:
    """Split text at sentence ends into parts of at least min_chars (the last may be shorter)."""
    least = CHUNK_MIN_CHARS if min_chars is None else min_chars
    text = (text or "").strip()
    if not text:
        return []
    if not CHUNKS:
        return [text]
    parts, current = [], ""
    for sentence in _SENTENCE_END.split(text):
        current = f"{current} {sentence}".strip()
        if len(current) >= least:
            parts.append(current)
            current = ""
    if current:
        if parts and len(current) < least:
            parts[-1] = f"{parts[-1]} {current}"      # a short tail rides with the part before
        else:
            parts.append(current)
    return parts


def speak(text: str, on_level: Optional[Callable[[float], None]] = None) -> None:
    """Speak text with Piper. on_level, if given, gets mouth levels (0..1) during playback."""
    text = for_speech((text or "").strip())
    if not text:
        return

    if not PIPER_BIN.exists():
        raise FileNotFoundError(f"Piper binary not found: {PIPER_BIN}")
    if not PIPER_MODEL.exists():
        raise FileNotFoundError(f"Piper model not found: {PIPER_MODEL}")
    if not PIPER_CONFIG.exists():
        raise FileNotFoundError(f"Piper config not found: {PIPER_CONFIG}")

    parts = chunks(text)
    made = {}            # part number -> wav path, or the exception Piper raised

    def make(i: int) -> None:
        try:
            made[i] = synthesize(parts[i])
        except Exception as e:          # handed to the speaking side below
            made[i] = e

    make(0)
    try:
        for i in range(len(parts)):
            worker = None
            if i + 1 < len(parts):      # make the next part while this one plays
                worker = threading.Thread(target=make, args=(i + 1,), daemon=True)
                worker.start()
            wav = made[i]
            try:
                if isinstance(wav, Exception):
                    raise wav
                envelope = loudness_envelope(wav) if on_level else []
                play(wav, envelope, on_level)
            finally:
                if worker:
                    worker.join()
    finally:
        for wav in made.values():
            if isinstance(wav, str):
                try:
                    os.remove(wav)
                except OSError:
                    pass


def synthesize(text: str) -> str:
    """Piper turns text into a temporary wav; returns its path (the caller removes it)."""
    with tempfile.NamedTemporaryFile(prefix="chatty_", suffix=".wav", delete=False) as f:
        wav_path = f.name
    p1 = subprocess.run(
        [str(PIPER_BIN), "--model", str(PIPER_MODEL), "--config", str(PIPER_CONFIG),
         "--output_file", wav_path],
        input=(text + "\n").encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if p1.returncode != 0:
        try:
            os.remove(wav_path)
        except OSError:
            pass
        raise RuntimeError(
            "Piper failed: "
            + (p1.stderr.decode("utf-8", errors="ignore")[:500] or "(no stderr)")
        )
    return wav_path


FRAME_SECONDS = 0.04  # mouth updates 25 times a second


def loudness_envelope(wav_path: str) -> List[float]:
    """Loudness (0..1) of each 40 ms slice of a 16-bit wav, for lip sync."""
    try:
        with wave.open(wav_path, "rb") as wf:
            if wf.getsampwidth() != 2:
                return []
            rate, channels = wf.getframerate(), wf.getnchannels()
            samples = array.array("h", wf.readframes(wf.getnframes()))
    except (wave.Error, OSError):
        return []
    step = max(1, int(rate * FRAME_SECONDS)) * channels
    levels = []
    for i in range(0, len(samples), step):
        chunk = samples[i:i + step]
        if chunk:
            levels.append((sum(x * x for x in chunk[::4]) / len(chunk[::4])) ** 0.5)
    if not levels:
        return []
    peak = sorted(levels)[int(len(levels) * 0.95) - 1 if len(levels) > 1 else 0] or 1.0
    return [min(1.0, v / peak) for v in levels]


def play(wav_path: str, envelope: List[float], on_level: Optional[Callable[[float], None]]) -> None:
    """Play the wav. If the speaker is momentarily gone (USB blip), try again for up to
    SPEAKER_WAIT seconds; then SpeakerMissing. Any other aplay error is a RuntimeError."""
    deadline = time.time() + SPEAKER_WAIT
    while True:
        err = _play_once(wav_path, envelope, on_level)
        if err is None:
            return
        if not any(g in err for g in _GONE):
            raise RuntimeError("aplay failed: " + (err or "(no stderr)"))
        if time.time() >= deadline:
            raise SpeakerMissing("speaker missing: " + err)
        print("(speaker missing; trying again in a moment)", flush=True)
        time.sleep(1.0)


def _play_once(wav_path: str, envelope: List[float],
               on_level: Optional[Callable[[float], None]]) -> Optional[str]:
    """One aplay run: None when it played, else aplay's error text."""
    speaker.before_play()
    p = subprocess.Popen(["aplay", "-q", "-D", ALSA_DEVICE, wav_path],
                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if on_level and envelope:
        start = time.time()
        while p.poll() is None:
            idx = int((time.time() - start) / FRAME_SECONDS)
            on_level(envelope[idx] if idx < len(envelope) else 0.0)
            time.sleep(FRAME_SECONDS)
        on_level(0.0)
    _, err = p.communicate()
    if p.returncode != 0:
        return (err or b"").decode("utf-8", errors="ignore")[:500]
    return None


if __name__ == "__main__":
    # Hear how Piper says each one, as written (no respelling): python3 src/tts_piper.py "Mm-hmm" "Um-hum"
    for words in sys.argv[1:] or ["Mm-hmm", "Um-hum", "Mmm hmm", "Uh-huh"]:
        print(words, flush=True)
        SAY_AS_SAVED, SAY_AS[:] = SAY_AS[:], []
        try:
            speak(words)
        finally:
            SAY_AS[:] = SAY_AS_SAVED
        time.sleep(0.6)
