"""Alan Turing and Herman Hollerith: their days (the leap day too), honest lines, the machines on her face, wiring."""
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
import engine_art  # noqa: E402
import engines  # noqa: E402
import pioneer_art  # noqa: E402
import pioneers  # noqa: E402
import words  # noqa: E402
from face_model import FaceModel  # noqa: E402

SRC = os.path.join(os.path.dirname(__file__), "..", "src")
T = 1_000_000.0


def _at(month, day, hour=12, minute=0, year=2027):
    return time.mktime((year, month, day, hour, minute, 0, 0, 0, -1))


def ask(said):
    return pioneers.asked(words.normalize(said))


def test_what_you_might_say():
    cases = {
        "Who was Alan Turing?": "turing",
        "Tell me about Turing": "turing",
        "tell me more about this: who was alan turing": "turing",
        "Who was Alan Touring?": "turing",
        "Who was Herman Hollerith?": "hollerith",
        "Who was Herman Hollanth?": "hollerith",
        "Tell me about Hollerith": "hollerith",
        "What is a Turing machine?": "machine",
        "What's the Turing test?": "test",
        "What is the imitation game?": "test",
        "Can machines think?": "test",
        "What was the bombe?": "codes",
        "How did Alan Turing break Enigma?": "codes",
        "What happened to Alan Turing?": "persecution",
        "How did Alan Turing die?": "persecution",
        "Was Turing pardoned?": "persecution",
        "What is the Turing Award?": "award",
        "What is a punch card?": "tabulator",
        "What was Hollerith's tabulator?": "tabulator",
        "How did IBM start?": "ibm",
        "Who founded IBM?": "ibm",
        "When was Alan Turing born?": "turingbirthday",
        "When is Hollerith's birthday?": "hollerithbirthday",
        "Run a Turing machine": "show_turing",
        "Show me the Turing machine": "show_turing",
        "Count in binary": "show_turing",
        "Run the tabulator": "show_hollerith",
        "Count the 1890 census": "show_hollerith",
        "Punch some cards": "show_hollerith",
        "Show me Hollerith's machine": "show_hollerith",
        "Stop the machine": "stop",
        "Stop the tabulator": "stop",
    }
    for said, want in cases.items():
        assert ask(said) == want, (said, ask(said))
    for said in ("what time is it", "can you think", "who was the first president", "start the washing",
                 "tell me about Pluto", "turn on the machine learning", "what is a number", "run the numbers",
                 "i am touring europe", "who was ada lovelace", "stop the engine", "holler at me"):
        assert ask(said) is None, said
    # and Ada and Babbage's questions stay theirs
    assert engines.asked(words.normalize("who was alan turing")) is None
    assert engines.asked(words.normalize("what is lady lovelaces objection")) == "objection"


def test_dates_and_the_leap_day():
    assert pioneers.day_kind(_at(6, 23)) == "turingbirthday"
    assert pioneers.day_kind(_at(6, 22)) is None
    assert pioneers.day_kind(_at(2, 28, year=2027)) == "hollerithbirthday"      # no Feb 29 in 2027
    assert pioneers.day_kind(_at(2, 29, year=2028)) == "hollerithbirthday"
    assert pioneers.day_kind(_at(2, 28, year=2028)) is None                     # 2028 has the real one
    assert pioneers.day_kind(_at(3, 1, year=2027)) is None
    # Feb 29ths after 1860: 1864 ... 2024 is 41 leap years, but 1900 wasn't one
    assert pioneers.leap_birthdays(2027) == 40 and pioneers.leap_birthdays(2028) == 41
    assert "40 times" in pioneers.hollerith_birthday_line(_at(5, 1, year=2027))


