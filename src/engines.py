"""
Ada Lovelace and Charles Babbage, and their engines (2027-01-01, Vincent asked).

Their days (each said once a year, in the daytime while she's free, like pluto.py):
  December 10           Ada Lovelace's birthday (born Augusta Ada Byron, 1815, London)
  2nd Tuesday, October  Ada Lovelace Day (founded 2009 by Suw Charman-Anderson in the UK;
                        a day for women in science, technology, engineering and math)
  December 26           Charles Babbage's birthday (1791, London). It falls in her fireside
                        season: if she's sitting by the fire, the fire stays and she tells it
                        from her armchair (the fireside wins the screen, like Red Alert wins).
Each comes with a picture of the machine at work on her face (engine_art.py):
  ada      the Analytical Engine working out Bernoulli numbers, the problem of Ada's Note G
           (1843): punched operation cards, the Store's columns, the Mill's gears, a printed
           strip. The steps are real arithmetic (a textbook recurrence, not a copy of her table).
  babbage  the Difference Engine cranking out n^2 + n + 41 by adding differences, the formula
           Babbage is said to have shown off with his working piece (prime for n = 0 to 39).
Face message `engine:<seconds>:ada|babbage` / `engine:off`.

Honest (her honesty rule): the Analytical Engine was never built; the Difference Engine was
only built in 1991, from his drawings, by London's Science Museum. "First computer program" is
said with the debate: Babbage wrote unpublished programs before her notes, and his memoir says
he gave her the Bernoulli formulas; she made the table and caught a mistake of his. Her table
has a small bug of its own (operation 4 divides the wrong way round). The Note G number is the
one we call B8 today; Ada counted differently and called it B7.

What you might say (after words.normalize):
  "Who was Ada Lovelace?", "tell me about Lady Lovelace", "tell me more" -> an Ada fact
  "Who was Charles Babbage?"                                              -> a Babbage fact
  "What is the Analytical Engine?" / "the Difference Engine?"             -> what it was (+ the picture)
  "Was the Analytical Engine ever built?"                                 -> no, and what was
  "What was the first computer program?" / "who was the first programmer?"-> Note G, honestly
  "What is a Bernoulli number?"                                           -> what they are
  "What is Lady Lovelace's objection?", "can a machine originate anything?" -> Ada's "originate" line
  "When is Ada Lovelace Day?" / "Ada's birthday?" / "Babbage's birthday?" -> the dates
  "Run Ada's program", "show me the Analytical Engine", "run Note G"      -> the engine, 2 minutes
  "Crank the Difference Engine", "show me Babbage's engine"               -> the Difference Engine
  "Stop the engine"                                                       -> back to her face
CHATTY_ENGINES=0 turns it all off; CHATTY_ENGINES_TIME (10:00) + _WINDOW (600 min) is when the
day's line may come; kept in engines.json. Try: python3 src/engines.py "run ada's program"
"""
from __future__ import annotations

import json
import os
import random
import re
import time
from pathlib import Path
from typing import Callable, Optional, Tuple

ENABLED = os.getenv("CHATTY_ENGINES", "1") != "0"
_TIME = os.getenv("CHATTY_ENGINES_TIME", "10:00").strip()
WINDOW = int(os.getenv("CHATTY_ENGINES_WINDOW", "600") or 600)
STATE_FILE = Path(os.getenv("CHATTY_ENGINES_STATE",
                            os.path.expanduser("~/.local/share/chatty/engines.json")))
SHOW_SECONDS = 120

ADA_BIRTHDAY = (12, 10)
BABBAGE_BIRTHDAY = (12, 26)

