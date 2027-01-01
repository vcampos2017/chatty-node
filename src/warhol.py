"""
Andy Warhol's birthday and "15 minutes of fame" (2027-01-01, Vincent asked, with free rein).

On August 6 (Warhol was born on August 6, 1928, in Pittsburgh) she wishes him a happy
birthday once, in the daytime while she's free, and hands out 15 minutes of fame: one of
the nodes that's online (now and then Tiny the cat) becomes the star. Her face turns into
four pop art prints of herself in loud flat colors, with a theater marquee in the middle:
"FAMOUS FOR 15 MINUTES / RAIN GAUGE / 14:59 to go" (face message `pop:900:RAIN GAUGE`,
drawn by pop_art.py). Nobody home = the notice and the marquee, no words.

Honest about the quote (her honesty rule): the line "In the future, everybody will be
world-famous for fifteen minutes" was printed under Warhol's name in the catalog of his
1968 show at the Moderna Museet in Stockholm, but nobody is sure he said it first. The
photographer Nat Finkelstein said it came out of a joke between them ("Yeah, about 15
minutes, Andy"), and the art critic Blake Gopnik, who wrote a big Warhol biography, thinks
the museum's curator Pontus Hulten may have written it. In his 1979 book "Andy Warhol's
Exposures" Warhol said he was bored with that line; his new one was "In fifteen minutes
everybody will be famous." So she says "or so the story goes" and tells that part too.

What you might say (after words.normalize):
  "Who was Andy Warhol?", "tell me about Andy Warhol", "tell me more"  -> a Warhol fact
  "What is pop art?"                                  -> what pop art is (+ the portrait)
  "15 minutes of fame", "did Warhol really say that?" -> the quote, honestly
  "When is Andy Warhol's birthday?"                   -> August 6, 1928
  "Give me my 15 minutes of fame", "make me famous"   -> YOU on the marquee, 15 minutes
  "Make the rain gauge famous", "make Tiny famous"    -> that star instead
  "Paint yourself like Warhol", "pop art portrait"    -> the four prints for a minute
  "That's enough fame" / "end the spotlight"          -> the marquee comes down
CHATTY_WARHOL=0 turns it all off; CHATTY_WARHOL_TIME (11:00) + _WINDOW (540 min) is when the
birthday line may come; kept in warhol.json. Try: python3 src/warhol.py "make me famous" (or --birthday)
"""
from __future__ import annotations

import json
import os
import random
import re
import time
from pathlib import Path
from typing import Callable, List, Optional, Tuple

ENABLED = os.getenv("CHATTY_WARHOL", "1") != "0"
_TIME = os.getenv("CHATTY_WARHOL_TIME", "11:00").strip()
WINDOW = int(os.getenv("CHATTY_WARHOL_WINDOW", "540") or 540)
STATE_FILE = Path(os.getenv("CHATTY_WARHOL_STATE",
                            os.path.expanduser("~/.local/share/chatty/warhol.json")))
BIRTHDAY = (8, 6)
FAME_SECONDS = 15 * 60
PORTRAIT_SECONDS = 60

# who can be famous: words you might say -> (what the marquee says, how she says it)
STARS = {
    "rain": ("RAIN GAUGE", "the rain gauge"),
    "greenhouse": ("GREENHOUSE", "the greenhouse"),
    "lightning": ("LIGHTNING", "the lightning node"),
    "wordclock": ("WORD CLOCK", "the word clock"),
    "matrix": ("MATRIX CLOCK", "the Matrix clock"),
    "tiny": ("TINY", "Tiny the cat"),
    "chatty": ("CHATTY", "me"),
}
STAR_WORDS = [("rain", r"rain( gauge| node)?"), ("greenhouse", r"greenhouse( node)?"),
              ("lightning", r"lightning( node)?"), ("wordclock", r"word ?clock( node)?"),
              ("matrix", r"matrix( clock| node)?"), ("tiny", r"tiny( the cat)?|the cat"),
              ("chatty", r"yourself|you")]
NODES = ("rain", "greenhouse", "lightning", "wordclock", "matrix")

