"""Joseph Marie Jacquard: his day (July 7), honest lines, the loom weaving on her face, wiring."""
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
import jacquard  # noqa: E402
import loom_art  # noqa: E402
import pioneers  # noqa: E402
import words  # noqa: E402
from face_model import FaceModel  # noqa: E402

SRC = os.path.join(os.path.dirname(__file__), "..", "src")
T = 1_000_000.0


def _at(month, day, hour=12, minute=0, year=2027):
    return time.mktime((year, month, day, hour, minute, 0, 0, 0, -1))


def ask(said):
    return jacquard.asked(words.normalize(said))


def test_what_you_might_say():
    cases = {
        "Who was Joseph Marie Jacquard?": "jacquard",
        "Tell me about Jacquard": "jacquard",
        "tell me more about this: who was joseph marie jacquard": "jacquard",
        "Who was Jack Card?": "jacquard",
        "Weave something": "show",
        "Weave me some flowers": "show",
        "Can you weave?": "show",
        "Run the Jacquard loom": "show",
        "Show me the loom": "show",
        "Stop weaving": "stop",
        "Stop the loom": "stop",
        "What is a Jacquard loom?": "loom",
        "How does the Jacquard loom work?": "loom",
        "What is a draw boy?": "drawboy",
        "Who invented punch cards?": "before",
        "Who invented the loom?": "before",
        "Was Jacquard the first?": "before",
        "Who was Vaucanson?": "before",
        "Who was Basile Bouchon?": "before",
        "What did Ada Lovelace say about the Jacquard loom?": "ada",
        "Weaves algebraic patterns": "ada",
        "Tell me about Jacquard's silk portrait": "portrait",
        "Did Babbage have a portrait of Jacquard?": "portrait",
        "Was the Jacquard loom a computer?": "computer",
        "Did Jacquard invent the computer?": "computer",
        "What does the loom have to do with computers?": "computer",
        "Did the weavers hate the Jacquard loom?": "weavers",
        "What did Napoleon do for Jacquard?": "napoleon",
        "When was Jacquard born?": "birthday",
        "When is Jacquard's birthday?": "birthday",
        "What is jacquard fabric?": "fabric",
    }
    for said, want in cases.items():
        assert ask(said) == want, (said, ask(said))
    for said in ("what time is it", "i am weaving a basket", "what is weaving", "who was ada lovelace",
                 "who was alan turing", "what is a punch card", "stop the machine", "stop the engine",
                 "jack and jill", "i saw a falcon", "play the piano", "who invented the computer",
                 "weather for tomorrow", "run the numbers"):
        assert ask(said) is None, said
    # Ada's, Babbage's, Turing's and Hollerith's own questions stay theirs
    assert engines.asked(words.normalize("who was charles babbage")) == "babbage"
    assert pioneers.asked(words.normalize("what is a punch card")) == "tabulator"


def test_honest_history():
    every = " ".join(jacquard.FACTS)
    assert "July 7th, 1752" in every and "Lyon" in every and "August 7th, 1834" in every
    b = jacquard.BEFORE_LINE
    assert "Bouchon" in b and "1725" in b and "Falcon" in b and "1728" in b and "Vaucanson" in b and "1804" in b
    assert "weaves algebraical patterns just as the Jacquard loom weaves flowers and leaves" in jacquard.ADA_LINE
    assert "1843" in jacquard.ADA_LINE
    p = jacquard.PORTRAIT_LINE
    assert "24,000" in p and "1839" in p and "Carquillat" in p and "Wellington" in p
    assert jacquard.COMPUTER_LINE.startswith("Honestly, the Jacquard loom wasn't a computer")
    assert "The stories say" in jacquard.WEAVERS_LINE and "can't promise" in jacquard.WEAVERS_LINE
    assert "3,000 francs" in jacquard.NAPOLEON_LINE and "1805" in jacquard.NAPOLEON_LINE
    day = jacquard.DAY[0]
    assert day.startswith("Happy birthday, Joseph Marie Jacquard!") and "Bouchon" in day and "flowers and leaves" in day


def test_replies_and_face_messages():
    assert jacquard.face_message("show") == "engine:120:jacquard"
    assert jacquard.face_message("loom") == "engine:120:jacquard"
    assert jacquard.face_message("ada") == "engine:120:jacquard"
    assert jacquard.face_message("stop") == "engine:off"
    assert jacquard.face_message("weavers") is None and jacquard.face_message("jacquard") is None
    assert "That's today!" in jacquard.reply_for("birthday", now=_at(7, 7))[0]
    assert "That's today!" not in jacquard.reply_for("birthday", now=_at(7, 8))[0]
    assert "happy birthday" in jacquard.reply_for("jacquard", now=_at(7, 7))[0].lower()
    rng = random.Random(3)
    seen = [jacquard.reply_for("jacquard", rng=rng)[0] for _ in range(8)]
    assert all(a != b for a, b in zip(seen, seen[1:]))
    assert "Watch" not in jacquard.answer("What is a Jacquard loom?")
    assert "I'll weave" not in jacquard.answer("What did Ada Lovelace say about the Jacquard loom?")
    assert "out loud" in jacquard.answer("weave something")


