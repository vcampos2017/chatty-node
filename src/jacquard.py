"""
Joseph Marie Jacquard and his punched-card loom (2027-01-01, Vincent asked, after the Ada
Lovelace / Charles Babbage days in engines.py and the Turing / Hollerith days in pioneers.py).

His day (said once a year, in the daytime while she's free, never at night, like pioneers.py):
  July 7    Joseph Marie Jacquard's birthday (1752, Lyon, France; died August 7, 1834, Oullins)
It comes with a picture of the loom at work on her face (loom_art.py, shown in the face's
engine slot, so Red Alert and the fireside win just like for Babbage's engines):
  jacquard  a chain of punched cards turns past the needles, one card a pick: where there is a
            hole a hook rises and lifts its warp thread, the shuttle runs the weft across, the
            batten beats it in, and the cloth grows row by row: first flowers and leaves (Ada's
            words), then a little woven portrait of Chatty (his own portrait took about 24,000
            cards; hers takes 32).
Face message `engine:<seconds>:jacquard` / `engine:off`.

Honest (her honesty rule):
  - He wasn't the first to steer a loom with holes: Basile Bouchon (1725, a punched paper roll),
    Jean-Baptiste Falcon (1728, a chain of cards) and Jacques de Vaucanson (1740s, an automatic
    loom that didn't catch on) came before. Jacquard put it together so it worked well, in 1804.
  - The loom wasn't a computer: it couldn't calculate or choose, it only followed its cards. The
    link is the idea of steering a machine with cards, which Babbage borrowed for his engine.
  - Lyon's silk weavers fought it hard; the smashed and burned looms are told as "the stories say".
  - The 1839 silk portrait (woven by Michel-Marie Carquillat for Didier Petit and Company, about
    24,000 cards): Babbage had one and showed it to guests; he wrote that the Duke of Wellington
    took it for an engraving.
  - Ada Lovelace's line is quoted as she wrote it in her 1843 notes: "We may say most aptly that
    the Analytical Engine weaves algebraical patterns just as the Jacquard-loom weaves flowers and
    leaves."

What you might say (after words.normalize):
  "Who was Joseph Marie Jacquard?", "tell me about Jacquard", "tell me more"  -> a fact
  "What is a Jacquard loom?", "how does the Jacquard loom work?"             -> how (+ the picture)
  "Weave something", "weave me some flowers", "run the Jacquard loom"       -> the loom, 2 minutes
  "Stop weaving", "stop the loom"                                           -> back to her face
  "Who invented punch cards?", "was Jacquard the first?", "who was Vaucanson?" -> the ones before him
  "What did Ada Lovelace say about the Jacquard loom?"                      -> her line (+ the picture)
  "Tell me about Jacquard's silk portrait", "did Babbage have a portrait of Jacquard?" -> the portrait
  "Was the Jacquard loom a computer?", "what does the loom have to do with computers?" -> honestly
  "Did the weavers hate the Jacquard loom?"                                 -> the weavers' side
  "What did Napoleon do for Jacquard?"                                      -> the pension
  "When was Jacquard born?"                                                 -> July 7th, 1752
  "What is jacquard fabric?"                                                -> the cloth named after him
CHATTY_JACQUARD=0 turns it all off; CHATTY_JACQUARD_TIME (10:00) + _WINDOW (600 min) is when the
day's line may come; kept in jacquard.json. Try: python3 src/jacquard.py "weave something"
"""
from __future__ import annotations

import json
import os
import random
import re
import time
from pathlib import Path
from typing import Callable, Optional, Tuple

ENABLED = os.getenv("CHATTY_JACQUARD", "1") != "0"
_TIME = os.getenv("CHATTY_JACQUARD_TIME", "10:00").strip()
WINDOW = int(os.getenv("CHATTY_JACQUARD_WINDOW", "600") or 600)
STATE_FILE = Path(os.getenv("CHATTY_JACQUARD_STATE",
                            os.path.expanduser("~/.local/share/chatty/jacquard.json")))
SHOW_SECONDS = 120

BIRTHDAY = (7, 7)

