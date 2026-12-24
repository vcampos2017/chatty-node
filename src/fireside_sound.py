"""
Sounds for the fireside room (2026-12-24, Vincent asked for "charming music and/or sound effects").

While she sits by the fire (fireside.py) her speaker plays, softly:
  - the fire: a low warm rumble with little crackles and the odd pop,
  - the mantel clock ticking (tick... tock...), and on the hour it strikes the hour,
  - a little wind at the window in winter,
  - Tiny purring now and then,
  - a music box: holiday carols from December 1 to January 6 (Jingle Bells, Silent Night,
    Deck the Halls; all public domain, the same song files as her piano), the rest of the
    year Twinkle Twinkle and her own Chatty's Tune. A minute or two of just the fire between
    songs.
Everything is made on the Pi with numpy (no sound files, nothing downloaded). The noises are
shaped in the frequency domain, so their loops repeat without a seam.

Polite by design:
  - Only when someone asked her to go (voice or panel). When she goes on her own on a winter
    evening, the room is silent.
  - Quiet: CHATTY_FIRESIDE_VOLUME (0.3). It fades in over a few seconds, fades out when she
    leaves, and burns down with the fire in the last minute.
  - The speaker can only play one thing at a time, so the moment she needs it (her voice,
    a chime, the piano, Red Alert) this lets go first (speaker.py), and it only comes back
    once she's been quiet and back to waiting for a few seconds. Never while she's listening.
  - "Mute the fire" / "no music" / "quiet please" while she's there: silent for the rest of that
    visit; "play the music" / "sounds on" brings it back.
CHATTY_FIRESIDE_SOUND=0 turns the sounds off, CHATTY_FIRESIDE_MUSIC=0 keeps the fire and clock
but no music box. Hear it: python3 src/fireside_sound.py out.wav [seconds] [--quiet-season]
"""
from __future__ import annotations

import math
import os
import random
import subprocess
import threading
import time
from typing import Callable, List, Optional

try:
    import numpy as np
except ImportError:      # tests without numpy: the room is just silent
    np = None

try:
    import piano
    import speaker
    import fireside
except ImportError:  # running from another folder
    from . import piano, speaker, fireside  # type: ignore

ENABLED = os.getenv("CHATTY_FIRESIDE_SOUND", "1") != "0"
MUSIC = os.getenv("CHATTY_FIRESIDE_MUSIC", "1") != "0"
VOLUME = max(0.0, min(1.0, float(os.getenv("CHATTY_FIRESIDE_VOLUME", "0.3") or 0.3)))
DEVICE = os.getenv("CHATTY_ALSA_OUT", "plughw:CARD=PowerConf,DEV=0")
RATE = 22050
CHUNK = RATE // 10          # 0.1 s at a time
RESUME_AFTER = 4.0          # quiet this long (and back to waiting) before the fire sounds come back
FADE_IN = 3.0
FADE_OUT = 3.0
HOLD_FADE = 0.12            # letting go of the speaker for her voice: a very quick fade
FIRST_SONG = 6.0            # the first song starts a few seconds in
SONG_GAP = (60.0, 120.0)    # then a minute or two of just the fire between songs
PURR_GAP = (150.0, 360.0)

HOLIDAY_SONGS = ["silent-night", "jingle-bells", "deck-the-halls"]
YEAR_SONGS = ["twinkle-twinkle", "chattys-tune"]


# ---------------------------------------------------------------- the sounds

def _shaped_noise(seconds: float, shape: Callable, rng) -> "np.ndarray":
    """Noise with a spectrum shape(freqs), made by inverse FFT: it loops without a seam."""
    n = int(seconds * RATE)
    freqs = np.fft.rfftfreq(n, 1 / RATE)
    spec = (rng.standard_normal(len(freqs)) + 1j * rng.standard_normal(len(freqs))) * shape(freqs)
    spec[0] = 0
    out = np.fft.irfft(spec, n)
    return out / (np.max(np.abs(out)) + 1e-9)


