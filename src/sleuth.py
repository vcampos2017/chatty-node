"""
Detective Chatty: she puts on her deerstalker cap and records the room for a few
minutes at a set time each day, to catch a mystery sound (Vincent, 2026-12-12:
something near her desk beeps at about 5 a.m. and he can't tell what).

How it works:
  - The recording is the voice node's OWN mic stream (`feed()` is called from its
    arecord reader), so there's no second arecord fighting over the speakerphone
    and "Hey Chatty" keeps working while she listens.
  - It goes to a WAV file in CHATTY_SLEUTH_DIR (~/.local/share/chatty/sleuth),
    folder 700 and files 600, and NEVER leaves the Pi on its own. Only the last
    CHATTY_SLEUTH_KEEP (3) recordings are kept.
  - While she listens her face wears the deerstalker cap (`sleuth:<seconds>` face
    message, deerstalker.py). Silent: nothing is said, so it's fine at night.
  - Afterward she writes her detective notes (a .txt next to the WAV, the journal,
    and a short face notice): the room's usual noise, each loud spell with its clock
    time, length, loudness, pitch and how many beeps, and the loudest moment.

Settings (/etc/chatty/secrets.env):
  CHATTY_SLEUTH=04:55-05:02   when to listen every day (24 h clock, local time).
                              Empty or 0 = off (the default).
  CHATTY_SLEUTH_KEEP=3        how many recordings to keep
  CHATTY_SLEUTH_DIR           where they go
  CHATTY_SLEUTH_CAP=0         no cap on her face

On the Pi:
  python3 src/sleuth.py --report         the latest detective notes
  python3 src/sleuth.py --analyze F.wav  notes for any 16-bit mono WAV
"""
from __future__ import annotations

import array
import math
import os
import sys
import threading
import time
import wave
from pathlib import Path
from typing import Callable, List, Optional, Tuple

try:
    import numpy as np
except ImportError:          # the cloud workspace; the Pi has numpy
    np = None

WINDOW = os.getenv("CHATTY_SLEUTH", "").strip()
KEEP = max(1, int(os.getenv("CHATTY_SLEUTH_KEEP", "3") or 3))
DIR = Path(os.path.expanduser(os.getenv("CHATTY_SLEUTH_DIR", "~/.local/share/chatty/sleuth")))
CAP = os.getenv("CHATTY_SLEUTH_CAP", "1") != "0"
EVERY = 2.0                 # how often the schedule is checked (seconds)
FRAME = 0.05                # 50 ms frames for counting beeps
QUIET_DB = -60.0


def parse_window(text: str) -> Optional[Tuple[int, int]]:
    """'04:55-05:02' -> (start, end) in seconds after midnight; None = off / not understood.
    A window may cross midnight ('23:58-00:03')."""
    t = (text or "").strip().lower().replace(" ", "")
    if t in ("", "0", "off", "no"):
        return None
    try:
        a, b = t.split("-")
        out = []
        for part in (a, b):
            hh, mm = part.split(":")
            h, m = int(hh), int(mm)
            if not (0 <= h < 24 and 0 <= m < 60):
                return None
            out.append(h * 3600 + m * 60)
    except ValueError:
        return None
    if out[0] == out[1]:
        return None
    return out[0], out[1]


def _secs_of_day(ts: float) -> int:
    lt = time.localtime(ts)
    return lt.tm_hour * 3600 + lt.tm_min * 60 + lt.tm_sec


def window_left(window: Tuple[int, int], ts: float) -> Optional[float]:
    """Seconds left in the window at `ts`, or None when outside it."""
    start, end = window
    s = _secs_of_day(ts) + (ts % 1)
    length = (end - start) % 86400
    into = (s - start) % 86400
    if into < length:
        return length - into
    return None


