import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ["CHATTY_CURIOSITY"] = "0"
os.environ["CHATTY_GAMES"] = "0"
os.environ["CHATTY_DOODLES"] = "0"
os.environ.pop("CHATTY_FORCE_HOLIDAY", None)
import fireside  # noqa: E402
from face_model import FaceModel  # noqa: E402


def at(y, mo, d, hh=20, mm=0):
    return time.mktime((y, mo, d, hh, mm, 0, 0, 0, -1))


EVE = at(2026, 12, 24, 21)


class Canvas:
    """Records what the face draws."""

    def __init__(self):
        self.pictures = []
        self.texts = []

    def __getattr__(self, name):
        return lambda *a, **k: None

    def pixels(self, img, src, dst, alpha=1.0):
        self.pictures.append((img, src, dst))

    def text(self, txt, pos, size, color):
        self.texts.append(txt)

    def measure(self, txt, size):
        return len(txt) * size * 0.5


def test_what_lights_the_fire():
    for line in ["light the fire", "light the fireplace", "can you light a cozy fire",
                 "lets sit by the fire", "go sit by the fireplace", "warm up by the fire",
                 "show me your fireplace room", "build a fire"]:
        assert fireside.asked(line) == "light", line
    for line in ["put out the fire", "leave the fire", "go back to your face", "blow out the fire"]:
        assert fireside.asked(line) == "out", line


def test_real_fires_are_not_her_fireplace():
    for line in ["youre fired", "is there a fire alarm", "call the fire department", "the house is on fire",
                 "how far is the wildfire", "what time is it", ""]:
        assert fireside.asked(line) is None, line


def test_stockings_only_when_decorated():
    os.environ["CHATTY_FORCE_HOLIDAY"] = "1"
    try:
        assert fireside.asked("who are the stockings for") == "stockings"
        line = fireside.reply_for("stockings")
        for name in ("Rain", "Greenhouse", "Lightning", "Word Clock", "Matrix", "Tiny"):
            assert name in line
    finally:
        os.environ.pop("CHATTY_FORCE_HOLIDAY")


def test_christmas_lines():
    assert fireside.EVE_LINE in fireside.reply_for("light", EVE)
    assert fireside.DAY_LINE in fireside.reply_for("light", at(2026, 12, 25, 9))
    assert fireside.reply_for("light", at(2027, 3, 1), random.Random(1)) in fireside.LIGHT_LINES


def test_holiday_dates():
    assert fireside.holiday(at(2026, 12, 1, 12))
    assert fireside.holiday(at(2027, 1, 6, 12))
    assert not fireside.holiday(at(2027, 1, 7, 12))
    assert not fireside.holiday(at(2026, 11, 30, 12))


def test_face_message():
    assert fireside.parse_face_message("", 100) == 100 + fireside.MINUTES * 60
    assert fireside.parse_face_message("30", 100) == 100 + 1800
    assert fireside.parse_face_message("999", 100) == 100 + fireside.MAX_MINUTES * 60
    assert fireside.parse_face_message("off", 100) == 100 + fireside.OFF_GRACE
    assert fireside.parse_face_message("nan", 100) is None
    assert fireside.parse_face_message("cocoa", 100) is None


def _face():
    face = FaceModel(800, 480, rng=random.Random(2))
    face.last_activity = EVE
    return face


def test_room_is_drawn_and_fills_the_screen():
    face = _face()
    face.set_fireside("", now=EVE)
    face.update(0.1, EVE + 0.1)
    c = Canvas()
    face.draw(c, EVE + 0.1)
    assert len(c.pictures) == 1
    img, src, dst = c.pictures[0]
    assert (img.w, img.h) == (fireside.W, fireside.H) and not img.smooth
    assert dst == (0, 0, 800, 480)
    # activity() reads the clock itself: pretend it's still Christmas Eve (this test used to
    # fail once the real date passed EVE)
    real = time.time
    time.time = lambda: EVE + 0.1
    try:
        assert face.activity() == "fireside"
    finally:
        time.time = real
    assert "By the fire - tap to leave" in c.texts


