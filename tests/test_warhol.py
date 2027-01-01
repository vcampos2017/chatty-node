"""Andy Warhol's birthday: 15 minutes of fame, the pop art face, honest quote lines, wiring."""
import os
import random
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("CHATTY_NIGHT_MODE", "0")
os.environ["CHATTY_CURIOSITY"] = "0"
os.environ["CHATTY_GAMES"] = "0"
os.environ["CHATTY_DOODLES"] = "0"
import pop_art  # noqa: E402
import warhol  # noqa: E402
import words  # noqa: E402
from face_model import FaceModel  # noqa: E402

SRC = os.path.join(os.path.dirname(__file__), "..", "src")
T = 1_000_000.0


def _at(month, day, hour=12, minute=0, year=2027):
    return time.mktime((year, month, day, hour, minute, 0, 0, 0, -1))


def ask(said):
    return warhol.asked(words.normalize(said))


def test_what_you_might_say():
    cases = {
        "Who was Andy Warhol?": ("fact", ""),
        "tell me more about this: who was andy warhol": ("fact", ""),
        "What is pop art?": ("popart", ""),
        "what did Andy Warhol say about 15 minutes of fame": ("quote", ""),
        "fifteen minutes of fame": ("quote", ""),
        "did Warhol really say that?": ("quote", ""),
        "When is Andy Warhol's birthday?": ("birthday", ""),
        "Give me my 15 minutes of fame!": ("famous", "you"),
        "make me famous": ("famous", "you"),
        "make me a star": ("famous", "you"),
        "make the rain gauge famous": ("famous", "rain"),
        "give the greenhouse its 15 minutes": ("famous", "greenhouse"),
        "make Tiny famous": ("famous", "tiny"),
        "make the word clock famous": ("famous", "wordclock"),
        "make yourself famous": ("famous", "chatty"),
        "paint yourself like Warhol": ("portrait", ""),
        "do a pop art portrait": ("portrait", ""),
        "that's enough fame": ("enough", ""),
        "end the spotlight": ("enough", ""),
    }
    for said, want in cases.items():
        assert ask(said) == want, (said, ask(said))
    for said in ("what time is it", "make dinner", "make it famous", "is the greenhouse famous",
                 "set a timer for 15 minutes", "tell me about Pluto", "play some pop music"):
        assert ask(said) is None, said


def test_the_quote_is_told_honestly():
    every = " ".join(warhol.QUOTE_LINES) + warhol.birthday_line("rain")[0]
    for line in warhol.QUOTE_LINES:
        assert "1968" in line and "Stockholm" in line
        assert "nobody's" in line or "mystery" in line      # its authorship is disputed
    assert "Or so the story goes" in every
    assert "world-famous for 15 minutes" in every
    facts = " ".join(warhol.FACTS)
    assert "August 6th, 1928" in facts and "Pittsburgh" in facts and "32" in facts
    assert "1928" in warhol.BIRTHDAY_LINE


def test_face_messages_and_replies():
    assert warhol.face_message("famous", "you") == "pop:900:YOU"
    assert warhol.face_message("famous", "rain") == "pop:900:RAIN GAUGE"
    assert warhol.face_message("portrait") == "pop:60"
    assert warhol.face_message("enough") == "pop:off"
    assert warhol.face_message("quote") is None
    text, mood = warhol.reply_for("famous", "tiny")
    assert "Tiny" in text and mood == "tiny_talk"
    assert "rain gauge" in warhol.reply_for("famous", "rain")[0]
    assert "That's today!" in warhol.reply_for("birthday", now=_at(8, 6))[0]
    assert "That's today!" not in warhol.reply_for("birthday", now=_at(8, 7))[0]
    assert "born on this day" in warhol.reply_for("fact", now=_at(8, 6))[0]
    rng = random.Random(2)
    seen = [warhol.reply_for("fact", rng=rng)[0] for _ in range(6)]
    assert all(a != b for a, b in zip(seen, seen[1:]))
    # the door and quiet panel: words only, fame is handed out in person
    assert "1968" in warhol.answer("Did Andy Warhol really say 15 minutes of fame?")
    assert "out loud" in warhol.answer("make me famous")


def _day(now, home=lambda: None, online=lambda: ["rain", "greenhouse"]):
    notes, sent = [], []
    state = Path(tempfile.mkdtemp()) / "warhol.json"
    d = warhol.WarholDay(online=online, home=home, notice=notes.append, send=sent.append,
                         clock=lambda: now, start=lambda: 660, state_file=state, rng=random.Random(4))
    return d, notes, sent, state


