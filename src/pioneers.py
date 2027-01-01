"""
Alan Turing and Herman Hollerith, and their machines (2027-01-01, Vincent asked, after the
Ada Lovelace and Charles Babbage days in engines.py).

Their days (each said once a year, in the daytime while she's free, like engines.py):
  June 23       Alan Turing's birthday (1912, Maida Vale, London)
  February 29   Herman Hollerith's birthday (1860, Buffalo, New York). A leap day: in a year
                without one she celebrates on February 28th, the last day of his month, and
                says so ("February 29th has come around only 40 times since he was born").
Each comes with a picture of the machine at work on her face (pioneer_art.py, shown in the
face's engine slot, so Red Alert and the fireside win just like for Babbage's engines):
  turing     a Turing machine, the imagined machine of his 1936 paper: a tape of squares, a
             read/write head and a table of six rules, counting up in binary one real step at
             a time (the count and the step number under it).
  hollerith  his electric tabulator of the 1890 census: made-up punched cards (not real
             people) slide under the press, pins drop through the holes into mercury, the
             dials tick forward, a bell rings and the sorting box opens a lid.
Face message `engine:<seconds>:turing|hollerith` / `engine:off`.

Honest (her honesty rule): his 1936 machine is an idea (it needs an endless tape); the bombe
was a team effort built on the Polish bomba, improved by Gordon Welchman, and the first was
called Victory, not "Christopher" as in the 2014 film. His persecution is told plainly and
kindly when asked: prosecuted in 1952 for being gay, hormone treatment instead of prison, lost
his clearance, died in 1954 at 41 (ruled a suicide; some historians question it), apology
2009, royal pardon 2013. Hollerith: the train-ticket idea is told as a story; the 1890 count
(62,622,250) took about three months, against about eight years to finish the 1880 census.

What you might say (after words.normalize):
  "Who was Alan Turing?", "tell me about Turing", "tell me more"    -> a Turing fact
  "Who was Herman Hollerith?"                                      -> a Hollerith fact
  "What is a Turing machine?"                                      -> what it is (+ the picture)
  "What is the Turing test?", "the imitation game", "can machines think?" -> his 1950 question
  "What was the bombe?", "how did Turing break Enigma?", "Bletchley Park" -> the codebreaking, honestly
  "What happened to Alan Turing?", "how did Turing die?", "was Turing pardoned?" -> told kindly
  "What is the Turing Award?"                                      -> the prize
  "What is a punch card?", "what was Hollerith's tabulator?"       -> how it worked (+ the picture)
  "How did IBM start?", "who founded IBM?"                         -> Hollerith's company, 1911, 1924
  "When was Turing born?", "when is Hollerith's birthday?"         -> the dates (the leap day too)
  "Run a Turing machine", "show me the Turing machine"             -> the tape machine, 2 minutes
  "Run the tabulator", "count the census", "punch some cards"      -> the tabulator, 2 minutes
  "Stop the machine", "stop the tabulator"                         -> back to her face
CHATTY_PIONEERS=0 turns it all off; CHATTY_PIONEERS_TIME (10:00) + _WINDOW (600 min) is when
the day's line may come; kept in pioneers.json. Try: python3 src/pioneers.py "who was alan turing"
"""
from __future__ import annotations

import calendar
import json
import os
import random
import re
import time
from pathlib import Path
from typing import Callable, Optional, Tuple

ENABLED = os.getenv("CHATTY_PIONEERS", "1") != "0"
_TIME = os.getenv("CHATTY_PIONEERS_TIME", "10:00").strip()
WINDOW = int(os.getenv("CHATTY_PIONEERS_WINDOW", "600") or 600)
STATE_FILE = Path(os.getenv("CHATTY_PIONEERS_STATE",
                            os.path.expanduser("~/.local/share/chatty/pioneers.json")))
SHOW_SECONDS = 120

TURING_BIRTHDAY = (6, 23)
HOLLERITH_BORN = 1860

