"""
Pluto: a "Well, actually..." Easter egg (2026-12-19, Vincent asked).

"Hey Chatty, Pluto is a planet!" gets her raised eyebrow, finger up, the ringed planet
drifting behind her, and a playful, accurate lesson about the 2006 vote that made Pluto
a dwarf planet. In the spirit of a showman astrophysicist on TV, in her own words: no
one's name, no one's catchphrases.

All local, no model, no cloud, so it is instant, free and always the same true facts:
  - August 24, 2006, Prague: the International Astronomical Union (IAU) said a planet
    orbits the Sun, is heavy enough for its own gravity to pull it round, and has
    cleared the neighborhood around its orbit. Pluto passes the first two, not the third:
    it shares its part of space with the icy Kuiper belt.
  - Eris (found in 2005) is about Pluto's size and a little heavier: a tenth planet, or
    a new kind of world? That question started the vote.
  - Honest: some planetary scientists still call Pluto a planet (a round world is a
    planet to them). She says so instead of pretending it's settled for everyone.

What you might say (after words.normalize, so "isn't" is "isnt"):
  "Pluto is a planet!", "Pluto should still be a planet", "bring back Pluto", "poor Pluto"
      -> the "Well, actually..." correction (actually_talk)
  "Is Pluto a planet?", "why isn't Pluto a planet?", "what happened to Pluto?",
  "when did Pluto stop being a planet?"      -> the explanation (actually_talk)
  "Pluto is a dwarf planet" / "isn't a planet" -> she agrees (speaking)
  "Tell me about Pluto", "fun fact about Pluto", "tell me more" -> a Pluto fact
  "How many planets are there?"               -> eight, plus Pluto's new family
Pluto the cartoon dog (and Pluto TV) are left alone.

  "Who was Clyde Tombaugh?" / "who discovered Pluto?"  -> the farm boy who found it

Pluto's days (Vincent asked, 2026-12-19): on February 4 (Clyde Tombaugh's birthday, 1906)
and February 18 (the day he found Pluto, 1930) she says a short line on her own, once each
year, in the daytime while she's free (CHATTY_PLUTO_TIME 10:00 + CHATTY_PLUTO_WINDOW 600
min), plus a face notice; nobody home = the notice only. Asked on those days, her Pluto
answers add a line too, and on August 24 (the 2006 vote). Kept in pluto.json.
CHATTY_PLUTO=0 turns it all off. Try: python3 src/pluto.py "pluto is a planet"
"""
from __future__ import annotations

import json
import os
import random
import re
import time
from pathlib import Path
from typing import Callable, Optional, Tuple

ENABLED = os.getenv("CHATTY_PLUTO", "1") != "0"
_TIME = os.getenv("CHATTY_PLUTO_TIME", "10:00").strip()
WINDOW = int(os.getenv("CHATTY_PLUTO_WINDOW", "600") or 600)
STATE_FILE = Path(os.getenv("CHATTY_PLUTO_STATE",
                            os.path.expanduser("~/.local/share/chatty/pluto.json")))

NOT_THIS_PLUTO = re.compile(r"\b(dog|puppy|mickey|minnie|goofy|disney|cartoon|pluto tv|tv|channel)\b")
MORE = re.compile(r"\b(tell me more|more about|another|one more|different one|fun fact|"
                  r"a fact|go on|keep going)\b")
AGREE = re.compile(r"\bpluto(s| is)? (is )?(not|isnt|aint|no longer|not really) (a |really a )?planet\b"
                   r"|\bpluto(s| is)? (is )?(just |only |really |actually )?a dwarf planet\b"
                   r"|\bpluto (was|got) (demoted|downgraded|reclassified)\b")
CLAIM = re.compile(r"\bpluto(s| is)? (is |will always be |should be |should still be |is still |"
                   r"still is |was |deserves to be |has to be |must be )+(still |always |)(a |the ninth |our ninth )?planet\b"
                   r"|\b(bring back|save|justice for|free|poor|long live|i miss|we miss|i love|"
                   r"never forget|make) pluto\b"
                   r"|\bplutos (still |always )?a planet\b"
                   r"|\bpluto (was|got) robbed\b|\bpluto (forever|rules)\b"
                   r"|\bpluto (a planet )?again\b")
