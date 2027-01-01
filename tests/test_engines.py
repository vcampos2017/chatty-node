"""Ada Lovelace and Charles Babbage: their days, honest lines, the engines on her face, wiring."""
import os
import random
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("CHATTY_NIGHT_MODE", "0")
os.environ["CHATTY_CURIOSITY"] = "0"
os.environ["CHATTY_GAMES"] = "0"
os.environ["CHATTY_DOODLES"] = "0"
import engine_art  # noqa: E402
import engines  # noqa: E402
import words  # noqa: E402
from face_model import FaceModel  # noqa: E402

SRC = os.path.join(os.path.dirname(__file__), "..", "src")
T = 1_000_000.0


def _at(month, day, hour=12, minute=0, year=2027):
    return time.mktime((year, month, day, hour, minute, 0, 0, 0, -1))


def ask(said):
    return engines.asked(words.normalize(said))


def test_what_you_might_say():
    cases = {
        "Who was Ada Lovelace?": "ada",
        "Tell me about Lady Lovelace": "ada",
        "tell me more about this: who was ada lovelace": "ada",
        "Who was Charles Babbage?": "babbage",
        "What is the Analytical Engine?": "analytical",
        "What's the Difference Engine?": "difference",
        "Was the Analytical Engine ever built?": "built",
        "What was the first computer program?": "first",
        "Was Ada Lovelace the first programmer?": "first",
        "What is a Bernoulli number?": "bernoulli",
        "What is Lady Lovelace's objection?": "objection",
        "Can a machine originate anything?": "objection",
        "When is Ada Lovelace Day?": "adaday",
        "When was Ada Lovelace born?": "adabirthday",
        "When is Charles Babbage's birthday?": "babbagebirthday",
        "Run Ada's program": "show_ada",
        "Show me the Analytical Engine": "show_ada",
        "Run Note G": "show_ada",
        "Compute Bernoulli numbers": "show_ada",
        "Crank the Difference Engine": "show_babbage",
        "Show me Babbage's engine": "show_babbage",
        "Turn the crank": "show_babbage",
        "Stop the engine": "stop",
    }
    for said, want in cases.items():
        assert ask(said) == want, (said, ask(said))
    for said in ("what time is it", "can computers think", "who was the first president",
                 "start the car engine", "tell me about Pluto", "ada", "play some music",
                 "what is a number", "run the numbers"):
        assert ask(said) is None, said


def test_dates():
    assert engines.day_kind(_at(12, 10)) == "adabirthday"
    assert engines.day_kind(_at(12, 26)) == "babbagebirthday"
    # Ada Lovelace Day: the second Tuesday of October (Oct 14 2025, Oct 13 2026, Oct 12 2027)
    assert engines.day_kind(_at(10, 14, year=2025)) == "adaday"
    assert engines.day_kind(_at(10, 13, year=2026)) == "adaday"
    assert engines.day_kind(_at(10, 12, year=2027)) == "adaday"
    assert engines.day_kind(_at(10, 5, year=2027)) is None      # the first Tuesday
    assert engines.day_kind(_at(10, 19, year=2027)) is None     # the third
    assert engines.day_kind(_at(12, 11)) is None


def test_honest_history():
    assert "1815" in engines.ADA_BIRTHDAY_LINE and "December 10th" in engines.ADA_BIRTHDAY_LINE
    assert "1791" in engines.BABBAGE_BIRTHDAY_LINE and "December 26th" in engines.BABBAGE_BIRTHDAY_LINE
    assert "second Tuesday of October" in engines.ADA_DAY_LINE and "2009" in engines.ADA_DAY_LINE
    first = engines.FIRST_LINE
    assert "debated" in first and "never published" in first and "wrong way round" in first
    assert "never built" in engines.ANALYTICAL_LINE and "never built" in engines.BUILT_LINE
    assert "1991" in engines.BUILT_LINE
    assert "B8" in engines.BERNOULLI_LINE and "B7" in engines.BERNOULLI_LINE
    every = " ".join(engines.ADA_FACTS + engines.BABBAGE_FACTS + [w for w, _ in engines.DAYS.values()])
    assert "first computer program" not in every.replace("first published computer program", "")
    assert "The story goes" in every                  # "by steam" is a story, told as one


def test_replies_and_face_messages():
    assert engines.face_message("show_ada") == "engine:120:ada"
    assert engines.face_message("difference") == "engine:120:babbage"
    assert engines.face_message("stop") == "engine:off"
    assert engines.face_message("ada") is None
    assert "That's today!" in engines.reply_for("adabirthday", now=_at(12, 10))[0]
    assert "That's today!" not in engines.reply_for("adabirthday", now=_at(12, 11))[0]
    assert "born on this day in 1791" in engines.reply_for("babbage", now=_at(12, 26))[0]
    assert engines.reply_for("objection")[1] == "actually_talk"
    rng = random.Random(2)
    seen = [engines.reply_for("ada", rng=rng)[0] for _ in range(8)]
    assert all(a != b for a, b in zip(seen, seen[1:]))
    # the door and quiet panel: words only, no "watch" promises
    assert "Watch" not in engines.answer("What is the Difference Engine?")
    assert "out loud" in engines.answer("run Ada's program")


def _day(now, home=lambda: None):
    notes, sent = [], []
    state = Path(tempfile.mkdtemp()) / "engines.json"
    d = engines.EngineDay(home=home, notice=notes.append, send=sent.append, clock=lambda: now,
                          start=lambda: 600, state_file=state)
    return d, notes, sent, state


