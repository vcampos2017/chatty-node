"""Pluto: the "Well, actually..." Easter egg, Pluto's days in February, and the wiring."""
import os
import random
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("CHATTY_NIGHT_MODE", "0")
import pluto  # noqa: E402
import words  # noqa: E402

SRC = os.path.join(os.path.dirname(__file__), "..", "src")


def _at(month, day, hour=12, minute=0, year=2027):
    return time.mktime((year, month, day, hour, minute, 0, 0, 0, -1))


def ask(said):
    return pluto.asked(words.normalize(said))


def test_claims_get_well_actually():
    for said in ("Pluto is a planet!", "pluto is still a planet", "Pluto should be a planet",
                 "Pluto will always be a planet", "bring back Pluto", "justice for Pluto",
                 "Pluto was robbed", "poor Pluto", "Pluto's a planet"):
        assert ask(said) == "claim", said
    text, mood = pluto.reply_for("claim", now=_at(6, 1))
    assert text.startswith("Well, actually") and mood == "actually_talk"
    assert "dwarf planet" in text


def test_questions_and_agreeing():
    for said in ("Is Pluto a planet?", "why isn't Pluto a planet", "what happened to Pluto",
                 "when did Pluto stop being a planet", "is pluto still a planet",
                 "why is Pluto not a planet anymore"):
        assert ask(said) == "why", said
    for said in ("Pluto is not a planet", "Pluto isn't a planet", "pluto is a dwarf planet",
                 "pluto was demoted"):
        assert ask(said) == "agree", said
    assert pluto.reply_for("agree", now=_at(6, 1))[1] == "speaking"
    assert ask("how many planets are there") == "planets"
    assert "Eight" in pluto.reply_for("planets")[0]
    assert ask("tell me more about this pluto is a planet") == "fact"
    assert ask("tell me a fun fact about Pluto") == "fact"


def test_other_plutos_and_other_talk_left_alone():
    for said in ("is Pluto a dog", "what's on Pluto TV", "Mickey and Pluto",
                 "what time is it", "tell me about Mars", "is Mars a planet"):
        assert ask(said) is None, said


def test_facts_are_the_true_ones():
    every = " ".join(pluto.CLAIM_LINES + pluto.WHY_LINES + pluto.AGREE_LINES + pluto.FACTS
                     + pluto.TOMBAUGH_LINES + [d[0] for d in pluto.DAYS.values()])
    assert "2006" in every and "1930" in every and "1906" in every
    assert "February 18th, 1930" in every and "February 4th, 1906" in every
    assert "Eris" in every and "Kuiper belt" in every
    assert "still call it a planet" in every     # honest: not settled for everyone
    for banned in ("Tyson", "deGrasse", "Neil"):
        assert banned not in every
        assert banned not in Path(SRC, "pluto.py").read_text()


def test_no_same_line_twice_in_a_row():
    rng = random.Random(3)
    seen = [pluto.reply_for("why", now=_at(6, 1), rng=rng)[0] for _ in range(6)]
    assert all(a != b for a, b in zip(seen, seen[1:]))


def test_day_notes_in_answers():
    assert "1930" in pluto.reply_for("why", now=_at(2, 18))[0].split(".")[-2] + "."
    assert "Tombaugh" in pluto.reply_for("fact", now=_at(2, 4))[0]
    assert "this very day" in pluto.reply_for("why", now=_at(8, 24))[0]
    assert ask("who was Clyde Tombaugh") == "tombaugh"
    assert ask("who discovered Pluto") == "tombaugh"
    assert "birthday" in pluto.reply_for("tombaugh", now=_at(2, 4))[0]


def _day(now, home=lambda: None):
    notes = []
    state = Path(tempfile.mkdtemp()) / "pluto.json"
    d = pluto.PlutoDay(home=home, notice=notes.append, clock=lambda: now, start=lambda: 600,
                       state_file=state)
    return d, notes, state


def test_pluto_days_said_once_in_the_daytime():
    d, notes, state = _day(_at(2, 18, 11))
    text, mood = d.due("sleep")
    assert "discovery day" in text and mood == "actually_talk"
    assert notes and "1930" in notes[0]
    assert d.due("sleep") is None                       # once
    again = pluto.PlutoDay(notice=notes.append, clock=lambda: _at(2, 18, 12), start=lambda: 600,
                           state_file=state)
    assert again.due("sleep") is None                   # remembered across a restart
    d, notes, _ = _day(_at(2, 4, 11))
    text, mood = d.due("sleep")
    assert "Happy birthday, Clyde Tombaugh" in text and "1906" in text
    d, notes, _ = _day(_at(2, 4, 11))
    assert d.due("active") is None                      # only while she's free
    d, notes, _ = _day(_at(2, 4, 8))
    assert d.due("sleep") is None and not notes         # before the window
    d, notes, _ = _day(_at(2, 4, 21))
    assert d.due("sleep") is None                       # after it
    d, notes, _ = _day(_at(3, 1, 11))
    assert d.due("sleep") is None                       # an ordinary day
    d, notes, _ = _day(_at(2, 18, 11), home=lambda: False)
    assert d.due("sleep") is None and notes             # nobody home: the notice only


def test_wiring():
    src = Path(SRC, "chatty_voice_node.py").read_text()
    assert 'announcements.Announcer("pluto", "Pluto day", pluto_day.due)' in src
    assert src.index("pluto_ask = pluto.asked(prompt)") < src.index("piano_ask = piano.asked(prompt)")
    assert 'face.state("actually")' in src[src.index("def pluto_command"):]
    import local_skills
    assert local_skills.handle("Pluto is a planet!").startswith("Well, actually")
    assert local_skills.handle("why isn't Pluto a planet?").startswith("Well, actually")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