QUESTION = re.compile(r"\b(is|isnt|was|wasnt) pluto (still |really |actually |not |)(a |still a )?(planet|dwarf planet)\b"
                      r"|\bwhy (is|isnt|was|wasnt|did|cant|is not) pluto\b"
                      r"|\bwhy pluto\b|\bwhat happened to pluto\b|\bpluto (stop|stopped|stops) being\b"
                      r"|\bwhen did pluto\b|\bwho (demoted|kicked out|downgraded) pluto\b"
                      r"|\bpluto (demoted|kicked out|not a planet)\b|\bwhat is pluto\b|\bwhats pluto\b"
                      r"|\bis pluto\b")
ABOUT = re.compile(r"\b(tell me about|about|fun fact|facts?|whats on|what does .* look like)\b.*\bpluto\b"
                   r"|\bpluto\b.*\b(facts?|moons?|heart|year|size|how big|how far|discovered|named)\b")
PLANETS = re.compile(r"\bhow many planets\b")
TOMBAUGH = re.compile(r"\b(clyde )?tombaugh\b|\bwho (discovered|found) pluto\b|\bwhen was pluto (discovered|found)\b")

OPENERS = [
    "Well, actually... hold on to your telescopes.",
    "Well, actually... pull up a chair, this is one of my favorite stories in the whole solar system.",
    "Well, actually... I love Pluto too, so let me tell you what really happened.",
]

CLAIM_LINES = [
    "In 2006 the International Astronomical Union met in Prague and wrote down, for the first time, "
    "what a planet is. Three tests: it goes around the Sun, it's heavy enough that its own gravity "
    "squeezes it round, and it has cleared out its neighborhood. Pluto aces the first two. But it "
    "shares its road with a whole crowd of icy worlds in the Kuiper belt. So: dwarf planet. Same "
    "Pluto, new label.",
    "Pluto didn't change one bit. We did. In 2005 astronomers found Eris, a world about Pluto's size "
    "and a little heavier. Was that a tenth planet? So in 2006 the astronomers voted on a definition, "
    "and a planet now has to clear its orbit of other stuff. Pluto lives in the crowded Kuiper belt, "
    "so it became a dwarf planet. Honestly? That's science working: new facts, better boxes.",
    "Pluto is round, it has five moons, and it even has a giant heart-shaped plain. It just doesn't "
    "rule its own lane. Its orbit is full of icy neighbors, and it even crosses Neptune's path. So "
    "since 2006 it's the most famous dwarf planet there is. Being a dwarf planet isn't a demotion. "
    "It's a promotion to team captain!",
]

AGREE_LINES = [
    "Right you are! Since 2006 Pluto has been a dwarf planet: round, and it orbits the Sun, but it "
    "hasn't cleared its neighborhood in the Kuiper belt. Still my favorite dwarf, though.",
    "Exactly. A dwarf planet, by the 2006 vote. Though fair's fair: some planetary scientists still "
    "call it a planet, because it's round. Science loves a good argument.",
]

WHY_LINES = [
    "Well, actually, Pluto is a dwarf planet now. In August 2006 astronomers agreed a planet must "
    "orbit the Sun, be round from its own gravity, and clear its neighborhood. Pluto shares its "
    "neighborhood with lots of icy Kuiper belt worlds, so it misses that last test.",
    "Well, actually, it was a vote! In 2006, after Eris turned up, about as big as Pluto, the "
    "International Astronomical Union decided a planet has to clear its orbit. Pluto hasn't, so it's "
    "a dwarf planet. Some planetary scientists still disagree, which keeps things lively.",
]