def test_their_days_once_in_the_daytime():
    d, notes, sent, state = _day(_at(12, 10, 12))
    text, mood = d.due("sleep")
    assert text.startswith("Happy birthday, Ada Lovelace!") and "never built" in text
    assert notes and sent == ["engine:120:ada"]
    assert d.due("sleep") is None                                    # once
    again = engines.EngineDay(notice=notes.append, send=sent.append, clock=lambda: _at(12, 10, 14),
                              start=lambda: 600, state_file=state)
    assert again.due("sleep") is None                                # remembered across a restart
    d, notes, sent, _ = _day(_at(12, 26, 11))
    text, _ = d.due("sleep")
    assert "Charles Babbage" in text and sent == ["engine:120:babbage"]
    d, notes, sent, _ = _day(_at(10, 12, 15))
    assert d.due("sleep")[0].startswith("Happy Ada Lovelace Day!")
    d, notes, sent, _ = _day(_at(12, 10, 12))
    assert d.due("active") is None                                   # only while she's free
    d, notes, sent, _ = _day(_at(12, 10, 8))
    assert d.due("sleep") is None and not notes                      # before the window
    d, notes, sent, _ = _day(_at(12, 10, 21))
    assert d.due("sleep") is None                                    # after it
    d, notes, sent, _ = _day(_at(12, 10, 12), home=lambda: False)
    assert d.due("sleep") is None and notes and sent                 # nobody home: the screen only


def test_the_program_really_works_out_bernoulli_numbers():
    results = {op["write"]: op["value"] for op in engine_art.PROGRAM if op.get("prints")}
    assert results == {"B2": Fraction(1, 6), "B4": Fraction(-1, 30), "B6": Fraction(1, 42), "B8": Fraction(-1, 30)}
    _, _, store, printed = engine_art.ada_state(len(engine_art.PROGRAM) * engine_art.OP_SECONDS + 1)
    assert printed == ["B2 = 1/6", "B4 = -1/30", "B6 = 1/42", "B8 = -1/30"] and store["B8"] == Fraction(-1, 30)
    idx, phase, store, printed = engine_art.ada_state(0.1)
    assert idx == 0 and printed == [] and "B2" not in store


def test_the_difference_engine_adds_up():
    assert [engine_art.poly(n) for n in range(5)] == [41, 43, 47, 53, 61]
    assert all(engine_art.is_prime(engine_art.poly(n)) for n in range(40))
    assert engine_art.poly(40) == 1681 == 41 * 41 and not engine_art.is_prime(1681)
    i, phase, table, d1, d2 = engine_art.babbage_state(engine_art.STEP_SECONDS * 3 + 0.01)
    assert (i, table, d1, d2) == (3, engine_art.poly(3), 8, 2)
    i, phase, table, d1, d2 = engine_art.babbage_state(engine_art.STEP_SECONDS * 3.95)
    assert table == engine_art.poly(4) and d1 == engine_art.poly(5) - engine_art.poly(4)


def test_engine_message_parsing():
    assert engine_art.parse_face_message("120:ada", now=T) == (T + 120, "ada")
    assert engine_art.parse_face_message("60:Babbage", now=T) == (T + 60, "babbage")
    assert engine_art.parse_face_message("99999:ada", now=T)[0] == T + engine_art.MAX_SECONDS
    assert engine_art.parse_face_message("off", now=T) == (0.0, "")
    assert engine_art.parse_face_message("60:steam", now=T) is None
    assert engine_art.parse_face_message("nan:ada", now=T) is None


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


def test_face_runs_the_engine_and_then_lets_go():
    face = _face()
    face.set_engine("120:ada", now=T)
    assert face.engine_on(T + 1)
    c = _Rec()
    face.draw(c, T + 1)
    assert "THE ANALYTICAL ENGINE" in c.texts and "THE STORE" in c.texts and "Running Ada's Note G" in c.texts
    c = _Rec()
    face.draw(c, T + len(engine_art.PROGRAM) * engine_art.OP_SECONDS + 2)
    assert "B8 = -1/30" in c.texts
    assert not face.engine_on(T + 121)
    face.set_engine("120:babbage", now=T)
    c = _Rec()
    face.draw(c, T + 5)
    assert "THE DIFFERENCE ENGINE" in c.texts and "Turning Babbage's crank" in c.texts
    face.set_engine("off", now=T + 6)
    assert not face.engine_on(T + 7)


def test_red_alert_and_the_fireside_win():
    face = _face()
    face.set_engine("120:ada", now=T)
    face.set_red_alert(f"{T + 600}::Tornado Warning", now=T + 1)
    assert not face.engine_on(T + 2)
    face = _face()
    face.set_fireside("20", now=T)
    face.set_engine("120:babbage", now=T + 1)
    assert not face.engine_on(T + 2)          # Dec 26 by the fire: the fire stays
    face = _face()
    face.set_engine("120:ada", now=T)
    face.update(0.1, T + 100)
    assert face.doodle is None and face.game is None and face.ponder is None


def test_wiring():
    src = Path(SRC, "chatty_voice_node.py").read_text()
    assert 'announcements.Announcer("engines", "Ada and Babbage day", engine_day.due)' in src
    assert src.index("engines_ask = engines.asked(prompt)") < src.index("piano_ask = piano.asked(prompt)")
    face_src = Path(SRC, "chatty_face.py").read_text()
    assert 'key == "engine"' in face_src and "face.set_engine(value)" in face_src
    import local_skills
    assert "1791" in local_skills.handle("When was Charles Babbage born?")
    assert "debated" in local_skills.handle("What was the first computer program?")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