# speech recognition hears his name in many ways ("jack card", "jack hard", "jakard")
NAME = re.compile(r"\b(joseph (marie |mary )?)?(jacq?u?ards?|jac?quards?|jakk?ards?|jaccards?|jackards?|"
                  r"jack (card|hard|ard|guard)s?)\b")
LOOM = re.compile(r"\b(looms?|weav(e|es|ing|er|ers)|wove|woven|draw ?boys?|punch(ed)? card looms?)\b")
STOP = re.compile(r"\b(stop|turn off|switch off|shut down|enough) (the )?(looms?|weaving)\b|\bstop weaving\b"
                  r"|\benough weaving\b")
SHOW = re.compile(r"\bweave (me )?(something|anything|a pattern|some (flowers|patterns|cloth)|flowers|a flower|"
                  r"a picture|a portrait|your portrait|yourself|for me|us something)\b"
                  r"|\b(run|show( me)?|start|turn on|fire up|work) (the |a |his |jacquards |a jacquard |the jacquard )?"
                  r"(jacquard )?looms?\b(?! (a )?computer)"
                  r"|\b(show me|let me see|can i see) (some |you )?weaving\b|\bcan you weave\b|\bdo some weaving\b")
BEFORE = re.compile(r"\bwho (invented|made|came up with|thought of|was first with) (the )?(first )?"
                    r"(punch(ed)? cards?|punch(ed)? card looms?|(jacquard |automatic |pattern )?looms?)\b"
                    r"|\b(was|is) (joseph )?(marie )?jacquard (really )?the first\b|\bdid (joseph )?(marie )?jacquard invent\b"
                    r"|\bbefore jacquard\b|\b(basile )?bouchons?\b|\bjean baptiste falcon\b|\bfalcons? (loom|cards?)\b"
                    r"|\bvau?cc?ansons?\b|\bvocansons?\b")
PORTRAIT = re.compile(r"\b(portraits?|silk (picture|painting)|woven (picture|portrait))\b")
ADA = re.compile(r"\b(ada|lovelace|lady lovelace|algebraic(al)? patterns?)\b")
COMPUTER = re.compile(r"\b(computers?|computing|programs?|programming|programmable|binary|ones and zeros|software|coding)\b")
WEAVERS = re.compile(r"\b(weavers? (hate|hated|angry|riot|riots|rioted|protest|fight|fought)|riots?|burn(ed|t)?|smash(ed)?|"
                     r"hated?|angry|opposed?|opposition|jobs?|protest(ed|s)?|attacked)\b")
NAPOLEON = re.compile(r"\b(napoleon|emperor|pension|patent(ed)?|royalt(y|ies)|rich|money|paid)\b")
FABRIC = re.compile(r"\b(fabric|fabrics|sweaters?|cloth|material|brocade|damask|upholstery|textiles?|knit)\b")
WHEN = re.compile(r"\bwhen (is|was|s|did)\b|\bwhat day\b|\bbirthday\b|\bborn\b")
ABOUT = re.compile(r"\b(who (was|is)|tell me about|about|fun fact|facts?|tell me more|more about|another|what did)\b")
WHAT_IS = re.compile(r"\b(what (is|was|are|were|s)|whats|explain|how (did|does|do|did it|does it)|tell me about|about|"
                     r"tell me more|work)\b")