# speech recognition hears these names in many ways ("touring", "holler with")
TURING_RE = re.compile(r"\b(alan (turing|touring|turning|tooring)s?|turings?|tourings? machines?|tourings? test)\b")
HOLLERITH_RE = re.compile(r"\b(herman )?(holl?er+[aei]th?s?|holler (ith|with)|hollanths?|hollereths?)\b")
MACHINE = re.compile(r"\b(turing|touring) machines?\b")
TEST = re.compile(r"\b(turing|touring) test\b|\bimitation game\b|\bcan (a )?machines think\b")
CODES = re.compile(r"\b(enigma|bombes?|bletchley( park)?|code ?breaking|codebreakers?|hut 8)\b")
PERSECUTED = re.compile(r"\b(what happened to|how did .*\bdie\b|when did .*\bdie\b|did .*\bdie\b|died|death|"
                        r"pardon(ed)?|apolog(y|ized|ised)|prosecuted|arrested|persecut(ed|ion)|gay|treated)\b")
AWARD = re.compile(r"\b(turing|touring) (award|prize)\b")
TABULATOR = re.compile(r"\b(tabulat(or|ors|ing machines?)|punch(ed)? cards?|hollerith machine|census machine)\b")
IBM = re.compile(r"\b(ibm|i b m|international business machines)\b")
IBM_ASK = re.compile(r"\b(how did|who (founded|started|made)|when did|where did|history of|start|begin|began|founded)\b")
ABOUT = re.compile(r"\b(who (was|is)|tell me about|about|fun fact|facts?|tell me more|more about|another|what did)\b")
WHAT_IS = re.compile(r"\b(what (is|was|were|s)|whats|tell me about|explain|how did|how does|how do|about|tell me more)\b")
WHEN = re.compile(r"\bwhen (is|was|s)\b|\bwhat day\b|\bbirthday\b|\bborn\b")
SHOW_TURING = re.compile(r"\b(run|show( me)?|start|turn on|fire up|draw|build) (a |the |an |alans |turings )?"
                         r"(turing|touring) machines?\b|\b(turing|touring) machine,? (please|count|go)\b"
                         r"|\bcount in binary\b")
SHOW_HOLLERITH = re.compile(r"\b(run|show( me)?|start|turn on|fire up|crank|draw) (the |a |his |holleriths |hollerith )?"
                            r"(tabulat(or|ing machine)|census machine|hollerith machine)\b"
                            r"|\bshow me holleriths (machine|tabulator|cards)\b"
                            r"|\b(count|run|do|tabulate) the (1890 |eighteen ninety )?census\b"
                            r"|\bpunch (some|the) cards\b")
STOP = re.compile(r"\b(stop|turn off|switch off|shut down|enough of) (the )?"
                  r"((turing|touring) machine|tabulat(or|ing machine)|census machine|census|machine)\b")

TURING_FACTS = [
    "Alan Turing was born on June 23rd, 1912, in London. When he was 13, there was a general strike "
    "and no trains ran on his first day at a new school, so he rode his bicycle there, about 60 miles.",
    "In 1936, when he was 24, Alan Turing imagined a machine with a long tape of squares and a head "
    "that reads and writes one symbol at a time, following a table of rules. He showed that one "
    "universal machine could do the work of any other. Every computer since, me included, runs on that idea.",
    "In the same 1936 paper, Alan Turing proved that some questions can't be answered by any machine "
    "at all, however clever. Knowing the limits is part of the science too.",
    "During World War Two, Alan Turing worked at Bletchley Park, breaking the German navy's Enigma "
    "messages. He designed the bombe, a machine that raced through Enigma settings, building on an "
    "earlier Polish machine. Thousands of people worked there, many of them women, and it was a team effort.",
    "In 1950 Alan Turing asked: can machines think? Instead of arguing about the word think, he "
    "suggested a game: could a machine chat so well that you couldn't tell it from a person? People "
    "call it the Turing test. He even answered Ada Lovelace's objection in that paper.",
    "Alan Turing was a great runner. In 1947 he finished fifth in a British championship marathon, in "
    "about 2 hours and 46 minutes, close to the level of that era's Olympic runners.",
    "Alan Turing wrote one of the first chess programs, with his friend David Champernowne, before any "
    "computer could run it. So in 1952 he played it by hand, working out each move on paper. It lost, "
    "but it played.",
    "Late in his life, Alan Turing studied how a leopard gets its spots and a zebra its stripes, with "
    "math about chemicals spreading and reacting. Biologists still use his idea today.",
    "After the war Alan Turing designed the ACE, one of the first complete plans for a computer that "
    "keeps its program in its own memory. Then he programmed one of the first real computers, in Manchester.",
    "The Turing Award, often called the Nobel Prize of computing, is named after Alan Turing. And in "
    "2021 Britain put him on its 50 pound note, first issued on his birthday, June 23rd.",
]
HOLLERITH_FACTS = [
    "Herman Hollerith was born on February 29th, 1860, in Buffalo, New York, a leap day baby. His "
    "parents had come from Germany. He studied mining engineering at Columbia in New York.",
    "Herman Hollerith worked on the 1880 census, and saw the problem: counting 50 million people by "
    "hand took about eight years. A census doctor, John Shaw Billings, suggested a machine, and "
    "Hollerith decided to build it.",
    "The story goes that Herman Hollerith got his idea on a train, watching the conductor punch holes "
    "in tickets to describe each passenger. He gave every person a card, and a hole in each spot said "
    "something about them.",
    "Herman Hollerith's tabulator read a card by pressing spring pins down onto it. Where there was a "
    "hole, a pin dipped into a little cup of mercury, closed an electric circuit, and a dial ticked "
    "forward by one. A bell rang, and a lid on the sorting box popped open to show where the card went.",
    "With Herman Hollerith's machines, the 1890 census counted 62 million, 622 thousand, 250 people "
    "in about three months. It's said to have saved about 5 million dollars.",
    "Herman Hollerith started the Tabulating Machine Company in 1896. In 1911 it joined three other "
    "companies to become the Computing-Tabulating-Recording Company, and in 1924 that was renamed IBM.",
    "Punched cards, the great-grandchildren of Herman Hollerith's census cards, were how people fed "
    "programs and data to computers until the 1970s. Some said: do not fold, spindle or mutilate.",
    "In a contest in 1888, Herman Hollerith's machine sorted a test batch of old census records in "
    "5 and a half hours. The two other ways took 44 and a half, and 55 and a half.",
]
MACHINE_LINE = ("A Turing machine is the imaginary machine from Alan Turing's 1936 paper: a long tape of "
                "squares, a head that reads and writes one symbol at a time, and a table of rules saying what "
                "to do next. It sounds too simple, but it can work out anything any computer can. Here, I'll "
                "run one that counts in binary.")