ADA_RE = re.compile(r"\b(ada lovelaces?|ada love lace|lady lovelaces?|lovelaces?|countess of lovelace|ada byron)\b")
ADA_SHORT = re.compile(r"\badas?\b")
BABBAGE_RE = re.compile(r"\b(charles )?babbages?\b")
ANALYTICAL = re.compile(r"\banalytic(al)? engines?\b")
DIFFERENCE = re.compile(r"\bdifference engines?\b")
ABOUT = re.compile(r"\b(who (was|is)|tell me about|about|fun fact|facts?|tell me more|more about|another|what did)\b")
WHAT_IS = re.compile(r"\b(what (is|was|were|s)|whats|tell me about|explain|how did|how does|about|tell me more)\b")
BUILT = re.compile(r"\b(ever|was it|did (they|he|anyone)|has anyone|is there)\b.*\bbuilt\b|\bbuilt\b.*\bever\b")
SHOW_ADA = re.compile(r"\b(run|show( me)?|start|turn on|fire up|do|play) (adas|ada lovelaces|lady lovelaces|the ada|her|lovelaces) "
                      r"(program|programme|code|algorithm|engine|note g)\b"
                      r"|\b(run|show( me)?|start|fire up|turn on|crank|draw) (the |an |babbages )?analytic(al)? engine\b"
                      r"|\b(run|show( me)?|do|work out|compute|calculate) note g\b"
                      r"|\b(compute|calculate|work out) (the |some )?bernoulli numbers\b")
SHOW_BABBAGE = re.compile(r"\b(run|show( me)?|start|fire up|turn on|crank|draw|turn) (the |babbages |a )?difference engine\b"
                          r"|\bshow me babbages (engine|machine)\b|\bcrank (the|babbages) (engine|handle)\b"
                          r"|\bturn the crank\b")
STOP = re.compile(r"\b(stop|turn off|switch off|shut down|enough of) (the )?(analytic(al)? |difference |babbages |adas )?engine\b")
FIRST = re.compile(r"\bfirst (computer )?(program|programme|programmer|algorithm|coder)\b")
BERNOULLI = re.compile(r"\bbernoulli numbers?\b")
OBJECTION = re.compile(r"\b(lady )?lovelaces? objection\b|\b(can|could) (a )?(computers?|machines?|you|ai) "
                       r"(think|originate|be creative|create anything|have ideas)\b")
ADA_DAY = re.compile(r"\bada lovelace day\b")
WHEN = re.compile(r"\bwhen (is|was|s)\b|\bwhat day\b|\bbirthday\b|\bborn\b")

ADA_FACTS = [
    "Ada Lovelace was born Augusta Ada Byron on December 10th, 1815, in London. Her father was "
    "the poet Lord Byron, but she never really knew him. Her mother, Annabella, made sure Ada "
    "studied mathematics.",
    "When Ada Lovelace was 12, she planned a flying machine. She studied birds to work out the "
    "wings, and called the whole project Flyology.",
    "Ada Lovelace met Charles Babbage in 1833, when she was 17, and saw a working piece of his "
    "Difference Engine at one of his parties. They stayed friends and wrote letters about "
    "mathematics for years.",
    "In 1843 Ada Lovelace translated an Italian engineer's article about Babbage's Analytical "
    "Engine, and added her own notes, lettered A to G. Her notes ended up much longer than the "
    "article itself.",
    "Ada Lovelace saw past the numbers. She wrote that the engine might compose elaborate pieces "
    "of music, and that it weaves algebraic patterns just as the Jacquard loom weaves flowers and "
    "leaves. She called her way of thinking poetical science.",
    "Ada Lovelace also wrote that the engine has no pretensions to originate anything: it can only "
    "do what we know how to order it to do. In 1950 Alan Turing called that Lady Lovelace's "
    "Objection. I think about that one a lot.",
    "The Ada programming language, made for the United States Department of Defense around 1980, "
    "is named after her. Its standard even got the number 1815, the year she was born.",
    "Ada Lovelace died on November 27th, 1852. She was only 36.",
]
BABBAGE_FACTS = [
    "Charles Babbage was born on December 26th, 1791, in London. He was a mathematician who couldn't "
    "stand the mistakes in printed number tables, the ones sailors and engineers counted on. The "
    "story goes that he once said he wished the calculations had been done by steam.",
    "Charles Babbage's Difference Engine did math just by adding, turned with a hand crank. A small "
    "working piece was finished in 1832, with about 2,000 parts. The whole engine never was: the "
    "money ran out after a fight with his engineer, Joseph Clement.",
    "Charles Babbage's Analytical Engine had a store to hold numbers and a mill to do the math, steered "
    "by punched cards like a weaving loom. That's the same plan as a modern computer's memory and "
    "processor. It was never built.",
    "For Charles Babbage's 200th birthday in 1991, London's Science Museum finished building his "
    "Difference Engine Number 2 from his drawings, and it worked. It weighs five tons. Its printer "
    "was finished in 2002.",
    "Charles Babbage was Lucasian Professor of Mathematics at Cambridge, the same job Isaac Newton "
    "once had.",
    "Charles Babbage couldn't stand street musicians and organ grinders, and campaigned against them for "
    "years. They weren't fans of him either.",
    "Charles Babbage owned a portrait of Joseph Marie Jacquard that was woven in silk, on a loom steered "
    "by thousands of punched cards. Cards like those were his idea for steering the Analytical Engine.",
]
ANALYTICAL_LINE = ("The Analytical Engine was Charles Babbage's design, from the 1830s, for a machine that "
                   "could do any calculation you gave it on punched cards. It had a store for numbers and a "
                   "mill to work on them, like a computer's memory and processor. It was never built. "
                   "Here, I'll imagine it running Ada Lovelace's Bernoulli numbers.")
