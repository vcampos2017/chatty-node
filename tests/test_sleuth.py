import calendar
import math
import os
import random
import stat
import struct
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ["TZ"] = "UTC"
time.tzset()
os.environ.pop("CHATTY_SLEUTH", None)
import sleuth  # noqa: E402
import deerstalker  # noqa: E402

RATE = 16000
DAY = float(calendar.timegm((2026, 12, 13, 0, 0, 0)))


def _pcm(seconds, beeps=(), freq=3200.0, seed=1):
    """Quiet room noise, plus beeps: (start s, length s) at `freq`."""
    rng = random.Random(seed)
    out = bytearray()
    for i in range(int(seconds * RATE)):
        t = i / RATE
        v = rng.gauss(0, 30)
        if any(a <= t < a + n for a, n in beeps):
            v += 9000 * math.sin(2 * math.pi * freq * t)
        out += struct.pack("<h", max(-32768, min(32767, int(v))))
    return bytes(out)


def test_parse_window():
    assert sleuth.parse_window("04:55-05:02") == (4 * 3600 + 55 * 60, 5 * 3600 + 2 * 60)
    assert sleuth.parse_window(" 23:58 - 00:03 ") == (23 * 3600 + 58 * 60, 180)
    for bad in ("", "0", "off", "5am", "25:00-01:00", "04:55-04:55", "04:55"):
        assert sleuth.parse_window(bad) is None, bad


def test_window_left():
    win = sleuth.parse_window("04:55-05:02")
    assert sleuth.window_left(win, DAY + 4 * 3600 + 54 * 60) is None
    assert sleuth.window_left(win, DAY + 4 * 3600 + 55 * 60) == 420
    assert sleuth.window_left(win, DAY + 5 * 3600) == 120
    assert sleuth.window_left(win, DAY + 5 * 3600 + 2 * 60) is None
    late = sleuth.parse_window("23:58-00:03")
    assert sleuth.window_left(late, DAY + 60) == 120
    assert sleuth.window_left(late, DAY - 60) == 240


def test_records_in_window_and_writes_notes():
    with tempfile.TemporaryDirectory() as d:
        now = [DAY + 4 * 3600 + 54 * 60 + 58]
        sent, notices = [], []
        s = sleuth.Sleuth("04:55-04:56", folder=Path(d) / "sleuth", rate=RATE, clock_fn=lambda: now[0],
                          face_send=sent.append, notice=notices.append)
        s.tick()
        assert not s.listening
        s.feed(b"\x00\x00" * 100)                        # ignored outside the window
        now[0] = DAY + 4 * 3600 + 55 * 60
        s.tick()
        assert s.listening and sent == ["sleuth:90"]
        assert stat.S_IMODE(os.stat(s.folder).st_mode) == 0o700
        assert stat.S_IMODE(os.stat(s.path).st_mode) == 0o600
        pcm = _pcm(8, beeps=[(3, 0.4), (4, 0.4), (5, 0.4)])
        for i in range(0, len(pcm), 4096):
            s.feed(pcm[i:i + 4096])
        now[0] += 61
        s.tick()
        assert not s.listening and sent[-1] == "sleuth:off"
        for _ in range(100):
            if notices:
                break
            time.sleep(0.05)
        assert notices and notices[0].startswith("Detective notes: a sound at 4:55:03 AM"), notices
        txt = s.path.with_suffix(".txt")
        assert stat.S_IMODE(os.stat(txt).st_mode) == 0o600
        text = txt.read_text()
        assert "3 beeps" in text, text
        now[0] += 5
        s.tick()                                         # once a day
        assert not s.listening


def test_analyze_finds_beeps_and_pitch():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "listen-x-1000.wav"
        import wave
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(_pcm(10, beeps=[(2 + k, 0.5) for k in range(5)]))
        notes = sleuth.analyze(path, started=DAY + 5 * 3600)
        assert len(notes["spells"]) == 1, notes
        sp = notes["spells"][0]
        assert sp["beeps"] == 5
        assert abs(sp["ts"] - (DAY + 5 * 3600 + 2)) < 0.1
        assert 3000 < sp["pitch"] < 3400, sp["pitch"]
        assert notes["background_db"] < -50
        text = sleuth.report(notes)
        assert "5:00:02 AM" in text and "5 beeps" in text


def test_quiet_room():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "listen-q-1000.wav"
        import wave
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(_pcm(3))
        notes = sleuth.analyze(path, started=DAY)
        assert notes["spells"] == []
        assert "Nothing stood out" in sleuth.report(notes)
        assert sleuth.notice_text(notes).startswith("Detective notes: all quiet")


def test_keeps_only_newest():
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        for k in range(5):
            (folder / f"listen-2026120{k}-045500-{k}.wav").write_bytes(b"")
            (folder / f"listen-2026120{k}-045500-{k}.txt").write_text("x")
        s = sleuth.Sleuth("04:55-05:02", folder=folder, keep=3)
        s._tidy()
        assert sorted(p.name[:16] for p in folder.glob("*.wav")) == [
            "listen-20261202-", "listen-20261203-", "listen-20261204-"]
        assert len(list(folder.glob("*.txt"))) == 3


def test_off_by_default():
    s = sleuth.Sleuth("")
    assert not s.enabled
    s.tick()
    s.feed(b"\x00\x00")


def test_cap_message_and_face():
    assert deerstalker.parse_face_message("420", now=0) == 420
    assert deerstalker.parse_face_message("off", now=0) == deerstalker.OFF_GRACE
    assert deerstalker.parse_face_message("99999", now=0) == deerstalker.MAX_SECONDS
    assert deerstalker.parse_face_message("nan", now=0) is None
    assert deerstalker.parse_face_message("hat", now=0) is None
    from face_model import FaceModel

    class C:
        def __getattr__(self, name):
            return lambda *a, **k: 0
    face = FaceModel(800, 480, rng=random.Random(1))
    face.set_sleuth("60", now=100.0)
    assert face.sleuth_on(120.0) and not face.sleuth_on(161.0)
    face.draw(C(), 120.0)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