def clock(ts: float, seconds: bool = True) -> str:
    """5:00:12 AM"""
    lt = time.localtime(ts)
    h = lt.tm_hour % 12 or 12
    text = f"{h}:{lt.tm_min:02d}" + (f":{lt.tm_sec:02d}" if seconds else "")
    return text + (" AM" if lt.tm_hour < 12 else " PM")


def _db(rms: float) -> float:
    return 20 * math.log10(rms / 32768.0) if rms > 0 else -120.0


def _samples(data: bytes):
    if np is not None:
        return np.frombuffer(data[: len(data) // 2 * 2], dtype="<i2").astype(np.float64)
    a = array.array("h")
    a.frombytes(data[: len(data) // 2 * 2])
    if sys.byteorder == "big":
        a.byteswap()
    return a


def _rms(samples) -> float:
    if np is not None:
        return float(np.sqrt(np.mean(samples * samples))) if len(samples) else 0.0
    n = len(samples)
    return math.sqrt(sum(x * x for x in samples) / n) if n else 0.0


def _pitch(samples, rate: int) -> Optional[float]:
    """The strongest frequency (Hz), 100 Hz-8 kHz. numpy FFT; zero crossings without it."""
    if len(samples) < 256:
        return None
    if np is not None:
        x = samples[: min(len(samples), rate * 2)]
        x = x - x.mean()
        spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
        freqs = np.fft.rfftfreq(len(x), 1.0 / rate)
        ok = (freqs >= 100) & (freqs <= min(8000, rate / 2 - 1))
        if not ok.any() or spec[ok].max() <= 0:
            return None
        return float(freqs[ok][int(np.argmax(spec[ok]))])
    crossings = sum(1 for i in range(1, len(samples)) if (samples[i - 1] < 0) != (samples[i] < 0))
    return crossings * rate / (2.0 * len(samples))


def analyze(path: Path, started: Optional[float] = None) -> dict:
    """Detective notes for a 16-bit mono WAV: background noise, loud spells, beeps."""
    with wave.open(str(path), "rb") as w:
        rate, width, chans = w.getframerate(), w.getsampwidth(), w.getnchannels()
        if width != 2 or chans != 1:
            raise ValueError("needs a 16-bit mono WAV")
        data = w.readframes(w.getnframes())
    if started is None:
        try:
            started = float(path.stem.split("-")[-1])
        except ValueError:
            started = path.stat().st_mtime - len(data) / 2 / rate
    step = int(rate * FRAME)
    frames = []                       # rms of each 50 ms frame
    for i in range(0, len(data) // 2 - step + 1, step):
        frames.append(_rms(_samples(data[i * 2:(i + step) * 2])))
    seconds = len(data) / 2 / rate
    notes = dict(started=started, seconds=seconds, rate=rate, spells=[], loudest=None,
                 background_db=QUIET_DB)
    if not frames:
        return notes
    ordered = sorted(frames)
    background = ordered[len(ordered) // 2]          # the median frame: the room's usual noise
    notes["background_db"] = _db(background)
    # a frame is "loud" when it's 4x (12 dB) over the room and not just a whisper
    loud_at = max(background * 4, 32768 * 10 ** (QUIET_DB / 20) * 4)
    loud = [r > loud_at for r in frames]
    peak_i = max(range(len(frames)), key=lambda i: frames[i])
    if frames[peak_i] > loud_at:
        notes["loudest"] = dict(ts=started + peak_i * FRAME, db=_db(frames[peak_i]))
    # loud spells: loud frames with gaps under 3 s between them
    spells: List[List[int]] = []
    gap = int(3 / FRAME)
    for i, on in enumerate(loud):
        if not on:
            continue
        if spells and i - spells[-1][1] <= gap:
            spells[-1][1] = i
        else:
            spells.append([i, i])
    for a, b in spells:
        if b - a + 1 < 2:              # under 0.1 s: a click, not worth a line
            continue
        beeps, was = 0, False
        for on in loud[a:b + 1]:
            if on and not was:
                beeps += 1
            was = on
        top = max(range(a, b + 1), key=lambda i: frames[i])
        lo = max(0, top - 4) * step
        chunk = _samples(data[lo * 2:(lo + 9 * step) * 2])
        length = (b - a + 1) * FRAME
        notes["spells"].append(dict(ts=started + a * FRAME, seconds=length, db=_db(frames[top]),
                                    pitch=_pitch(chunk, rate), beeps=beeps))
    notes["spells"].sort(key=lambda s: -s["db"])
    notes["spells"] = sorted(notes["spells"][:8], key=lambda s: s["ts"])
    return notes


def _spell_line(s: dict) -> str:
    bits = [f"{clock(s['ts'])} for {s['seconds']:.1f} s", f"peak {s['db']:.0f} dB"]
    if s.get("pitch"):
        bits.append(f"pitch about {s['pitch']:,.0f} Hz")
    if s["beeps"] > 1:
        per = s["beeps"] / s["seconds"] if s["seconds"] else 0
        bits.append(f"{s['beeps']} beeps (about {per:.1f} a second)")
    return ", ".join(bits)


def report(notes: dict) -> str:
    start = notes["started"]
    lines = [f"Detective notes: I listened from {clock(start)} to {clock(start + notes['seconds'])} "
             f"({notes['seconds'] / 60:.1f} min).",
             f"The room's usual noise: about {notes['background_db']:.0f} dB."]
    if not notes["spells"]:
        lines.append("Nothing stood out: no loud spells.")
    else:
        lines.append("Loud spells:")
        lines += [" - " + _spell_line(s) for s in notes["spells"]]
    if notes.get("loudest"):
        lines.append(f"Loudest moment: {clock(notes['loudest']['ts'])} ({notes['loudest']['db']:.0f} dB).")
    return "\n".join(lines)


def notice_text(notes: dict) -> str:
    """The short version for her face."""
    if not notes["spells"]:
        return f"Detective notes: all quiet from {clock(notes['started'], False)}"
    s = max(notes["spells"], key=lambda s: s["seconds"] * 10 + s["db"] / 10)
    text = f"Detective notes: a sound at {clock(s['ts'])}, {s['seconds']:.0f} s"
    if s.get("pitch"):
        text += f", about {s['pitch']:,.0f} Hz"
    if s["beeps"] > 1:
        text += f", {s['beeps']} beeps"
    return text


class Sleuth:
    """Records the voice node's mic stream during the daily window."""

    def __init__(self, window: str = WINDOW, folder: Path = DIR, rate: int = 16000,
                 clock_fn: Callable[[], float] = time.time,
                 face_send: Optional[Callable[[str], None]] = None,
                 notice: Optional[Callable[[str], None]] = None, keep: int = KEEP, cap: bool = CAP):
        self.window = parse_window(window)
        self.folder, self.rate, self.clock, self.keep, self.cap = Path(folder), rate, clock_fn, keep, cap
        self.face_send, self.notice = face_send, notice
        self.lock = threading.Lock()
        self.wav = None
        self.path: Optional[Path] = None
        self.started = 0.0
        self.done_for: Optional[str] = None     # the day already recorded
        self.cap_sent = 0.0
        self.last_report: Optional[str] = None

    @property
    def enabled(self) -> bool:
        return self.window is not None

    @property
    def listening(self) -> bool:
        return self.wav is not None

    def feed(self, chunk: bytes) -> None:
        """From the mic thread, for every chunk. Cheap when not recording; never raises."""
        if self.wav is None:
            return
        with self.lock:
            if self.wav is None:
                return
            try:
                self.wav.writeframes(chunk)
            except Exception as e:
                print("Sleuth: couldn't write the recording:", repr(e), flush=True)
                self._close()

    def _day(self, ts: float) -> str:
        # the window's own day (a window crossing midnight counts for the day it began)
        left = window_left(self.window, ts) or 0
        start = ts + left - ((self.window[1] - self.window[0]) % 86400)
        return time.strftime("%Y-%m-%d", time.localtime(start))

    def tick(self) -> None:
        if not self.enabled:
            return
        now = self.clock()
        left = window_left(self.window, now)
        if left is not None and not self.listening and self.done_for != self._day(now):
            self._start(now)
        if self.listening:
            if left is None:
                self._finish()
            elif self.cap and now - self.cap_sent > 60:      # the face may have restarted
                self.cap_sent = now
                self._face(f"sleuth:{left + 30:.0f}")

    def _face(self, msg: str) -> None:
        if self.face_send:
            try:
                self.face_send(msg)
            except Exception:
                pass

    def _start(self, now: float) -> None:
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            os.chmod(self.folder, 0o700)
            path = self.folder / time.strftime(f"listen-%Y%m%d-%H%M%S-{int(now)}.wav", time.localtime(now))
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            f = os.fdopen(fd, "wb")
            w = wave.open(f, "wb")
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self.rate)
        except Exception as e:
            print("Sleuth: couldn't start a recording:", repr(e), flush=True)
            self.done_for = self._day(now)
            return
        with self.lock:
            self.wav, self.path, self.started = w, path, now
        self.done_for = self._day(now)
        print(f"Sleuth: deerstalker on, listening until the window ends ({path.name})", flush=True)
        self.cap_sent = 0.0

    def _close(self) -> None:
        w, self.wav = self.wav, None
        if w is not None:
            try:
                w.close()
            except Exception:
                pass

    def _finish(self) -> None:
        with self.lock:
            self._close()
        if self.cap:
            self._face("sleuth:off")
        path = self.path
        print("Sleuth: done listening", flush=True)
        self._tidy()
        if path is None:
            return
        threading.Thread(target=self._write_notes, args=(path, self.started), daemon=True,
                         name="sleuth-notes").start()

    def _write_notes(self, path: Path, started: float) -> None:
        try:
            notes = analyze(path, started)
            text = report(notes)
            txt = path.with_suffix(".txt")
            fd = os.open(txt, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(text + "\n")
            self.last_report = text
            print(text, flush=True)
            if self.notice:
                self.notice(notice_text(notes))
        except Exception as e:
            print("Sleuth: couldn't work out the notes:", repr(e), flush=True)

    def _tidy(self) -> None:
        """Keep only the newest recordings (and their notes)."""
        try:
            wavs = sorted(self.folder.glob("listen-*.wav"))
            for old in wavs[:-self.keep]:
                old.unlink(missing_ok=True)
                old.with_suffix(".txt").unlink(missing_ok=True)
        except OSError as e:
            print("Sleuth: couldn't tidy old recordings:", repr(e), flush=True)

    def run_forever(self) -> None:
        while True:
            try:
                self.tick()
            except Exception as e:
                print("Sleuth hiccup (still running):", repr(e), flush=True)
            time.sleep(EVERY)

    def start(self) -> "Sleuth":
        if self.enabled:
            print(f"Sleuth: will listen every day {WINDOW or ''}".rstrip(), flush=True)
            threading.Thread(target=self.run_forever, daemon=True, name="sleuth").start()
        elif WINDOW:
            print(f"Sleuth: didn't understand CHATTY_SLEUTH={WINDOW!r} (use 04:55-05:02)", flush=True)
        return self


def latest(folder: Path = DIR) -> Optional[Path]:
    wavs = sorted(Path(folder).glob("listen-*.wav"))
    return wavs[-1] if wavs else None


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--analyze"] and len(args) > 1:
        print(report(analyze(Path(args[1]))))
    elif args[:1] in (["--report"], []):
        p = latest()
        if not p:
            print(f"No recordings yet in {DIR}. Window: {WINDOW or 'off (set CHATTY_SLEUTH)'}")
        else:
            txt = p.with_suffix(".txt")
            print(txt.read_text().rstrip() if txt.exists() else report(analyze(p)))
            print(f"Recording: {p}")
    else:
        print(__doc__)