def test_birthday_once_in_the_daytime():
    d, notes, sent, state = _day(_at(8, 6, 12))
    text, mood = d.due("sleep")
    assert text.startswith("Happy birthday, Andy Warhol!") and "Or so the story goes" in text
    assert notes and "15 minutes" in notes[0]
    assert sent and sent[0].startswith("pop:900:")
    assert sent[0].split(":")[2] in ("RAIN GAUGE", "GREENHOUSE", "TINY")
    assert d.due("sleep") is None                                   # once
    again = warhol.WarholDay(notice=notes.append, send=sent.append, clock=lambda: _at(8, 6, 13),
                             start=lambda: 660, state_file=state)
    assert again.due("sleep") is None                               # remembered across a restart
    d, notes, sent, _ = _day(_at(8, 6, 12))
    assert d.due("active") is None                                  # only while she's free
    d, notes, sent, _ = _day(_at(8, 6, 9))
    assert d.due("sleep") is None and not notes                     # before the window
    d, notes, sent, _ = _day(_at(8, 6, 21))
    assert d.due("sleep") is None                                   # after it
    d, notes, sent, _ = _day(_at(8, 7, 12))
    assert d.due("sleep") is None                                   # not his birthday
    d, notes, sent, _ = _day(_at(8, 6, 12), home=lambda: False)
    assert d.due("sleep") is None and notes and sent                # nobody home: the screen only


def test_star_is_someone_online():
    rng = random.Random(1)
    picks = {warhol.pick_star(["rain", "chatty", "phone"], rng) for _ in range(60)}
    assert picks <= {"rain", "tiny"} and "rain" in picks
    assert warhol.pick_star([], rng) == "tiny"


def test_pop_message_parsing():
    assert pop_art.parse_face_message("900:Rain gauge!", now=T) == (T + 900, "RAIN GAUGE!")
    assert pop_art.parse_face_message("60", now=T) == (T + 60, "")
    assert pop_art.parse_face_message("99999:X", now=T)[0] == T + pop_art.MAX_SECONDS
    assert pop_art.parse_face_message("off", now=T) == (0.0, "")
    assert pop_art.parse_face_message("banana", now=T) is None
    assert pop_art.parse_face_message("nan", now=T) is None
    assert len(pop_art.parse_face_message("10:" + "A" * 40, now=T)[1]) <= 14


class _Rec:
    """Just enough canvas to draw a frame and see what was written."""
    def __init__(self):
        self.texts, self.calls = [], 0

    def __getattr__(self, name):
        def draw(*a, **k):
            self.calls += 1
        return draw

    def text(self, txt, pos, size, color):
        self.texts.append(txt)

    def measure(self, txt, size):
        return len(txt) * size * 0.5


def _face():
    face = FaceModel(800, 480, rng=random.Random(1))
    face.last_activity = T
    return face


def test_face_shows_the_marquee_and_then_lets_go():
    face = _face()
    face.set_pop("900:RAIN GAUGE", now=T)
    assert face.pop_on(T + 1)
    c = _Rec()
    face.draw(c, T + 60)
    assert "RAIN GAUGE" in c.texts and "FAMOUS FOR 15 MINUTES" in c.texts
    assert "14:00 to go" in c.texts
    c = _Rec()
    face.draw(c, T + 896)
    assert "THAT'S 15 MINUTES!" in c.texts
    assert not face.pop_on(T + 901)
    face.set_pop("60", now=T)
    c = _Rec()
    face.draw(c, T + 5)
    assert "FAMOUS FOR 15 MINUTES" not in c.texts and c.calls > 40     # four prints, no marquee
    face.set_pop("off", now=T + 6)
    assert not face.pop_on(T + 7)


def test_red_alert_wins_and_nothing_new_starts():
    face = _face()
    face.set_pop("900:YOU", now=T)
    face.set_red_alert(f"{T + 600}::Tornado Warning", now=T + 1)
    assert not face.pop_on(T + 2)
    face = _face()
    face.set_pop("900:YOU", now=T)
    face.update(0.1, T + 400)
    assert face.doodle is None and face.game is None and face.ponder is None


def test_wiring():
    src = Path(SRC, "chatty_voice_node.py").read_text()
    assert 'announcements.Announcer("warhol", "Warhol day", warhol_day.due)' in src
    assert src.index("warhol_ask = warhol.asked(prompt)") < src.index("piano_ask = piano.asked(prompt)")
    face_src = Path(SRC, "chatty_face.py").read_text()
    assert 'key == "pop"' in face_src and "face.set_pop(value)" in face_src
    import local_skills
    assert "1968" in local_skills.handle("Did Andy Warhol really say everyone gets 15 minutes of fame?")
    assert "Pittsburgh" in local_skills.handle("When was Andy Warhol born?")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