WARHOL = re.compile(r"\b(andy )?warhol(s)?\b")
FIFTEEN = r"(15|fifteen) minutes"
QUOTE = re.compile(FIFTEEN + r" of fame|\bfamous for " + FIFTEEN + r"|\bworld famous\b")
WHO = re.compile(r"\b(who (was|is)|tell me about|about|fun fact|facts?|tell me more|more about|another)\b")
POP_ART = re.compile(r"\bwhat (is|was|s) pop art\b|\bwhats pop art\b|\bexplain pop art\b")
PORTRAIT = re.compile(r"\b(pop art (portrait|picture|face|selfie|yourself|me)|paint (yourself|me|a portrait) like"
                      r"|do a warhol|go pop art|pop art mode|be pop art|show me pop art|warhol (yourself|me|portrait))\b")
ME = re.compile(r"\b(give me|i want|i get|where are|wheres) my " + FIFTEEN +
                r"|\bmake me (famous|a star)\b|\bi want to be famous\b|\bmake me world famous\b")
GIVE = re.compile(r"\b(make|give) (?P<who>.+?) (famous|a star|(its|their|his|her) " + FIFTEEN + r")\b")
BIRTHDAY_Q = re.compile(r"\b(when (is|was) (andy )?warhols? (birthday|born)|when was (andy )?warhol born"
                        r"|(andy )?warhols birthday)\b")
ENOUGH = re.compile(r"\b(thats enough fame|enough fame|end (my|the) (fame|spotlight|" + FIFTEEN + r")"
                    r"|stop (the|my) (spotlight|fame)|no more fame|turn off (the )?(spotlight|marquee|pop art))\b")

FACTS = [
    "Andy Warhol was born Andrew Warhola on August 6th, 1928, in Pittsburgh. His parents had come "
    "from a little village in what is now Slovakia.",
    "Before he was a famous artist, Andy Warhol drew ads in New York in the 1950s. He was known "
    "for his whimsical drawings of shoes.",
    "In 1962 Andy Warhol showed 32 paintings of Campbell's soup cans, one for each flavor the "
    "company sold then. People argued about whether soup could be art. That was kind of the point.",
    "Andy Warhol made his paintings with silkscreens: a photo printed onto canvas with bright "
    "ink, repeated again and again, like cans on a supermarket shelf.",
    "Andy Warhol's studio in New York was called the Factory, and for a while its walls were "
    "covered in silver foil.",
    "Andy Warhol didn't stop at paintings: he made films, started Interview magazine in 1969, and "
    "designed a famous album cover with a banana on it.",
    "There's a whole museum for Andy Warhol in his hometown, Pittsburgh. It opened in 1994.",
]
QUOTE_LINES = [
    "The line goes: in the future, everybody will be world-famous for 15 minutes. It was printed "
    "under Andy Warhol's name in the catalog for his 1968 show in Stockholm. But honestly, nobody's "
    "sure he said it first. A photographer friend, Nat Finkelstein, said it came out of a joke between "
    "them, and a Warhol biographer thinks the museum's curator may have written it. By 1979 Warhol said he was "
    "bored with that line. His new one was: in 15 minutes, everybody will be famous.",
    "Andy Warhol is famous for saying everybody will be world-famous for 15 minutes. Or so the story "
    "goes! It first showed up in a 1968 museum catalog in Stockholm, and who really said it first is "
    "still an art-world mystery: a photographer friend and the museum's curator have both been given "
    "the credit. Warhol himself later joked that he was bored with the line.",
]
POP_ART_LINE = ("Pop art started in the 1950s, in Britain and the United States. Artists painted "
                "everyday things, like comic strips, soup cans and ads, in bright, flat colors, and "
                "asked: why can't that be art? Andy Warhol became its biggest star. Here, I'll show you.")
BIRTHDAY_LINE = "Andy Warhol was born on August 6th, 1928, in Pittsburgh, Pennsylvania."
PORTRAIT_LINES = [
    "One pop art portrait, coming up! Four of me, four colors. No soup cans were harmed.",
    "Hold still... and print! Four of me, in my loudest colors.",
]
ME_LINES = [
    "You got it! Lights, camera... you! For the next 15 minutes, you are the most famous person in "
    "this house. I'll keep the clock.",
    "Ladies and gentlemen, the star of the show! Your 15 minutes of fame start now. Wave to your fans.",
]
STAR_LINES = [
    "Ladies and gentlemen... {who}! Famous for 15 minutes, starting now.",
    "Roll out the red carpet for {who}! 15 minutes of fame, on the clock.",
]
TINY_LINE = "Tiny is famous for the next 15 minutes. Honestly, Tiny acts like that every day."
SELF_LINE = ("Me? Oh, stop it. Okay, just for 15 minutes. Four of me, one marquee. Andy would've "
             "wanted it that way. Or so the story goes.")