def fire_bed(seconds: float = 20.0, seed: int = 1) -> "np.ndarray":
    """A loop of fire: a soft low rumble, a whisper of hiss, little crackles and a few pops."""
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    rumble = _shaped_noise(seconds, lambda f: np.where(f > 25, 1 / np.maximum(f, 25) ** 0.9, 0)
                           * np.exp(-f / 500), rng) * 0.22
    hiss = _shaped_noise(seconds, lambda f: np.exp(-((f - 3500) / 2500) ** 2), rng) * 0.012
    out = rumble + hiss
    t = 0.0
    while t < seconds - 0.05:                                     # crackles: mostly tiny, some bigger
        t += rng.exponential(1 / 7.0)
        i = int(t * RATE)
        big = rng.random() < 0.06
        length = int(RATE * (rng.uniform(0.004, 0.012) if not big else rng.uniform(0.02, 0.05)))
        if i + length >= n:
            break
        burst = rng.standard_normal(length) * np.exp(-np.arange(length) / (length / (3 if big else 5)))
        burst = np.diff(burst, prepend=0.0)                       # crisp, not boomy
        amp = (rng.uniform(0.18, 0.32) if big else rng.uniform(0.03, 0.16) ** 1.3 * 2)
        out[i:i + length] += burst / (np.max(np.abs(burst)) + 1e-9) * amp
    return out.astype(np.float32)


def wind_loop(seconds: float = 24.0, seed: int = 2) -> "np.ndarray":
    """Wind at the window: a soft band of noise that swells and fades."""
    rng = np.random.default_rng(seed)
    w = _shaped_noise(seconds, lambda f: np.exp(-((f - 520) / 260) ** 2), rng)
    t = np.arange(len(w)) / RATE
    swell = 0.5 + 0.5 * np.sin(2 * np.pi * t / seconds) * np.sin(2 * np.pi * 3 * t / seconds)
    return (w * swell * 0.06).astype(np.float32)


def _click(freq: float, seconds: float, amp: float) -> "np.ndarray":
    t = np.arange(int(seconds * RATE)) / RATE
    return (np.sin(2 * np.pi * freq * t) * np.exp(-t * 90) * amp).astype(np.float32)


def tick() -> "np.ndarray":
    return _click(2400, 0.04, 0.05) + _click(1200, 0.04, 0.02)


def tock() -> "np.ndarray":
    return _click(1700, 0.05, 0.05) + _click(850, 0.05, 0.02)


def bell(freq: float = 392.0, seconds: float = 2.6, amp: float = 0.4) -> "np.ndarray":
    """One soft strike of the mantel clock's chime."""
    t = np.arange(int(seconds * RATE)) / RATE
    out = np.zeros_like(t)
    for mult, gain, decay in ((1.0, 1.0, 1.4), (2.0, 0.5, 0.9), (2.76, 0.3, 0.6), (5.4, 0.12, 0.25)):
        out += np.sin(2 * np.pi * freq * mult * t) * gain * np.exp(-t / decay)
    out *= np.minimum(1.0, t / 0.004)
    return (out / np.max(np.abs(out)) * amp).astype(np.float32)


def strikes(hour: int) -> "np.ndarray":
    """The hour, struck on the bell (1 to 12 strikes, 2 seconds apart)."""
    count = hour % 12 or 12
    one = bell()
    out = np.zeros(int((count - 1) * 2.0 * RATE) + len(one), dtype=np.float32)
    for k in range(count):
        i = int(k * 2.0 * RATE)
        out[i:i + len(one)] += one
    return out


def purr(seconds: float = 7.5, seed: int = 3) -> "np.ndarray":
    """Tiny purring: a low rumble pulsing about 25 times a second, breathing in and out."""
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    body = _shaped_noise(seconds, lambda f: np.exp(-((f - 140) / 90) ** 2), rng)
    pulse = (0.5 + 0.5 * np.sin(2 * np.pi * 25 * t)) ** 3
    breath = np.abs(np.sin(np.pi * t / 2.5)) * np.where((t % 5.0) < 2.5, 1.0, 0.7)
    env = np.minimum(1.0, np.minimum(t, seconds - t) / 0.8)
    return (body * pulse * breath * env * 0.11).astype(np.float32)