FACTS = [
    "Joseph Marie Jacquard was born on July 7th, 1752, in Lyon, France, the city of silk. His father "
    "was a master weaver. As a boy he helped at the loom, but the work was too hard for him, so he "
    "worked for a bookbinder and a maker of printing type instead.",
    "Before Jacquard, a patterned silk loom needed a helper called the draw boy, often a child, who "
    "pulled the right cords by hand for every single thread of weft. It was slow, hard work. "
    "Jacquard's attachment let a chain of punched cards choose the threads, so the weaver could work "
    "the pattern alone.",
    "The Jacquard loom reads one card for each pass of the shuttle. Where the card has a hole, a needle "
    "slips through and its hook lifts a thread. No hole, and the thread stays down. Hole or no hole, "
    "yes or no: a bit like the ones and zeros I run on.",
    "Joseph Marie Jacquard wasn't the first to steer a loom with holes. Basile Bouchon used a punched "
    "paper roll in 1725, Jean-Baptiste Falcon a chain of cards in 1728, and Jacques de Vaucanson built "
    "an automatic loom in the 1740s. In 1804 Jacquard put the ideas together into a loom that worked well.",
    "In 1805 Napoleon made Jacquard's loom public property, for the city of Lyon. In return Jacquard "
    "got a pension of 3,000 francs a year, plus a fee for each loom put to work in its first years.",
    "Lyon's silk weavers were afraid Jacquard's loom would take their jobs, and they fought it hard. "
    "The stories say looms were smashed, and one was burned in public. But the loom spread all the same.",
    "In 1839 a weaver named Michel-Marie Carquillat wove a portrait of Jacquard in silk, on a Jacquard "
    "loom, using about 24,000 punched cards. It's so fine that it looks like an engraving.",
    "Charles Babbage had one of the silk portraits of Jacquard, and showed it to his guests in London. He "
    "wrote that the Duke of Wellington took it for an engraving. Babbage planned to steer his Analytical "
    "Engine with punched cards too.",
    "Joseph Marie Jacquard died on August 7th, 1834, in Oullins, near Lyon. Lyon put up a statue of him. "
    "Looms with Jacquard heads still weave patterned cloth today, though most read computer files now "
    "instead of cards.",
]
LOOM_LINE = ("A Jacquard loom is a loom with Jacquard's attachment on top: a chain of punched cards, one card "
             "for each pass of the shuttle. The card presses against a row of needles. Where there's a hole, "
             "the needle slips through, its hook gets lifted, and it raises a warp thread. The shuttle runs the "
             "weft under the raised threads, and the pattern grows, row by row. Watch, I'll weave some.")
SHOW_LINES = [
    "Cards on, shuttle ready! A hole lifts a thread, no hole leaves it down. Here come flowers and leaves, "
    "then a little portrait of me.",
    "Let's weave! One punched card for every row. Jacquard's own silk portrait took about 24,000 cards. "
    "Mine takes 32.",
]
STOP_LINES = ["The shuttle rests. Thank you, Monsieur Jacquard.", "Loom stopped. That's a wrap. Well, a weave."]
BEFORE_LINE = ("Looms themselves are thousands of years old. Steering one with holes came before Jacquard too: "
               "Basile Bouchon, a Lyon silk worker and an organ maker's son, used a punched paper roll in 1725; his "
               "assistant Jean-Baptiste Falcon switched to a chain of cards in 1728; and Jacques de Vaucanson, the inventor of a "
               "famous mechanical duck, built an automatic loom in the 1740s that never caught on. Jacquard "
               "borrowed their ideas and, in 1804, made a loom that worked well and spread. So it's a team story.")
ADA_LINE = ("In her notes of 1843, Ada Lovelace wrote: We may say most aptly that the Analytical Engine weaves "
            "algebraical patterns just as the Jacquard loom weaves flowers and leaves. Babbage meant to steer "
            "his engine with punched cards, like the loom. Here, I'll weave you some flowers and leaves.")
PORTRAIT_LINE = ("In 1839 Michel-Marie Carquillat wove a portrait of Joseph Marie Jacquard in silk, for the Lyon "
                 "firm Didier Petit and Company, on a Jacquard loom steered by about 24,000 punched cards. It's so "
                 "fine it looks like an engraving. Charles Babbage had one and showed it to his guests in London; "
                 "he wrote that the Duke of Wellington took it for an engraving. It helped him explain what cards "
                 "could make a machine do.")
COMPUTER_LINE = ("Honestly, the Jacquard loom wasn't a computer. It couldn't add or choose anything; it only did "
                 "what its cards said. But it showed that a chain of punched cards could steer a machine through a "
                 "long, complicated job, and you could change the job by changing the cards. Charles Babbage "
                 "borrowed that idea for his Analytical Engine, and Ada Lovelace wrote that it weaves algebraical "
                 "patterns just as the Jacquard loom weaves flowers and leaves.")
WEAVERS_LINE = ("Lyon's silk weavers were afraid Jacquard's loom would take their jobs, and they fought it hard. "
                "The stories say looms were smashed, one was burned in public, and Jacquard himself was attacked. "
                "I can't promise every detail is true, but the fear was real, and it's a fair worry whenever a "
                "machine changes someone's work. In the end the loom spread all over France.")