ENOUGH_LINES = ["And scene! Thank you, thank you. Back to regular fame.",
                "The marquee goes dark. Everybody was wonderful."]
CHEERS = {
    "rain": "Take a bow, rain gauge. Every drop you ever counted, counted.",
    "greenhouse": "Take a bow, greenhouse. The tomatoes are your biggest fans.",
    "lightning": "Take a bow, lightning node. You've been watching the sky for all of us.",
    "wordclock": "Take a bow, word clock. You were right on time for this.",
    "matrix": "Take a bow, Matrix clock. You're already glowing.",
    "tiny": "Tiny will accept the applause from a sunny spot on the floor.",
}


def _star_for(text: str) -> Optional[str]:
    for key, pat in STAR_WORDS:
        if re.fullmatch(r"(the |our |my )?(" + pat + r")", text.strip()):
            return key
    return None


def asked(prompt: str) -> Optional[Tuple[str, str]]:
    """(kind, star) or None. Kinds: fact, quote, popart, birthday, portrait, famous, enough."""
    t = (prompt or "").lower()
    if not ENABLED or not t:
        return None
    if ENOUGH.search(t):
        return "enough", ""
    if ME.search(t):
        return "famous", "you"
    m = GIVE.search(t)
    if m:
        star = _star_for(m.group("who"))
        if star:
            return "famous", star
    if PORTRAIT.search(t):
        return "portrait", ""
    if POP_ART.search(t):
        return "popart", ""
    if BIRTHDAY_Q.search(t):
        return "birthday", ""
    if QUOTE.search(t) or (WARHOL.search(t) and re.search(r"\b(say|said|quote|line)\b", t)):
        return "quote", ""
    if WARHOL.search(t) and (WHO.search(t) or t.strip() in ("andy warhol", "warhol")):
        return "fact", ""
    return None


_last: dict = {}


def _pick(name: str, lines: list, rng) -> str:
    """A random line, never the same one twice in a row."""
    choices = [x for x in lines if x != _last.get(name)] or lines
    line = rng.choice(choices)
    _last[name] = line
    return line


def is_birthday(now: float) -> bool:
    return time.localtime(now)[1:3] == BIRTHDAY


def face_message(kind: str, star: str = "") -> Optional[str]:
    """What goes to the face for this answer (None = leave the face alone)."""
    if kind == "enough":
        return "pop:off"
    if kind in ("portrait", "popart"):
        return f"pop:{PORTRAIT_SECONDS}"
    if kind == "famous":
        label = "YOU" if star == "you" else STARS.get(star, (star.upper(), ""))[0]
        return f"pop:{FAME_SECONDS}:{label}"
    return None


def reply_for(kind: str, star: str = "", now: Optional[float] = None, rng=random) -> Tuple[str, str]:
    """(what she says, mood)."""
    now = time.time() if now is None else now
    note = " And happy birthday, Andy: he was born on this day in 1928!" if is_birthday(now) else ""
    if kind == "quote":
        return _pick("quote", QUOTE_LINES, rng) + note, "speaking"
    if kind == "popart":
        return POP_ART_LINE, "speaking"
    if kind == "birthday":
        return BIRTHDAY_LINE + (" That's today!" if is_birthday(now) else ""), "speaking"
    if kind == "portrait":
        return _pick("portrait", PORTRAIT_LINES, rng), "mischief_talk"
    if kind == "enough":
        return _pick("enough", ENOUGH_LINES, rng), "speaking"
    if kind == "famous":
        if star == "you":
            return _pick("me", ME_LINES, rng), "love_talk"
        if star == "tiny":
            return TINY_LINE, "tiny_talk"
        if star == "chatty":
            return SELF_LINE, "mischief_talk"
        who = STARS.get(star, (star, star))[1]
        return _pick("star", STAR_LINES, rng).format(who=who) + " " + CHEERS.get(star, ""), "speaking"
    return _pick("fact", FACTS, rng) + note, "speaking"