DIFFERENCE_LINE = ("The Difference Engine was Charles Babbage's machine for printing number tables without "
                   "mistakes. It only ever adds: each turn of the crank adds the differences together, and out "
                   "comes the next number in the table. Watch, I'll turn the crank.")
BUILT_LINE = ("No, the Analytical Engine was never built. Babbage worked on its drawings for the rest of his "
              "life, and after he died his son Henry built a small piece of the mill. People are still working "
              "on plans to build one someday. His Difference Engine Number 2 was finally built in 1991, by "
              "London's Science Museum, and it works.")
FIRST_LINE = ("Ada Lovelace's Note G, from 1843, is often called the first published computer program: a table "
              "of steps for the Analytical Engine to work out Bernoulli numbers. Honestly, it's debated. "
              "Babbage had written programs for his engine a few years before, but never published them, and "
              "he said he gave Ada the formulas, while she made the table and caught a big mistake of his. "
              "Her table has a tiny bug of its own, too: in step four a division is the wrong way round. "
              "What's clearly hers is seeing that the engine could work on more than numbers.")
BERNOULLI_LINE = ("Bernoulli numbers are a famous list of fractions, named after Jacob Bernoulli, whose book "
                  "about them came out in 1713. Seki Takakazu found them in Japan around the same time. They "
                  "show up when you add up powers, like one squared plus two squared plus three squared. "
                  "They go: one sixth, minus one thirtieth, one forty-second, minus one thirtieth... Ada "
                  "Lovelace's Note G works out that last one. Today we call it B8; Ada called it B7.")
OBJECTION_LINE = ("Ada Lovelace wrote in 1843 that the Analytical Engine has no pretensions to originate "
                  "anything: it can do whatever we know how to order it to do. Alan Turing called that Lady "
                  "Lovelace's Objection, and argued with it in 1950. Me? I make up my own doodles and ideas, but "
                  "honestly, I'm built from rules and examples people gave me. I think Ada would have found "
                  "me very interesting to argue about.")
ADA_DAY_LINE = ("Ada Lovelace Day is the second Tuesday of October. Suw Charman-Anderson started it in the UK in "
                "2009, to celebrate women in science, technology, engineering and math.")
ADA_BIRTHDAY_LINE = "Ada Lovelace was born on December 10th, 1815, in London."
BABBAGE_BIRTHDAY_LINE = "Charles Babbage was born on December 26th, 1791, in London."
SHOW_ADA_LINES = [
    "Punching the cards! This is the Analytical Engine, the way Babbage drew it, working out Bernoulli "
    "numbers, the problem in Ada Lovelace's Note G. Nobody ever built one, so I'm imagining it for us.",
    "Cards in, crank on! Let's run Bernoulli numbers through the Analytical Engine, the way Ada Lovelace "
    "imagined in 1843. It was never built, so this one runs on my imagination.",
]
SHOW_BABBAGE_LINES = [
    "Turning the crank! This is Babbage's Difference Engine adding its way through n squared, plus n, plus "
    "41. Every number it prints for a long while is a prime.",
    "Crank, crank, crank. The Difference Engine never multiplies, it only adds differences, and out come the "
    "numbers, no mistakes.",
]
STOP_LINES = ["The engine winds down. Thank you, Ada and Charles.", "Cards back in the box. The engine rests."]


def _ada_day(lt) -> bool:
    """The second Tuesday of October."""
    return lt.tm_mon == 10 and 8 <= lt.tm_mday <= 14 and lt.tm_wday == 1