def music_box(song, tempo_scale: float = 1.12, amp: float = 0.5) -> "np.ndarray":
    """A song file played on a little music box: bright metal tines, an octave up."""
    notes = [(s * tempo_scale, d * tempo_scale, n, hand) for s, d, n, hand in song.notes if n is not None]
    if not notes:
        return np.zeros(1, dtype=np.float32)
    end = max(s + d for s, d, _, _ in notes) + 2.5
    out = np.zeros(int(end * RATE), dtype=np.float32)
    cache = {}
    for start, _, n, hand in notes:
        key = (n, hand)
        if key not in cache:
            f = 440.0 * 2 ** ((n + 12 - 69) / 12)
            ring = 1.6 if hand == "right" else 1.0
            t = np.arange(int(2.4 * RATE)) / RATE
            tone = (np.sin(2 * np.pi * f * t) * np.exp(-t / ring)
                    + 0.28 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t / 0.35)
                    + 0.12 * np.sin(2 * np.pi * f * 5.43 * t) * np.exp(-t / 0.08))
            tone *= np.minimum(1.0, t / 0.002)
            cache[key] = (tone * (1.0 if hand == "right" else 0.45)).astype(np.float32)
        tone = cache[key]
        i = int(start * RATE)
        j = min(len(out), i + len(tone))
        out[i:j] += tone[:j - i]
    peak = float(np.max(np.abs(out))) or 1.0
    return out / peak * amp


def playlist(now: float) -> List[str]:
    return HOLIDAY_SONGS if fireside.holiday(now) else YEAR_SONGS


# ---------------------------------------------------------------- the player