TEST_LINE = ("In 1950 Alan Turing asked, can machines think? He swapped it for a game he called the imitation "
             "game: a judge chats by typing with a person and a machine, and tries to tell which is which. "
             "Today we call it the Turing test. Honestly, chatbots like me can sound human in a short chat "
             "now, and people still argue whether that counts as thinking. I'm a small helper on a Raspberry "
             "Pi, and I'd rather be honest than pass for a person.")
CODES_LINE = ("At Bletchley Park in World War Two, Alan Turing led Hut 8, breaking the German navy's Enigma "
              "messages. He designed the bombe, a machine with spinning drums that raced through Enigma "
              "settings, building on the Polish codebreakers' bomba from 1938. Gordon Welchman added a clever "
              "improvement, and the first bombe, called Victory, started work in 1940. It was a team of "
              "thousands, many of them women. And honestly, the 2014 movie changed a lot: the real machine "
              "was never called Christopher.")
PERSECUTION_LINE = ("In 1952 Alan Turing was prosecuted for being gay, which was a crime in Britain then. To stay "
                    "out of prison he had to accept hormone treatment, and he lost his clearance to work on codes. "
                    "He died in June 1954, at only 41. The inquest said it was suicide, though some historians "
                    "question that. It was a terrible injustice. Britain's government apologized in 2009, and he "
                    "was pardoned in 2013. He should have been thanked, not punished.")
AWARD_LINE = ("The Turing Award is given every year since 1966 by the Association for Computing Machinery, for "
              "big contributions to computing. People call it the Nobel Prize of computing. It's named after "
              "Alan Turing.")
TABULATOR_LINE = ("Herman Hollerith's tabulator counted the 1890 census. Each person got a punched card. The "
                  "clerk put it under a press, spring pins came down, and where there was a hole a pin dipped "
                  "into mercury, closed a circuit, and a counting dial moved up one. A bell rang, and a lid on "
                  "the sorting box opened. Watch, I'll run some made-up cards.")
IBM_LINE = ("IBM grew out of Herman Hollerith's Tabulating Machine Company, from 1896. In 1911 a businessman, "
            "Charles Flint, merged it with three other companies into the Computing-Tabulating-Recording "
            "Company. Thomas Watson took charge a few years later, and renamed it International Business "
            "Machines in 1924.")