def test_honest_and_kind_history():
    assert "June 23rd, 1912" in pioneers.TURING_BIRTHDAY_LINE
    assert "February 29th, 1860" in pioneers.hollerith_birthday_line()
    p = pioneers.PERSECUTION_LINE
    assert "being gay" in p and "2009" in p and "2013" in p and "question" in p and "injustice" in p
    c = pioneers.CODES_LINE
    assert "Polish" in c and "Welchman" in c and "Victory" in c and "Christopher" in c and "team" in c
    every = " ".join(pioneers.TURING_FACTS + pioneers.HOLLERITH_FACTS)
    assert "The story goes" in every                  # the train-ticket idea is a story, told as one
    assert "62 million, 622 thousand, 250" in every and "three months" in every
    assert "six weeks" not in every
    assert "1924" in pioneers.IBM_LINE and "1911" in pioneers.IBM_LINE
    day_words = pioneers.TURING_DAY[0]
    assert day_words.startswith("Happy birthday, Alan Turing!") and "apologized" in day_words


def test_replies_and_face_messages():
    assert pioneers.face_message("show_turing") == "engine:120:turing"
    assert pioneers.face_message("tabulator") == "engine:120:hollerith"
    assert pioneers.face_message("stop") == "engine:off"
    assert pioneers.face_message("persecution") is None and pioneers.face_message("turing") is None
    assert "That's today!" in pioneers.reply_for("turingbirthday", now=_at(6, 23))[0]
    assert "That's today!" not in pioneers.reply_for("turingbirthday", now=_at(6, 24))[0]
    assert "that's today" in pioneers.reply_for("hollerithbirthday", now=_at(2, 28, year=2027))[0].lower()
    rng = random.Random(3)
    seen = [pioneers.reply_for("turing", rng=rng)[0] for _ in range(8)]
    assert all(a != b for a, b in zip(seen, seen[1:]))
    assert "Watch" not in pioneers.answer("What was Hollerith's tabulator?")
    assert "out loud" in pioneers.answer("run a turing machine")


def _day(now, home=lambda: None):
    notes, sent = [], []
    state = Path(tempfile.mkdtemp()) / "pioneers.json"
    d = pioneers.PioneerDay(home=home, notice=notes.append, send=sent.append, clock=lambda: now,
                            start=lambda: 600, state_file=state)
    return d, notes, sent, state


def test_their_days_once_in_the_daytime():
    d, notes, sent, state = _day(_at(6, 23, 12))
    text, mood = d.due("sleep")
    assert text.startswith("Happy birthday, Alan Turing!") and notes and sent == ["engine:120:turing"]
    assert d.due("sleep") is None                                    # once
    again = pioneers.PioneerDay(notice=notes.append, send=sent.append, clock=lambda: _at(6, 23, 14),
                                start=lambda: 600, state_file=state)
    assert again.due("sleep") is None                                # remembered across a restart
    d, notes, sent, _ = _day(_at(2, 28, 11, year=2027))
    text, _ = d.due("sleep")
    assert "Herman Hollerith" in text and "celebrating on the 28th" in text and sent == ["engine:120:hollerith"]
    d, notes, sent, _ = _day(_at(2, 29, 11, year=2028))
    text, _ = d.due("sleep")
    assert "real birthdays" in text and "41" in text
    d, notes, sent, _ = _day(_at(6, 23, 12))
    assert d.due("active") is None                                   # only while she's free
    d, notes, sent, _ = _day(_at(6, 23, 8))
    assert d.due("sleep") is None and not notes                      # before the window
    d, notes, sent, _ = _day(_at(6, 23, 21))
    assert d.due("sleep") is None                                    # after it
    d, notes, sent, _ = _day(_at(6, 23, 12), home=lambda: False)
    assert d.due("sleep") is None and notes and sent                 # nobody home: the screen only