def test_fire_burns_and_dies_down():
    room = fireside.Fireside(0, 600, random.Random(1))
    hot = sum(map(sum, room.heat))
    assert hot > 0 and room.strength(10) == 1.0
    assert 0 < room.strength(570) < 1
    for _ in range(40):
        room._step_fire(0.0)
    assert sum(map(sum, room.heat)) < hot      # embers


def test_tap_leaves_without_waking():
    face = _face()
    face.set_fireside("", now=EVE)
    assert face.handle_tap((400, 240), now=EVE + 5) is True
    assert face.fireside_on(EVE + 6)
    face.update(0.1, EVE + 5 + fireside.OFF_GRACE + 0.1)
    assert face.fireside is None


def test_off_message_and_time_up():
    face = _face()
    face.set_fireside("1", now=EVE)
    face.update(0.1, EVE + 30)
    assert face.fireside_on(EVE + 30)
    face.update(0.1, EVE + 61)
    assert face.fireside is None
    face.set_fireside("", now=EVE + 100)
    face.set_fireside("off", now=EVE + 101)
    assert face.fireside.leaving
    face.update(0.1, EVE + 106)
    assert face.fireside is None


def test_red_alert_wins():
    face = _face()
    face.set_fireside("", now=EVE)
    face.set_red_alert(f"{EVE + 900}::Tornado Warning", now=EVE + 1)
    assert not face.fireside_on(EVE + 1)
    face.update(0.1, EVE + 1.1)
    assert face.fireside is None


def test_she_talks_and_dozes_in_the_room():
    face = _face()
    face.set_fireside("", now=EVE)
    for state in ("speaking", "listening", "sleepy", "love_talk"):
        face.set_state(state, now=EVE + 1)
        face.set_level(0.7)
        face.update(0.1, EVE + 1.2)
        c = Canvas()
        face.draw(c, EVE + 1.2)
        assert c.pictures, state


def test_sleigh_on_christmas_eve_stays_in_the_window():
    room = fireside.Fireside(EVE, EVE + 600, random.Random(4))
    room.next_sleigh = EVE
    c = Canvas()
    for k in range(20):
        room.draw(c, 800, 480, EVE + k * 0.4)
    assert room.sleigh_at or room.next_sleigh > EVE


def test_antenna_glows_when_a_node_checks_in():
    face = _face()
    face.set_fireside("ping:rain", now=EVE)          # not in the room: nothing happens
    assert face.fireside is None
    face.set_fireside("", now=EVE)
    face.set_fireside("ping:rain", now=EVE + 1)
    assert face.fireside.ping == ("rain", EVE + 1)
    room = face.fireside
    quiet = room._antenna_color(EVE + 10, (225, 240, 236))
    lit = room._antenna_color(EVE + 1.1, (225, 240, 236))
    assert lit != quiet
    assert sum(lit) - sum(quiet) != 0 and lit[2] > lit[0]      # rain's blue shows
    c = Canvas()
    face.draw(c, EVE + 1.2)
    assert c.pictures


def test_she_is_in_the_armchair_with_tiny_on_her_lap():
    room = fireside.Fireside(EVE, EVE + 600, random.Random(2))
    p = fireside.Paint(bytearray(room._base_for(EVE)[0]))
    class F:
        state, color, open, blink, level = "idle", (225, 240, 236), 1.0, 0.0, 0.0
        gaze = drift = (0, 0)
    room._draw_chatty(p, EVE + 5, F())
    hx, hy = fireside.HEAD_X, fireside.HEAD_Y
    assert p.get(hx + 1, hy + 1) == fireside.SCREEN or p.get(hx + 2, hy + 2) == fireside.SCREEN
    found = any(p.get(x, y) == fireside.CAT for x in range(fireside.BODY_X, fireside.BODY_X + 24)
                for y in range(fireside.BODY_Y, fireside.BODY_Y + 10))
    assert found, "Tiny is on her lap"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