def _day(now, home=lambda: None):
    notes, sent = [], []
    state = Path(tempfile.mkdtemp()) / "jacquard.json"
    d = jacquard.JacquardDay(home=home, notice=notes.append, send=sent.append, clock=lambda: now,
                             start=lambda: 600, state_file=state)
    return d, notes, sent, state


def test_his_day_once_in_the_daytime():
    d, notes, sent, state = _day(_at(7, 7, 12))
    text, mood = d.due("sleep")
    assert text.startswith("Happy birthday, Joseph Marie Jacquard!") and notes and sent == ["engine:120:jacquard"]
    assert d.due("sleep") is None                                    # once
    again = jacquard.JacquardDay(notice=notes.append, send=sent.append, clock=lambda: _at(7, 7, 14),
                                 start=lambda: 600, state_file=state)
    assert again.due("sleep") is None                                # remembered across a restart
    d, notes, sent, _ = _day(_at(7, 7, 12, year=2028))
    assert d.due("sleep")                                            # and again next year
    d, notes, sent, _ = _day(_at(7, 8, 12))
    assert d.due("sleep") is None and not notes                      # not the day after
    d, notes, sent, _ = _day(_at(7, 7, 12))
    assert d.due("active") is None                                   # only while she's free
    d, notes, sent, _ = _day(_at(7, 7, 8))
    assert d.due("sleep") is None and not notes                      # before the window
    d, notes, sent, _ = _day(_at(7, 7, 21))
    assert d.due("sleep") is None                                    # after it
    d, notes, sent, _ = _day(_at(7, 7, 12), home=lambda: False)
    assert d.due("sleep") is None and notes and sent                 # nobody home: the screen only


def test_never_at_night():
    import quiet_hours
    old = quiet_hours.is_night
    quiet_hours.is_night = lambda now=None: True
    try:
        d, notes, sent, _ = _day(_at(7, 7, 12))
        assert d.due("sleep") is None and not notes and not sent
    finally:
        quiet_hours.is_night = old


def test_the_cloth_is_what_the_cards_say():
    for name, design in loom_art.DESIGNS:
        assert len(design) == loom_art.ROWS and all(len(r) == loom_art.THREADS for r in design), name
        assert all(set(r) <= {"#", "."} for r in design), name
        woven = loom_art.cloth(design, loom_art.ROWS)
        assert woven == [[ch == "#" for ch in r] for r in design], name     # every card, one row
        assert loom_art.card(design, 0) == woven[-1]                         # woven from the weaver's side up
        assert loom_art.cloth(design, 0) == [None] * loom_art.ROWS
    d, k, phase, woven, finale = loom_state = loom_art.loom_state(loom_art.PICK_SECONDS * 5 + 0.5)
    assert (d, k, woven, finale) == (0, 5, 5, False)
    assert loom_art.loom_state(loom_art.PICK_SECONDS * 5 + 0.9)[3] == 6    # the batten beat it in
    assert loom_art.loom_state(loom_art.DESIGN_SECONDS - 1)[4] is True     # the finale
    assert loom_art.loom_state(loom_art.DESIGN_SECONDS + 0.2)[0] == 1      # then her portrait
    assert loom_art.loom_state(loom_art.CYCLE + 0.2)[:2] == (0, 0)         # and around again
    runs = loom_art._runs([True, True, False, True])
    assert runs == [(0, 2, True), (2, 1, False), (3, 1, True)]


def test_engine_message_knows_the_loom():
    assert engine_art.parse_face_message("120:jacquard", now=T) == (T + 120, "jacquard")
    assert engine_art.parse_face_message("60:Jacquard", now=T) == (T + 60, "jacquard")
    assert engine_art.parse_face_message("60:spinning-jenny", now=T) is None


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


def test_face_weaves():
    face = _face()
    face.set_engine("120:jacquard", now=T)
    assert face.engine_on(T + 1)
    for t in (0.1, 0.5, 0.8, 0.95, 40, 80):
        c = _Rec()
        face.draw(c, T + t)
    assert "THE JACQUARD LOOM" in c.texts and "Weaving on Jacquard's loom" in c.texts
    face.set_red_alert(f"{T + 600}::Tornado Warning", now=T + 5)
    assert not face.engine_on(T + 6)                                 # Red Alert wins, as always
    face = _face()
    face.set_fireside("20", now=T)
    face.set_engine("120:jacquard", now=T + 1)
    assert not face.engine_on(T + 2)


def test_wiring():
    src = Path(SRC, "chatty_voice_node.py").read_text()
    assert 'announcements.Announcer("jacquard", "Jacquard day", jacquard_day.due)' in src
    assert src.index("jacquard_ask = jacquard.asked(prompt)") < src.index("engines_ask = engines.asked(prompt)") \
        < src.index("pioneers_ask = pioneers.asked(prompt)") < src.index("piano_ask = piano.asked(prompt)")
    import local_skills
    assert "1752" in local_skills.handle("When was Jacquard born?")
    assert "flowers and leaves" in local_skills.handle("What did Ada Lovelace say about the Jacquard loom?")
    assert "Bouchon" in local_skills.handle("Who invented punch cards?")
    assert "tabulator" in local_skills.handle("What is a punch card?").lower() or \
        "Hollerith" in local_skills.handle("What is a punch card?")
    import whisper_stt
    assert "Jacquard" in whisper_stt.DEFAULT_PROMPT


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