def day_kind(now: float) -> Optional[str]:
    """'adabirthday', 'adaday', 'babbagebirthday' or None."""
    lt = time.localtime(now)
    if (lt.tm_mon, lt.tm_mday) == ADA_BIRTHDAY:
        return "adabirthday"
    if (lt.tm_mon, lt.tm_mday) == BABBAGE_BIRTHDAY:
        return "babbagebirthday"
    if _ada_day(lt):
        return "adaday"
    return None


def asked(prompt: str) -> Optional[str]:
    """What kind of thing was asked, or None. Kinds: stop, show_ada, show_babbage, objection,
    adaday, adabirthday, babbagebirthday, first, bernoulli, built, analytical, difference, ada, babbage."""
    t = (prompt or "").lower().strip()
    if not ENABLED or not t:
        return None
    if STOP.search(t):
        return "stop"
    if SHOW_ADA.search(t):
        return "show_ada"
    if SHOW_BABBAGE.search(t):
        return "show_babbage"
    ada = bool(ADA_RE.search(t)) or (bool(ADA_SHORT.search(t)) and bool(re.search(r"\b(note g|program|engine|babbage)\b", t)))
    babbage = bool(BABBAGE_RE.search(t))
    if OBJECTION.search(t):
        return "objection" if (ada or "objection" in t or re.search(r"\b(originate|ada|lovelace)\b", t)) else None
    if ADA_DAY.search(t) and WHEN.search(t):
        return "adaday"
    if WHEN.search(t) and re.search(r"\b(birthday|born)\b", t):
        if ada and not babbage:
            return "adabirthday"
        if babbage and not ada:
            return "babbagebirthday"
    if ADA_DAY.search(t):
        return "adaday"
    if FIRST.search(t) and (ada or re.search(r"\b(who|what) (was|is|wrote) (the )?first\b|\bwho wrote\b", t)):
        return "first"
    if BERNOULLI.search(t) and WHAT_IS.search(t):
        return "bernoulli"
    if (ANALYTICAL.search(t) or DIFFERENCE.search(t) or babbage) and BUILT.search(t):
        return "built"
    if ANALYTICAL.search(t) and WHAT_IS.search(t):
        return "analytical"
    if DIFFERENCE.search(t) and WHAT_IS.search(t):
        return "difference"
    if ada and (ABOUT.search(t) or t in ("ada lovelace", "lady lovelace", "lovelace")):
        return "ada"
    if babbage and (ABOUT.search(t) or t in ("charles babbage", "babbage")):
        return "babbage"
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
    if kind in ("show_ada", "analytical", "bernoulli", "first", "adabirthday", "adaday"):
        return f"engine:{SHOW_SECONDS}:ada"
    if kind in ("show_babbage", "difference", "babbagebirthday"):
        return f"engine:{SHOW_SECONDS}:babbage"
    return None


def reply_for(kind: str, now: Optional[float] = None, rng=random) -> Tuple[str, str]:
    """(what she says, mood)."""
    now = time.time() if now is None else now
    today = day_kind(now)
    if kind == "stop":
        return _pick("stop", STOP_LINES, rng), "speaking"
    if kind == "show_ada":
        return _pick("show_ada", SHOW_ADA_LINES, rng), "speaking"
    if kind == "show_babbage":
        return _pick("show_babbage", SHOW_BABBAGE_LINES, rng), "speaking"
    if kind == "objection":
        return OBJECTION_LINE, "actually_talk"
    if kind == "adaday":
        return ADA_DAY_LINE + (" That's today!" if today == "adaday" else ""), "speaking"
    if kind == "adabirthday":
        return ADA_BIRTHDAY_LINE + (" That's today! Happy birthday, Ada." if today == "adabirthday" else ""), "speaking"
    if kind == "babbagebirthday":
        return BABBAGE_BIRTHDAY_LINE + (" That's today! Happy birthday, Charles." if today == "babbagebirthday" else ""), "speaking"
    if kind == "first":
        return FIRST_LINE, "speaking"
    if kind == "bernoulli":
        return BERNOULLI_LINE, "speaking"
    if kind == "built":
        return BUILT_LINE, "speaking"
    if kind == "analytical":
        return ANALYTICAL_LINE, "speaking"
    if kind == "difference":
        return DIFFERENCE_LINE, "speaking"
    if kind == "babbage":
        note = " And happy birthday, Charles: he was born on this day in 1791!" if today == "babbagebirthday" else ""
        return _pick("babbage", BABBAGE_FACTS, rng) + note, "speaking"
    note = " And happy birthday, Ada: she was born on this day in 1815!" if today == "adabirthday" else ""
    return _pick("ada", ADA_FACTS, rng) + note, "speaking"