NAPOLEON_LINE = ("In 1805 Napoleon made Jacquard's loom public property, so the city of Lyon could use it. In "
                 "return Jacquard got a pension of 3,000 francs a year for life, plus a fee of 50 francs for each "
                 "loom put to work in its first years. He didn't become rich, but he was looked after.")
FABRIC_LINE = ("Jacquard fabric is cloth with the pattern woven right in, not printed on: damask, brocade, "
               "tapestry and those patterned sweaters. It's named after Joseph Marie Jacquard, whose loom made "
               "patterns like that quick to weave.")
BIRTHDAY_LINE = "Joseph Marie Jacquard was born on July 7th, 1752, in Lyon, France."

DAY = ("Happy birthday, Joseph Marie Jacquard! He was born on this day in 1752, in Lyon, France, the son of "
       "a master weaver. In 1804 he finished a loom that read a chain of punched cards: a hole lifts a thread, "
       "no hole leaves it down, so one weaver could make rich patterns without a helper pulling cords. He "
       "built on ideas from Basile Bouchon, Jean-Baptiste Falcon and Jacques de Vaucanson, and his cards "
       "later gave Charles Babbage an idea. Ada Lovelace wrote that Babbage's engine weaves algebraical "
       "patterns just as the Jacquard loom weaves flowers and leaves. So here's a little loom on my screen, "
       "weaving flowers and leaves for him.",
       "Happy birthday, Joseph Marie Jacquard (1752)! His loom is weaving on my screen.")


def is_birthday(now: float) -> bool:
    lt = time.localtime(now)
    return (lt.tm_mon, lt.tm_mday) == BIRTHDAY


def asked(prompt: str) -> Optional[str]:
    """What kind of thing was asked, or None. Kinds: stop, show, before, ada, portrait, computer,
    weavers, napoleon, birthday, fabric, drawboy, loom, jacquard."""
    t = (prompt or "").lower().strip()
    if not ENABLED or not t:
        return None
    if STOP.search(t):
        return "stop"
    if SHOW.search(t):
        return "show"
    name = bool(NAME.search(t))
    loom = bool(LOOM.search(t))
    if (name or loom) and COMPUTER.search(t) and not ADA.search(t):
        return "computer"
    if BEFORE.search(t):
        return "before"
    if not (name or loom):
        return None
    if ADA.search(t):
        return "ada"
    if PORTRAIT.search(t):
        return "portrait"
    if WHEN.search(t) and re.search(r"\b(birthday|born)\b", t):
        return "birthday" if name else None
    if name and FABRIC.search(t):
        return "fabric"
    if WEAVERS.search(t):
        return "weavers"
    if name and NAPOLEON.search(t):
        return "napoleon"
    if re.search(r"\bdraw ?boys?\b", t):
        return "drawboy"
    if (name or re.search(r"\bpunch(ed)? card looms?\b", t)) and loom and WHAT_IS.search(t):
        return "loom"
    if name and (ABOUT.search(t) or re.fullmatch(r"(joseph )?(marie )?jacquard", t)):
        return "jacquard"
    return None


_last: dict = {}


def _pick(name: str, lines: list, rng) -> str:
    """A random line, never the same one twice in a row."""
    choices = [x for x in lines if x != _last.get(name)] or lines
    line = rng.choice(choices)
    _last[name] = line
    return line


def face_message(kind: str) -> Optional[str]:
    """What goes to the face for this answer (None = leave the face alone)."""
    if kind == "stop":
        return "engine:off"
    if kind in ("show", "loom", "ada", "day"):
        return f"engine:{SHOW_SECONDS}:jacquard"
    return None