FACTS = [
    "Pluto is smaller than our own Moon: about 1,480 miles across.",
    "One year on Pluto is about 248 Earth years. It hasn't finished a single lap around the Sun "
    "since it was discovered in 1930.",
    "Pluto has five moons. The biggest, Charon, is about half Pluto's width, so the two of them "
    "swing around a point in the space between them.",
    "In July 2015 the New Horizons spacecraft flew past Pluto and found a huge heart-shaped plain, "
    "with glaciers of frozen nitrogen.",
    "Pluto was found in 1930 by Clyde Tombaugh, a young astronomer at Lowell Observatory in Arizona, "
    "by flipping between photos of the sky to see what moved.",
    "Some of Clyde Tombaugh's ashes rode along on New Horizons, so the man who found Pluto "
    "finally got to visit it in 2015.",
    "Pluto got its name from Venetia Burney, an eleven-year-old girl in England, in 1930.",
    "Pluto isn't the first world to change boxes. Ceres was called a planet for about fifty years "
    "after 1801, until astronomers found it had lots of company in the asteroid belt.",
]

PLANETS_LINE = ("Eight: Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus and Neptune. Pluto leads "
                "the dwarf planets, with Ceres, Eris, Haumea and Makemake.")

TOMBAUGH_LINES = [
    "Clyde Tombaugh! Born February 4th, 1906, in Illinois, he grew up on a Kansas farm and built his "
    "own telescopes. He mailed his drawings of Mars and Jupiter to Lowell Observatory, they hired "
    "him, and on February 18th, 1930, at just 24, he found Pluto by flipping between photos of the "
    "sky to see what moved.",
]

# Her own lines on Pluto's days (month, day): (what she says, mood, face notice)
DAYS = {
    (2, 4): ("Happy birthday, Clyde Tombaugh! He was born on this day in 1906, a farm kid from the "
             "plains who built his own telescopes and grew up to find Pluto. Every backyard stargazer "
             "should get a cupcake today.", "love_talk",
             "Happy birthday, Clyde Tombaugh (1906), who found Pluto!"),
    (2, 18): ("Well, actually... today is Pluto's discovery day! On February 18th, 1930, a 24-year-old "
              "named Clyde Tombaugh flipped between two photos of the sky and saw one tiny dot jump. "
              "That dot was Pluto. Dwarf planet now, but still a giant in my heart.", "actually_talk",
              "Pluto was found on this day in 1930!"),
}

CLOSERS = [
    "Pluto doesn't mind. It's still out there, heart and all.",
    "So wave at Pluto tonight. It won't hear you, but it's the thought that counts.",
    "And for the record, I'd still give it a gold star.",
]


def asked(prompt: str) -> Optional[str]:
    """'claim' / 'agree' / 'why' / 'fact' / 'planets', or None."""
    t = (prompt or "").lower()
    if not ENABLED:
        return None
    if PLANETS.search(t):
        return "planets"
    if TOMBAUGH.search(t):
        return "tombaugh"
    if "pluto" not in t or NOT_THIS_PLUTO.search(t):
        return None
    if MORE.search(t):
        return "fact"           # "tell me more about this: pluto is a planet", "another fun fact"
    if re.match(r"(hey )?(chatty )?(why|is|isnt|was|wasnt|when|what|whats|how|who|did|does)\b", t) \
            and QUESTION.search(t):
        return "why"            # "why is Pluto not a planet?" is a question, not agreement
    if AGREE.search(t):
        return "agree"
    if CLAIM.search(t):
        return "claim"
    if QUESTION.search(t):
        return "why"
    if ABOUT.search(t):
        return "fact"
    return None


def _day_note(now: float) -> str:
    d = time.localtime(now)
    if (d.tm_mon, d.tm_mday) == (2, 4):
        return " And happy birthday to Clyde Tombaugh, who found Pluto: he was born on this day in 1906."
    if (d.tm_mon, d.tm_mday) == (2, 18):
        return " And happy discovery day, Pluto: it was found on February 18th, 1930."
    if (d.tm_mon, d.tm_mday) == (8, 24):
        return " Fun timing: that vote was on this very day, August 24th, 2006."
    return ""


_last: dict = {}


def _pick(name: str, lines: list, rng) -> str:
    """A random line, never the same one twice in a row."""
    choices = [x for x in lines if x != _last.get(name)] or lines
    line = rng.choice(choices)
    _last[name] = line
    return line