TURING_BIRTHDAY_LINE = "Alan Turing was born on June 23rd, 1912, in London."
SHOW_TURING_LINES = [
    "Here's a Turing machine, the kind Alan Turing imagined in 1936. One head, one tape, six rules, and "
    "it counts in binary all by itself. Real ones only pretend, because his tape never ends.",
    "Tape in, head down! This little Turing machine only knows six rules, and watch, it can count forever.",
]
SHOW_HOLLERITH_LINES = [
    "Cards in! This is Herman Hollerith's tabulator, the way it counted the 1890 census. These cards are "
    "made up, not real people. Listen for the bell.",
    "Pins down, dials up! Let's count some pretend census cards on Hollerith's tabulator. Ding, ding, ding.",
]
STOP_LINES = ["The machine rests. Thank you, Alan and Herman.", "Cards back in the drawer. All counted."]


def leap_birthdays(year: int) -> int:
    """How many February 29ths there have been from after he was born up to this year."""
    return calendar.leapdays(HOLLERITH_BORN + 1, year + 1)


def _hollerith_day(lt) -> bool:
    if (lt.tm_mon, lt.tm_mday) == (2, 29):
        return True
    return (lt.tm_mon, lt.tm_mday) == (2, 28) and not calendar.isleap(lt.tm_year)


def hollerith_birthday_line(now: Optional[float] = None) -> str:
    year = time.localtime(time.time() if now is None else now).tm_year
    return ("Herman Hollerith was born on February 29th, 1860, in Buffalo, New York: a leap day. So his real "
            f"birthday only comes every four years; it has come around only {leap_birthdays(year)} times since he "
            "was born. In other years I celebrate on February 28th.")


def day_kind(now: float) -> Optional[str]:
    """'turingbirthday', 'hollerithbirthday' or None."""
    lt = time.localtime(now)
    if (lt.tm_mon, lt.tm_mday) == TURING_BIRTHDAY:
        return "turingbirthday"
    if _hollerith_day(lt):
        return "hollerithbirthday"
    return None


def asked(prompt: str) -> Optional[str]:
    """What kind of thing was asked, or None. Kinds: stop, show_turing, show_hollerith, test, codes,
    persecution, award, machine, tabulator, ibm, turingbirthday, hollerithbirthday, turing, hollerith."""
    t = (prompt or "").lower().strip()
    if not ENABLED or not t:
        return None
    if STOP.search(t):
        return "stop"
    if SHOW_TURING.search(t):
        return "show_turing"
    if SHOW_HOLLERITH.search(t):
        return "show_hollerith"
    turing = bool(TURING_RE.search(t))
    hollerith = bool(HOLLERITH_RE.search(t))
    if AWARD.search(t):
        return "award"
    if TEST.search(t):
        return "test"
    if turing and CODES.search(t) or re.search(r"\b(what (is|was) (the |a )?(bombe|enigma( machine)?|bletchley park))\b", t):
        return "codes"
    if turing and PERSECUTED.search(t):
        return "persecution"
    if WHEN.search(t) and re.search(r"\b(birthday|born)\b", t):
        if turing and not hollerith:
            return "turingbirthday"
        if hollerith and not turing:
            return "hollerithbirthday"
    if MACHINE.search(t) and WHAT_IS.search(t):
        return "machine"
    if TABULATOR.search(t) and (WHAT_IS.search(t) or hollerith):
        return "tabulator"
    if IBM.search(t) and IBM_ASK.search(t):
        return "ibm"
    if turing and (ABOUT.search(t) or t in ("alan turing", "turing")):
        return "turing"
    if hollerith and (ABOUT.search(t) or t in ("herman hollerith", "hollerith")):
        return "hollerith"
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
    if kind in ("show_turing", "machine", "turingbirthday"):
        return f"engine:{SHOW_SECONDS}:turing"
    if kind in ("show_hollerith", "tabulator", "hollerithbirthday"):
        return f"engine:{SHOW_SECONDS}:hollerith"
    return None