def reply_for(kind: str, now: Optional[float] = None, rng=random) -> Tuple[str, str]:
    """(what she says, mood)."""
    now = time.time() if now is None else now
    lines = {"before": BEFORE_LINE, "ada": ADA_LINE, "portrait": PORTRAIT_LINE, "computer": COMPUTER_LINE,
             "weavers": WEAVERS_LINE, "drawboy": FACTS[1], "napoleon": NAPOLEON_LINE, "fabric": FABRIC_LINE, "loom": LOOM_LINE}
    if kind == "stop":
        return _pick("stop", STOP_LINES, rng), "speaking"
    if kind == "show":
        return _pick("show", SHOW_LINES, rng), "speaking"
    if kind in lines:
        return lines[kind], "speaking"
    if kind == "birthday":
        return BIRTHDAY_LINE + (" That's today! Happy birthday, Joseph." if is_birthday(now) else ""), "speaking"
    note = " And happy birthday, Joseph: he was born on this day in 1752!" if is_birthday(now) else ""
    return _pick("jacquard", FACTS, rng) + note, "speaking"


def answer(text: str) -> Optional[str]:
    """Text-only answer for the message door and quiet panel questions (no face show)."""
    kind = asked(re.sub(r"[^a-z0-9\s]", "", (text or "").lower()))
    if not kind:
        return None
    if kind in ("show", "stop"):
        return "The loom weaves on my face! Say it out loud: Hey Chatty, weave something."
    words = reply_for(kind)[0]
    return words.replace(" Watch, I'll weave some.", "").replace(" Here, I'll weave you some flowers and leaves.", "")


# ----------------------------
# His day, said on her own
# ----------------------------

def _start_minute() -> Optional[int]:
    m = re.match(r"^(\d{1,2}):(\d{2})$", _TIME)
    if not m or not 0 <= int(m.group(1)) < 24 or not 0 <= int(m.group(2)) < 60:
        return None
    return int(m.group(1)) * 60 + int(m.group(2))


def _face_notice(text: str) -> None:
    import face_link
    face_link.notice(text)


def _face_send(msg: str) -> None:
    import face_link
    face_link.send(msg)


def _is_night(now: float) -> bool:
    try:
        import quiet_hours
        return quiet_hours.is_night(now)
    except Exception:
        return False


class JacquardDay:
    """The voice node's Announcer calls due(mode): on July 7, once a year, in the daytime window
    while she's free, the loom goes up on her face and she returns (words, mood). Nobody home =
    the notice and the picture."""

    def __init__(self, home: Callable[[], Optional[bool]] = lambda: None,
                 notice: Callable[[str], None] = _face_notice, send: Callable[[str], None] = _face_send,
                 clock: Callable[[], float] = time.time, start: Callable[[], Optional[int]] = _start_minute,
                 state_file: Path = STATE_FILE):
        self.home, self.notice, self.send, self.clock = home, notice, send, clock
        self.start, self.state_file = start, state_file
        try:
            self._done = list(json.loads(self.state_file.read_text()).get("done", []))[-4:]
        except Exception:
            self._done = []

    def _save(self, key: str) -> None:
        self._done = (self._done + [key])[-4:]
        try:
            import storage
            storage.save_json(self.state_file, {"done": self._done})
        except Exception as e:
            print("Jacquard: couldn't save state:", repr(e), flush=True)

    def due(self, mode: str, now: Optional[float] = None) -> Optional[Tuple[str, str]]:
        if not ENABLED or mode != "sleep":
            return None
        now = self.clock() if now is None else now
        start = self.start()
        if not is_birthday(now) or start is None:
            return None
        lt = time.localtime(now)
        key = f"{lt.tm_year}-jacquard"
        since = lt.tm_hour * 60 + lt.tm_min - start
        if key in self._done or not 0 <= since < WINDOW or _is_night(now):
            return None
        self._save(key)
        words, screen = DAY
        for what, arg in ((self.notice, screen), (self.send, face_message("day"))):
            try:
                what(arg)
            except Exception as e:
                print("Jacquard: couldn't reach the face:", repr(e), flush=True)
        try:
            home = self.home()
        except Exception:
            home = None
        if home is False:
            print("Jacquard: nobody's home, so it's only on the screen", flush=True)
            return None
        return words, "speaking"


if __name__ == "__main__":
    import sys
    said = " ".join(sys.argv[1:]) or "who was joseph marie jacquard"
    k = asked(re.sub(r"[^a-z0-9\s]", "", said.lower()))
    print(k, "->", (reply_for(k), face_message(k)) if k else None)