def answer(text: str) -> Optional[str]:
    """Text-only answer for the message door and quiet panel questions (no face show)."""
    got = asked(re.sub(r"[^a-z0-9\s]", "", (text or "").lower()))
    if not got:
        return None
    if got[0] in ("famous", "portrait", "enough"):
        return "Fame is handed out in person! Say it out loud: Hey Chatty, make me famous."
    return reply_for(*got)[0]


# ----------------------------
# His birthday, said on her own
# ----------------------------

def birthday_line(star: str, rng=random) -> Tuple[str, str]:
    """(spoken, face notice) for August 6."""
    who = STARS[star][1]
    spoken = ("Happy birthday, Andy Warhol! He was born on this day in 1928, in Pittsburgh, and he "
              "turned soup cans and movie stars into bright, repeating pop art. He's famous for saying "
              "that in the future, everybody will be world-famous for 15 minutes. Or so the story goes: "
              "nobody's quite sure he said it first. Either way, today it comes true around here. For "
              f"the next 15 minutes, the most famous one in the house is... {who}! " + CHEERS.get(star, ""))
    screen = f"Happy birthday, Andy Warhol (1928)! {STARS[star][0].title()} is famous for 15 minutes."
    return spoken.strip(), screen


def pick_star(online: List[str], rng=random) -> str:
    """One of the nodes that's online (Tiny now and then, and whenever nobody is)."""
    here = [n for n in online if n in NODES]
    if not here or rng.random() < 1 / 6:
        return "tiny"
    return rng.choice(here)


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


class WarholDay:
    """The voice node's Announcer calls due(mode): on August 6, once a year, in the daytime
    window while she's free, a node gets its 15 minutes and she returns (words, mood)."""

    def __init__(self, online: Callable[[], List[str]] = lambda: [],
                 home: Callable[[], Optional[bool]] = lambda: None,
                 notice: Callable[[str], None] = _face_notice, send: Callable[[str], None] = _face_send,
                 clock: Callable[[], float] = time.time, start: Callable[[], Optional[int]] = _start_minute,
                 state_file: Path = STATE_FILE, rng=random):
        self.online, self.home, self.notice, self.send = online, home, notice, send
        self.clock, self.start, self.state_file, self.rng = clock, start, state_file, rng
        try:
            self._done = list(json.loads(self.state_file.read_text()).get("done", []))[-3:]
        except Exception:
            self._done = []

    def _save(self, key: str) -> None:
        self._done = (self._done + [key])[-3:]
        try:
            import storage
            storage.save_json(self.state_file, {"done": self._done})
        except Exception as e:
            print("Warhol: couldn't save state:", repr(e), flush=True)

    def due(self, mode: str, now: Optional[float] = None) -> Optional[Tuple[str, str]]:
        if not ENABLED or mode != "sleep":
            return None
        now = self.clock() if now is None else now
        start = self.start()
        if not is_birthday(now) or start is None:
            return None
        lt = time.localtime(now)
        key = str(lt.tm_year)
        since = lt.tm_hour * 60 + lt.tm_min - start
        if key in self._done or not 0 <= since < WINDOW or _is_night(now):
            return None
        self._save(key)
        try:
            online = list(self.online() or [])
        except Exception:
            online = []
        star = pick_star(online, self.rng)
        words, screen = birthday_line(star, self.rng)
        for what, arg in ((self.notice, screen), (self.send, face_message("famous", star))):
            try:
                what(arg)
            except Exception as e:
                print("Warhol: couldn't reach the face:", repr(e), flush=True)
        try:
            home = self.home()
        except Exception:
            home = None
        if home is False:
            print("Warhol: nobody's home, so the fame is only on the screen", flush=True)
            return None
        return words, "love_talk"


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["--birthday"]:        # what she'd say on August 6 (nothing is sent)
        print(birthday_line(pick_star(list(NODES)))[0])
        sys.exit(0)
    said = " ".join(sys.argv[1:]) or "give me my 15 minutes of fame"
    got = asked(re.sub(r"[^a-z0-9\s]", "", said.lower()))
    print(got, "->", (reply_for(*got), face_message(*got)) if got else None)