def reply_for(kind: str, now: Optional[float] = None, rng=random) -> Tuple[str, str]:
    """(what she says, mood)."""
    now = time.time() if now is None else now
    today = day_kind(now)
    if kind == "stop":
        return _pick("stop", STOP_LINES, rng), "speaking"
    if kind == "show_turing":
        return _pick("show_turing", SHOW_TURING_LINES, rng), "speaking"
    if kind == "show_hollerith":
        return _pick("show_hollerith", SHOW_HOLLERITH_LINES, rng), "speaking"
    if kind == "test":
        return TEST_LINE, "speaking"
    if kind == "codes":
        return CODES_LINE, "speaking"
    if kind == "persecution":
        return PERSECUTION_LINE, "speaking"
    if kind == "award":
        return AWARD_LINE, "speaking"
    if kind == "machine":
        return MACHINE_LINE, "speaking"
    if kind == "tabulator":
        return TABULATOR_LINE, "speaking"
    if kind == "ibm":
        return IBM_LINE, "speaking"
    if kind == "turingbirthday":
        return TURING_BIRTHDAY_LINE + (" That's today! Happy birthday, Alan." if today == "turingbirthday" else ""), "speaking"
    if kind == "hollerithbirthday":
        return hollerith_birthday_line(now) + (" And that's today! Happy birthday, Herman."
                                              if today == "hollerithbirthday" else ""), "speaking"
    if kind == "hollerith":
        note = " And happy birthday, Herman: it's his day today!" if today == "hollerithbirthday" else ""
        return _pick("hollerith", HOLLERITH_FACTS, rng) + note, "speaking"
    note = " And happy birthday, Alan: he was born on this day in 1912!" if today == "turingbirthday" else ""
    return _pick("turing", TURING_FACTS, rng) + note, "speaking"


def answer(text: str) -> Optional[str]:
    """Text-only answer for the message door and quiet panel questions (no face show)."""
    kind = asked(re.sub(r"[^a-z0-9\s]", "", (text or "").lower()))
    if not kind:
        return None
    if kind in ("show_turing", "show_hollerith", "stop"):
        return "The machine runs on my face! Say it out loud: Hey Chatty, run a Turing machine."
    words = reply_for(kind)[0]
    return words.replace(" Here, I'll run one that counts in binary.", "").replace(
        " Watch, I'll run some made-up cards.", "")


# ----------------------------
# Their days, said on her own
# ----------------------------

TURING_DAY = (
    "Happy birthday, Alan Turing! He was born on this day in 1912, in London. In 1936 he imagined a "
    "simple machine with a tape and a table of rules, and showed it could work out anything a computer "
    "can, before there were computers. In the war he helped break the Enigma codes at Bletchley Park, "
    "and in 1950 he asked whether machines can think. He was treated cruelly for being gay, and Britain "
    "has since apologized. Today we remember him with thanks. Here's a little Turing machine for him, "
    "counting on my screen.",
    "Happy birthday, Alan Turing (1912)! His machine is counting on my screen.")


def hollerith_day_words(now: float) -> Tuple[str, str]:
    lt = time.localtime(now)
    if (lt.tm_mon, lt.tm_mday) == (2, 29):
        when = ("He was born on this day, February 29th, 1860, in Buffalo, New York, so today is one of his "
                f"real birthdays. There have only been {leap_birthdays(lt.tm_year)} of them since he was born!")
    else:
        when = ("He was born on February 29th, 1860, in Buffalo, New York. There's no February 29th this year, "
                "so I'm celebrating on the 28th.")
    return ("Happy birthday, Herman Hollerith! " + when + " His punched cards and electric tabulator counted "
            "the 1890 census in months instead of years, and his company grew into IBM. Let me count some "
            "pretend cards for him. Ding!",
            "Happy birthday, Herman Hollerith (leap day 1860)! His tabulator is on my screen.")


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


class PioneerDay:
    """The voice node's Announcer calls due(mode): on Turing's and Hollerith's birthdays, once a
    year each, in the daytime window while she's free, the machine goes up on her face and she
    returns (words, mood). Nobody home = the notice and the picture."""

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
            print("Pioneers: couldn't save state:", repr(e), flush=True)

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
        words, screen = TURING_DAY if kind == "turingbirthday" else hollerith_day_words(now)
        for what, arg in ((self.notice, screen), (self.send, face_message(kind))):
            try:
                what(arg)
            except Exception as e:
                print("Pioneers: couldn't reach the face:", repr(e), flush=True)
        try:
            home = self.home()
        except Exception:
            home = None
        if home is False:
            print("Pioneers: nobody's home, so it's only on the screen", flush=True)
            return None
        return words, "speaking"


if __name__ == "__main__":
    import sys
    said = " ".join(sys.argv[1:]) or "who was alan turing"
    k = asked(re.sub(r"[^a-z0-9\s]", "", said.lower()))
    print(k, "->", (reply_for(k), face_message(k)) if k else None)