def reply_for(kind: str, now: Optional[float] = None, rng=random) -> Tuple[str, str]:
    """(what she says, mood). 'actually_talk' gets the raised brow, finger and planet."""
    now = time.time() if now is None else now
    if kind == "claim":
        return (f"{_pick('open', OPENERS, rng)} {_pick('claim', CLAIM_LINES, rng)} "
                f"{_pick('close', CLOSERS, rng)}{_day_note(now)}", "actually_talk")
    if kind == "why":
        return _pick("why", WHY_LINES, rng) + _day_note(now), "actually_talk"
    if kind == "agree":
        return _pick("agree", AGREE_LINES, rng) + _day_note(now), "speaking"
    if kind == "planets":
        return PLANETS_LINE, "speaking"
    if kind == "tombaugh":
        line = TOMBAUGH_LINES[0]
        if time.localtime(now)[1:3] == (2, 4):
            line += " And today's his birthday!"
        return line, "speaking"
    return "Here's a Pluto fact. " + _pick("fact", FACTS, rng) + _day_note(now), "speaking"


# ----------------------------
# Pluto's days, said on her own
# ----------------------------

def _start_minute() -> Optional[int]:
    m = re.match(r"^(\d{1,2}):(\d{2})$", _TIME)
    if not m or not 0 <= int(m.group(1)) < 24 or not 0 <= int(m.group(2)) < 60:
        return None
    return int(m.group(1)) * 60 + int(m.group(2))


def _face_notice(text: str) -> None:
    import face_link
    face_link.notice(text)


def _is_night(now: float) -> bool:
    try:
        import quiet_hours
        return quiet_hours.is_night(now)
    except Exception:
        return False


class PlutoDay:
    """The voice node's Announcer calls due(mode): on February 4 and 18, once a year each,
    in the daytime window while she's free, it returns (words, mood)."""

    def __init__(self, home: Callable[[], Optional[bool]] = lambda: None,
                 notice: Callable[[str], None] = _face_notice, clock: Callable[[], float] = time.time,
                 start: Callable[[], Optional[int]] = _start_minute, state_file: Path = STATE_FILE):
        self.home, self.notice, self.clock = home, notice, clock
        self.start, self.state_file = start, state_file
        try:
            self._done = list(json.loads(self.state_file.read_text()).get("done", []))[-6:]
        except Exception:
            self._done = []

    def _save(self, key: str) -> None:
        self._done = (self._done + [key])[-6:]
        try:
            import storage
            storage.save_json(self.state_file, {"done": self._done})
        except Exception as e:
            print("Pluto: couldn't save state:", repr(e), flush=True)

    def due(self, mode: str, now: Optional[float] = None) -> Optional[Tuple[str, str]]:
        if not ENABLED or mode != "sleep":
            return None
        now = self.clock() if now is None else now
        lt = time.localtime(now)
        day = DAYS.get((lt.tm_mon, lt.tm_mday))
        start = self.start()
        if not day or start is None:
            return None
        key = f"{lt.tm_year}-{lt.tm_mon:02d}-{lt.tm_mday:02d}"
        since = lt.tm_hour * 60 + lt.tm_min - start
        if key in self._done or not 0 <= since < WINDOW or _is_night(now):
            return None
        self._save(key)
        words, mood, screen = day
        try:
            self.notice(screen)
        except Exception as e:
            print("Pluto: couldn't show the notice:", repr(e), flush=True)
        try:
            home = self.home()
        except Exception:
            home = None
        if home is False:
            print("Pluto: nobody's home, so it's only on the screen", flush=True)
            return None
        return words, mood


def answer(text: str) -> Optional[str]:
    """Text-only answer for the message door and quiet panel questions."""
    kind = asked(re.sub(r"[^a-z0-9\s]", "", (text or "").lower()))
    return reply_for(kind)[0] if kind else None


if __name__ == "__main__":
    import sys
    said = " ".join(sys.argv[1:]) or "pluto is a planet"
    k = asked(re.sub(r"[^a-z0-9\s]", "", said.lower()))
    print(k, "->", reply_for(k) if k else None)