def test_the_turing_machine_really_counts():
    steps = pioneer_art.TURING_STEPS
    # replay the rules by hand: every step follows the table, and the count goes 0, 1, ... 31
    for s in steps[:-1]:
        st, rd, wr, mv, nx = pioneer_art.RULES[s["rule"]]
        assert (st, rd) == (s["state"], s["read"])
    counts = sorted({s["count"] for s in steps})
    assert counts == list(range(pioneer_art.MAX_COUNT + 1))
    for s in steps:                       # each time it walks back, the tape holds the count
        if s["state"] == "BACK" and s["read"] == "_":
            assert pioneer_art.tape_value(s["tape"]) == s["count"]
    _, _, tape, _, count, finale = pioneer_art.turing_state(len(steps) * pioneer_art.TURING_STEP + 1)
    assert finale and count == 31 and pioneer_art.tape_value(tape) == 31
    s, phase, tape, head, count, finale = pioneer_art.turing_state(0.01)
    assert not finale and count == 0 and tape == {}


def test_the_tabulator_adds_up():
    cards = pioneer_art.HOLLERITH_CARDS
    assert cards == pioneer_art.make_cards()                         # the same made-up cards every time
    _, _, counts = pioneer_art.hollerith_state(pioneer_art.CARD_SECONDS * 10 + 0.01)
    assert counts["PEOPLE"] == 10 and counts["MEN"] + counts["WOMEN"] == 10
    _, _, counts = pioneer_art.hollerith_state(pioneer_art.CARD_SECONDS * 10 + pioneer_art.CARD_SECONDS * 0.5)
    assert counts["PEOPLE"] == 11                                    # the 11th card is under the pins
    for card in cards:
        assert not ("CHILDREN" in card["dials"] and "FARMERS" in card["dials"])
        assert card["drawer"] == (0 if "CHILDREN" in card["dials"] else 1 if "FARMERS" in card["dials"] else 2)


def test_engine_message_knows_the_new_machines():
    assert engine_art.parse_face_message("120:turing", now=T) == (T + 120, "turing")
    assert engine_art.parse_face_message("60:Hollerith", now=T) == (T + 60, "hollerith")
    assert engine_art.parse_face_message("60:enigma", now=T) is None


class _Rec:
    """Just enough canvas to draw a frame and see what was written."""
    def __init__(self):
        self.texts = []

    def __getattr__(self, name):
        return lambda *a, **k: None

    def text(self, txt, pos, size, color):
        self.texts.append(txt)

    def measure(self, txt, size):
        return len(txt) * size * 0.5


def _face():
    face = FaceModel(800, 480, rng=random.Random(1))
    face.last_activity = T
    return face


def test_face_runs_the_machines():
    face = _face()
    face.set_engine("120:turing", now=T)
    assert face.engine_on(T + 1)
    c = _Rec()
    face.draw(c, T + 1)
    assert "A TURING MACHINE" in c.texts and "Running a Turing machine" in c.texts
    face.set_engine("120:hollerith", now=T)
    for t in (1, 1.9, 2.5, 3.7):
        c = _Rec()
        face.draw(c, T + t)
    assert "HOLLERITH'S TABULATOR" in c.texts and "Counting the 1890 census" in c.texts
    face.set_red_alert(f"{T + 600}::Tornado Warning", now=T + 5)
    assert not face.engine_on(T + 6)                                 # Red Alert wins, as always
    face = _face()
    face.set_fireside("20", now=T)
    face.set_engine("120:turing", now=T + 1)
    assert not face.engine_on(T + 2)


def test_wiring():
    src = Path(SRC, "chatty_voice_node.py").read_text()
    assert 'announcements.Announcer("pioneers", "Turing and Hollerith day", pioneer_day.due)' in src
    assert src.index("engines_ask = engines.asked(prompt)") < src.index("pioneers_ask = pioneers.asked(prompt)") \
        < src.index("piano_ask = piano.asked(prompt)")
    import local_skills
    assert "1912" in local_skills.handle("When was Alan Turing born?")
    assert "leap day" in local_skills.handle("When is Herman Hollerith's birthday?")
    import whisper_stt
    assert "Turing" in whisper_stt.DEFAULT_PROMPT and "Hollerith" in whisper_stt.DEFAULT_PROMPT


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
