import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ["CHATTY_CURIOSITY"] = "0"
os.environ["CHATTY_GAMES"] = "0"
os.environ["CHATTY_DOODLES"] = "0"
os.environ.pop("CHATTY_FORCE_HOLIDAY", None)
import numpy as np  # noqa: E402
import fireside  # noqa: E402
import fireside_sound as fs  # noqa: E402
import speaker  # noqa: E402
from face_model import FaceModel  # noqa: E402


def at(y, mo, d, hh=20, mm=0, ss=0):
    return time.mktime((y, mo, d, hh, mm, ss, 0, 0, -1))


EVE = at(2026, 12, 24, 20, 30)


class FakeStdin:
    def __init__(self, proc):
        self.proc = proc

    def write(self, data):
        if self.proc.closed:
            raise BrokenPipeError
        self.proc.written += len(data)
        time.sleep(0.002)

    def close(self):
        self.proc.closed = True


class FakeProc:
    made = []

    def __init__(self, args, **kw):
        self.args = args
        self.written = 0
        self.closed = False
        self.stdin = FakeStdin(self)
        FakeProc.made.append(self)

    def poll(self):
        return 0 if self.closed else None

    def wait(self, timeout=None):
        return 0

    def kill(self):
        self.closed = True


def _amb(now=EVE):
    clock = [now]
    amb = fs.Ambience(popen=FakeProc, clock=lambda: clock[0], rng=random.Random(1), enabled=True)
    return amb, clock


def _wait(cond, seconds=3.0):
    end = time.time() + seconds
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_sounds_are_made_and_never_clip():
    audio = fs.render(70, now=at(2026, 12, 24, 20, 59, 20))     # the chime at 9 PM, a carol
    assert len(audio) == 70 * fs.RATE
    assert np.max(np.abs(audio)) < 0.9
    assert np.sqrt(np.mean(audio ** 2)) > 0.003                  # not silent


def test_hour_is_struck():
    assert len(fs.strikes(9)) > len(fs.strikes(1))
    assert len(fs.strikes(0)) == len(fs.strikes(12))             # midnight: twelve strikes
    amb, _ = _amb()
    speaker.unregister(amb.hold)
    amb.face_message(f"on:{EVE + 3600}:sound", EVE)
    amb.chimed_hour = None
    amb.next_chunk(at(2026, 12, 24, 21, 0, 5))
    assert any(v[3] == "chime" for v in amb.voices)
    amb.next_chunk(at(2026, 12, 24, 21, 0, 6))
    assert sum(v[3] == "chime" for v in amb.voices) == 1          # once per hour


def test_carols_in_december_and_other_tunes_later():
    assert fs.playlist(EVE) == fs.HOLIDAY_SONGS
    assert fs.playlist(at(2027, 3, 14)) == fs.YEAR_SONGS
    import piano
    for key in fs.HOLIDAY_SONGS + fs.YEAR_SONGS:
        assert piano.load(key) is not None, key


def test_plays_only_when_asked_and_she_is_free():
    amb, clock = _amb()
    speaker.last_used = 0
    amb.face_message(f"on:{EVE + 600}:quiet", EVE)               # she went on her own: silent
    amb.tick(EVE + 10, free=True)
    assert not amb.playing()
    amb.face_message(f"on:{EVE + 600}:sound", EVE)               # then someone asked
    amb.tick(EVE + 10, free=True)
    assert _wait(lambda: FakeProc.made and FakeProc.made[-1].written > 0)
    assert "-t" in FakeProc.made[-1].args and "raw" in FakeProc.made[-1].args
    amb.tick(EVE + 11, free=False)                               # "Hey Chatty": the room goes quiet
    assert _wait(lambda: not amb.playing())
    speaker.unregister(amb.hold)


def test_lets_go_of_the_speaker_for_her_voice():
    amb, clock = _amb()
    speaker.last_used = 0
    amb.face_message(f"on:{EVE + 600}:sound", EVE)
    amb.tick(EVE + 5, free=True)
    assert _wait(amb.playing)
    speaker.before_play()                                        # tts / chime / piano is about to play
    assert not amb.playing()
    assert FakeProc.made[-1].closed
    amb.tick(time.time() + 1, free=True)                         # not straight back
    assert not amb.playing()
    speaker.last_used = 0
    amb.tick(EVE + 30, free=True)
    assert _wait(amb.playing)
    amb.hold()
    speaker.unregister(amb.hold)


def test_mute_and_leaving():
    amb, clock = _amb()
    speaker.unregister(amb.hold)
    amb.face_message(f"on:{EVE + 600}:sound", EVE)
    assert amb.wanted(EVE + 1)
    amb.mute(True)
    assert not amb.wanted(EVE + 1)
    amb.mute(False)
    assert amb.target_gain(EVE + 1) == 1.0
    assert 0 < amb.target_gain(EVE + 570) < 1                     # burning down with the fire
    amb.face_message("off", EVE + 100)
    assert amb.until == EVE + 100 + fs.FADE_OUT
    assert 0 < amb.target_gain(EVE + 101) < 1
    assert amb.target_gain(EVE + 104) == 0
    assert not amb.visiting(EVE + 104)


def test_bad_messages_are_ignored():
    amb, _ = _amb()
    speaker.unregister(amb.hold)
    for msg in ("", "on", "on:nan:sound", "on:soon:sound", "dance"):
        amb.face_message(msg, EVE)
        assert not amb.visiting(EVE)


def test_face_tells_the_voice_node():
    face = FaceModel(800, 480, rng=random.Random(2))
    face.last_activity = EVE
    face.set_fireside("", now=EVE)
    assert face.outbox[-1].startswith("fireside:on:") and face.outbox[-1].endswith(":sound")
    face.handle_tap((10, 10), now=EVE + 3)
    assert face.outbox[-1] == "fireside:off"
    face.outbox.clear()
    face.set_fireside("10", now=EVE + 100, asked=False)
    assert face.outbox[-1].endswith(":quiet")


def test_mute_words_only_by_the_fire():
    assert fireside.asked("mute the music", visiting=True) == "hush"
    assert fireside.asked("quiet please", visiting=True) == "hush"
    assert fireside.asked("play the music", visiting=True) == "sound"
    assert fireside.asked("turn the music back on", visiting=True) == "sound"
    assert fireside.asked("stop the music") is None
    assert fireside.asked("play the music") is None


def test_speaker_gate_survives_a_broken_holder():
    def broken():
        raise RuntimeError("oops")
    speaker.register(broken)
    try:
        speaker.before_play()
    finally:
        speaker.unregister(broken)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