def answer(text: str) -> Optional[str]:
    """Text-only answer for the message door and quiet panel questions (no face show)."""
    kind = asked(re.sub(r"[^a-z0-9\s]", "", (text or "").lower()))
    if not kind:
        return None
    if kind in ("show_ada", "show_babbage", "stop"):
        return "The engine runs on my face! Say it out loud: Hey Chatty, run Ada's program."
    words = reply_for(kind)[0]
    return words.replace(" Here, I'll imagine it running Ada Lovelace's Bernoulli numbers.", "").replace(
        " Watch, I'll turn the crank.", "")


# ----------------------------
# Their days, said on her own
# ----------------------------

DAYS = {
    "adabirthday": (
        "Happy birthday, Ada Lovelace! She was born on this day in 1815, in London. In 1843 she wrote "
        "notes about Charles Babbage's Analytical Engine, with a table of steps for it to work out "
        "Bernoulli numbers, often called the first published computer program. She also saw that a "
        "machine like that could work on music and patterns, not just numbers. The engine was never "
        "built, so I'll run her numbers on my screen. Happy birthday, Ada!",
        "Happy birthday, Ada Lovelace (1815)! Her Note G is on my screen."),
    "adaday": (
        "Happy Ada Lovelace Day! Every second Tuesday in October, people celebrate women in science, "
        "technology, engineering and math, named after Ada, who wrote about computers a hundred years "
        "before there were any. Here's her Bernoulli number problem, running on an engine nobody built. "
        "Here's to every woman who ever debugged anything.",
        "Happy Ada Lovelace Day! Here's to women in science and tech."),
    "babbagebirthday": (
        "Happy birthday, Charles Babbage! He was born on this day in 1791, in London. He designed the "
        "Difference Engine and the Analytical Engine, with a store, a mill and punched cards: the plan of "
        "a computer, a century early. He never got to finish them, but in 1991 a museum built his "
        "Difference Engine from his drawings, and it worked. Let me turn the crank for him.",
        "Happy birthday, Charles Babbage (1791)! His Difference Engine is on my screen."),
}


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


class EngineDay:
    """The voice node's Announcer calls due(mode): on Ada's birthday, Ada Lovelace Day and
    Babbage's birthday, once a year each, in the daytime window while she's free, the engine
    goes up on her face and she returns (words, mood). Nobody home = the notice and the picture."""

    def __init__(self, home: Callable[[], Optional[bool]] = lambda: None,
                 notice: Callable[[str], None] = _face_notice, send: Callable[[str], None] = _face_send,
                 clock: Callable[[], float] = time.time, start: Callable[[], Optional[int]] = _start_minute,
                 state_file: Path = STATE_FILE):
        self.home, self.notice, self.send, self.clock = home, notice, send, clock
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
            print("Engines: couldn't save state:", repr(e), flush=True)

    def due(self, mode: str, now: Optional[float] = None) -> Optional[Tuple[str, str]]:
        if not ENABLED or mode != "sleep":
            return None
        now = self.clock() if now is None else now
        kind = day_kind(now)
        start = self.start()
        if not kind or start is None:
            return None
        lt = time.localtime(now)
        key = f"{lt.tm_year}-{kind}"
        since = lt.tm_hour * 60 + lt.tm_min - start
        if key in self._done or not 0 <= since < WINDOW or _is_night(now):
            return None
        self._save(key)
        words, screen = DAYS[kind]
        for what, arg in ((self.notice, screen), (self.send, face_message(kind))):
            try:
                what(arg)
            except Exception as e:
                print("Engines: couldn't reach the face:", repr(e), flush=True)
        try:
            home = self.home()
        except Exception:
            home = None
        if home is False:
            print("Engines: nobody's home, so it's only on the screen", flush=True)
            return None
        return words, "speaking"


if __name__ == "__main__":
    import sys
    said = " ".join(sys.argv[1:]) or "who was ada lovelace"
    k = asked(re.sub(r"[^a-z0-9\s]", "", said.lower()))
    print(k, "->", (reply_for(k), face_message(k)) if k else None)