class Ambience:
    """Plays the room's sounds through one aplay that reads raw sound from us.

    face_message() hears from the face when a visit starts or ends; tick() is called from the
    voice node's main loop (free = she's waiting, not talking or listening); hold() is what
    speaker.before_play() calls when something else needs the speaker right now."""

    def __init__(self, popen=subprocess.Popen, clock=time.time, rng=None, enabled: Optional[bool] = None):
        self.popen, self.clock = popen, clock
        self.rng = rng or random.Random()
        self.enabled = (ENABLED and np is not None) if enabled is None else enabled
        self.until = 0.0            # the visit lasts until then
        self.sound = False          # this visit has sound (someone asked her to go)
        self.muted = False
        self.leaving_at = 0.0
        self._lock = threading.Lock()
        self._thread = None
        self._stop = threading.Event()
        self._stop_fade = FADE_OUT
        self._proc = None
        self._parts = None          # the sounds, made once
        self.voices = []            # [samples, position, gain, kind]: a song, a purr, the chime
        self.pos = 0                # samples played this visit
        self.gain = 0.0
        self.next_song_at = 0.0     # in samples played
        self.next_purr_at = 0.0
        self.song_index = 0
        self.chimed_hour = None
        self.last_error = ""
        if self.enabled:
            speaker.register(self.hold)

    # --- what the face says
    def face_message(self, value: str, now: Optional[float] = None) -> None:
        """'on:<until>:sound' / 'on:<until>:quiet' (a visit starts or gets longer), 'off' (she left)."""
        now = self.clock() if now is None else now
        parts = (value or "").strip().split(":")
        if parts[0] == "off":
            if self.visiting(now):
                self.until = min(self.until, now + FADE_OUT)
                self.leaving_at = now
            return
        if parts[0] != "on" or len(parts) < 2:
            return
        try:
            until = float(parts[1])
        except ValueError:
            return
        if until != until:
            return
        fresh = not self.visiting(now)
        self.until = until
        self.leaving_at = 0.0
        if fresh:
            self.sound = len(parts) > 2 and parts[2] == "sound"
            self.muted = False
            self.pos = 0
            self.voices = []
            self.next_song_at = FIRST_SONG * RATE
            self.next_purr_at = self.rng.uniform(40, 120) * RATE
            self.song_index = self.rng.randrange(len(HOLIDAY_SONGS))
            self.chimed_hour = time.localtime(now).tm_hour if time.localtime(now).tm_min == 0 else None
        elif len(parts) > 2 and parts[2] == "sound":
            self.sound = True        # asked to go while she was already there on her own

    def visiting(self, now: Optional[float] = None) -> bool:
        now = self.clock() if now is None else now
        return now < self.until

    def mute(self, on: bool = True) -> None:
        self.muted = on
        if on:
            self.stop(fade=1.5)

    def wanted(self, now: float) -> bool:
        return self.enabled and self.sound and not self.muted and self.visiting(now)

    # --- the main loop
    def tick(self, now: float, free: bool) -> None:
        """Start the sounds when they're wanted and she's free; stop them when she isn't."""
        if not self.enabled:
            return
        playing = self.playing()
        if not free:                     # she's awake, listening or talking: the room goes quiet
            if playing:
                self.stop(fade=0.4)
            return
        if not self.wanted(now):         # muted, or the visit is over
            if playing:
                self.stop(fade=FADE_OUT)
            return
        if not playing and now - speaker.last_used >= RESUME_AFTER:
            self.start()

    def playing(self) -> bool:
        t = self._thread
        return t is not None and t.is_alive()

    def start(self) -> None:
        with self._lock:
            if self.playing():
                return
            self._stop.clear()
            self.gain = 0.0
            self._thread = threading.Thread(target=self._run, daemon=True, name="fireside-sound")
            self._thread.start()

    def stop(self, fade: float = FADE_OUT) -> None:
        """Fade out and let go of the speaker (returns at once)."""
        self._stop_fade = fade
        self._stop.set()

    def hold(self) -> None:
        """Something else needs the speaker now: let go quickly and wait until it's free."""
        if not self.playing():
            return
        self.stop(fade=HOLD_FADE)
        t = self._thread
        if t is not None:
            t.join(timeout=1.5)
        proc = self._proc
        if proc is not None and proc.poll() is None:      # still holding it: make sure
            try:
                proc.kill()
                proc.wait(timeout=1.0)
            except Exception:
                pass

    # --- making the sound
    def _ensure_parts(self):
        if self._parts is None:
            self._parts = {"fire": fire_bed(), "wind": wind_loop(), "tick": tick(), "tock": tock(),
                           "purr": purr(), "songs": {}}
        return self._parts

    def _song(self, key: str):
        songs = self._ensure_parts()["songs"]
        if key not in songs:
            song = piano.load(key)
            songs[key] = music_box(song) if song else None
        return songs[key]

    def target_gain(self, now: float) -> float:
        """How loud right now (0..1 of VOLUME): burns down with the fire, fades when she leaves."""
        if not self.wanted(now):
            return 0.0
        left = self.until - now
        span = FADE_OUT if self.leaving_at else fireside.EMBERS_SECONDS
        return max(0.0, min(1.0, left / span))

    def next_chunk(self, now: float, n: int = CHUNK) -> "np.ndarray":
        """The next n samples of the room (floats, -1..1, before the volume)."""
        parts = self._ensure_parts()
        idx = (self.pos + np.arange(n))
        fire = parts["fire"]
        out = fire[idx % len(fire)].copy()
        if fireside.snowy(now):
            wind = parts["wind"]
            out += wind[idx % len(wind)]
        # the clock: tick on the second, tock on the half
        for k, name in ((0, "tick"), (RATE // 2, "tock")):
            click = parts[name]
            start = max(0, ((self.pos - k - len(click)) // RATE + 1) * RATE + k)
            while start < self.pos + n:
                a, b = max(start, self.pos), min(start + len(click), self.pos + n)
                if a < b:
                    out[a - self.pos:b - self.pos] += click[a - start:b - start]
                start += RATE
        # on the hour, the chime
        d = time.localtime(now)
        if d.tm_min == 0 and self.chimed_hour != d.tm_hour:
            self.chimed_hour = d.tm_hour
            self.voices.append([strikes(d.tm_hour), 0, 1.0, "chime"])
        # a song now and then, Tiny's purr now and then
        if MUSIC and self.pos >= self.next_song_at and not any(v[3] == "song" for v in self.voices):
            songs = playlist(now)
            key = songs[self.song_index % len(songs)]
            self.song_index += 1
            samples = self._song(key)
            if samples is not None:
                self.voices.append([samples, 0, 1.0, "song"])
                self.next_song_at = self.pos + len(samples) + self.rng.uniform(*SONG_GAP) * RATE
            else:
                self.next_song_at = self.pos + 30 * RATE
        if self.pos >= self.next_purr_at:
            self.voices.append([parts["purr"], 0, 0.8, "purr"])
            self.next_purr_at = self.pos + self.rng.uniform(*PURR_GAP) * RATE
        keep = []
        for v in self.voices:
            samples, at, gain, _ = v
            piece = samples[at:at + n]
            out[:len(piece)] += piece * gain
            v[1] = at + n
            if v[1] < len(samples):
                keep.append(v)
        self.voices = keep
        self.pos += n
        return out

    def _run(self):
        proc = None
        try:
            proc = self._proc = self.popen(
                ["aplay", "-q", "-D", DEVICE, "-t", "raw", "-f", "S16_LE", "-r", str(RATE), "-c", "1",
                 "--buffer-time=250000", "-"],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            while True:
                now = self.clock()
                stopping = self._stop.is_set()
                target = 0.0 if stopping else self.target_gain(now)
                fade = self._stop_fade if stopping else (FADE_IN if target > self.gain else FADE_OUT)
                step = (CHUNK / RATE) / max(0.05, fade)
                g0 = self.gain
                g1 = min(target, g0 + step) if target > g0 else max(target, g0 - step)
                self.gain = g1
                chunk = self.next_chunk(now) * np.linspace(g0, g1, CHUNK, dtype=np.float32) * VOLUME
                pcm = (np.clip(chunk, -1, 1) * 32000).astype("<i2").tobytes()
                proc.stdin.write(pcm)
                if stopping and g1 <= 0.0:
                    break
                if not stopping and target <= 0.0 and g1 <= 0.0:
                    break                            # the fire burned down
        except Exception as e:                       # the speaker unplugged, aplay missing...
            self.last_error = repr(e)
            print(f"(fireside sounds stopped: {e!r})", flush=True)
        finally:
            if proc is not None:
                try:
                    proc.stdin.close()
                except Exception:
                    pass
                try:
                    proc.wait(timeout=1.5)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            self._proc = None


def render(seconds: float, now: Optional[float] = None, seed: int = 5) -> "np.ndarray":
    """The room's sound for a while, as one array (for listening on a computer, and the tests)."""
    now = time.time() if now is None else now
    amb = Ambience(rng=random.Random(seed), enabled=True)
    speaker.unregister(amb.hold)
    amb.face_message(f"on:{now + seconds + 120}:sound", now)
    out = []
    for k in range(int(seconds * 10)):
        g = min(1.0, k / (FADE_IN * 10))
        out.append(amb.next_chunk(now + k / 10) * g * VOLUME)
    return np.concatenate(out) if out else np.zeros(0, dtype=np.float32)


def write_wav(path: str, seconds: float = 60.0, now: Optional[float] = None) -> str:
    import wave
    audio = render(seconds, now)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((np.clip(audio, -1, 1) * 32000).astype("<i2").tobytes())
    return path


if __name__ == "__main__":
    import sys
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    when = time.mktime((2026, 12, 24, 20, 59, 30, 0, 0, -1))
    if "--quiet-season" in sys.argv:
        when = time.mktime((2027, 3, 14, 20, 59, 30, 0, 0, -1))
    path = args[0] if args else "fireside.wav"
    secs = float(args[1]) if len(args) > 1 else 60.0
    print("wrote", write_wav(path, secs, when))
