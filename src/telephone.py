"""
Pass It On: a friendly word game down the node network (Vincent asked for a game of
telephone, then "maybe just make it a friendly game of adding a random word", 2026-12-05).

"Hey Chatty, play telephone" (or "pass it on", "add a word game"): she asks for a short
phrase (or picks her own), then passes it down the line of nodes that are online right
now: Rain, Greenhouse, Lightning, the Word Clock, the Matrix board. Each one slips in ONE
word of its own (Rain likes "soggy", Greenhouse "leafy", Lightning "zappy"...), and at the
end she reads back how it started and how it came home, plus who added what.
The face shows the line as tin cans on a string (telephone_line.py, `phone:` messages).

Nodes that are quiet are skipped. A node that runs scripts/telephone_peer.py picks its own
word over MQTT (telephone_link.py); every other node's word is picked by Chatty, in that
node's style, so the game never waits. Nothing a node sends is said unless it is the same
phrase with exactly one word added, and that word is from the game's own word list. With
no node online she does all their voices. A phrase that sounds private (privacy.py) never
leaves the Pi. All local: no model, no cloud.

Kind Easter eggs: now and then Tiny the cat sneaks onto the line and adds a word too.

Voice: "play telephone", "play telephone with the cat sat on the mat", "pass it on",
"pass this along: pancakes for dinner", "chinese whispers", "what's the telephone game?",
and right after a game "who added what?", "what did it turn into?", "another round".

Settings: CHATTY_TELEPHONE=0 off, CHATTY_TELEPHONE_NODES (rain,greenhouse,lightning,
wordclock,matrix: the order of the line), CHATTY_TELEPHONE_WAIT (4 s a node's own player
gets), CHATTY_TELEPHONE_PAUSE (1.2 s per hop, so you can watch it travel).
Try it: python3 src/telephone.py "the cat sat on the mat"
"""
from __future__ import annotations

import os
import random
import re
import secrets
import time
from typing import Callable, Dict, List, Optional, Sequence, Tuple

ENABLED = os.getenv("CHATTY_TELEPHONE", "1") != "0"
LINE = [n.strip().lower() for n in
        os.getenv("CHATTY_TELEPHONE_NODES", "rain,greenhouse,lightning,wordclock,matrix").split(",")
        if n.strip()]
WAIT = max(0.0, float(os.getenv("CHATTY_TELEPHONE_WAIT", "4")))
PAUSE = max(0.0, float(os.getenv("CHATTY_TELEPHONE_PAUSE", "1.2")))
MAX_START = 10          # words in the starting phrase
MAX_HOPS = 5
MIN_WORDS = 2
FOLLOW_UP = 300         # "who added what?" works for this long after a game
TINY_SHARE = 0.12       # how often Tiny sneaks onto the line

# Each node's own words: kind, a bit silly, and they slip in front of most nouns.
WORDS: Dict[str, Tuple[str, ...]] = {
    "rain": ("soggy", "drizzly", "splashy", "puddly", "misty", "dripping", "rainy", "umbrella"),
    "greenhouse": ("leafy", "sprouting", "juicy", "blooming", "tomato", "crunchy", "green", "sunny"),
    "lightning": ("zappy", "sparkly", "electric", "dazzling", "thundering", "flashy", "zippy", "bright"),
    "wordclock": ("punctual", "ticking", "hourly", "clockwork", "early", "midnight", "prompt", "timely"),
    "matrix": ("glowing", "pixel", "moonlit", "rainbow", "blinking", "neon", "twinkly", "tidal"),
    "tiny": ("fuzzy", "purring", "whiskery", "sleepy", "meow"),
    "": ("cheerful", "wobbly", "fancy", "bouncy", "giggly", "polka", "dancing", "jolly"),
}
VOCAB = frozenset(w for pool in WORDS.values() for w in pool)
TITLES = {"rain": "Rain", "greenhouse": "Greenhouse", "lightning": "Lightning",
          "wordclock": "the Word Clock", "matrix": "the Matrix board", "tiny": "Tiny",
          "chatty": "me"}
LABELS = {"wordclock": "Clock", "greenhouse": "Garden", "chatty": "Chatty"}
STAND_INS = ("rain", "greenhouse", "lightning")
STOP = frozenset("the a an and or but of to in on at by for from with as is are was were be "
                 "it its my your our their his her i you we he she they me us them so this that "
                 "these those very".split())

STARTERS = (
    "the cat wore a hat",
    "pancakes for dinner",
    "the moon likes jazz",
    "a duck went to the library",
    "my socks are dancing",
    "the tomatoes are having a party",
    "please pass the cookies",
    "a robot learned to whistle",
    "the clock ate breakfast",
    "be kind to snails",
)
ASK_LINES = ("Ooh, telephone! Tell me a short phrase to pass along.",
             "Let's pass it on! What should I start with? Keep it short.")
MY_TURN = ("I didn't catch that, so I'll start one.", "Okay, I'll pick the phrase.")
ABOUT = ("It's a friendly word game. I pass a short phrase down the line of nodes, each one slips in "
         "one word of its own, and at the end I read back what it turned into. Say: play telephone.")
_CLOSERS = (
    "That's teamwork!",
    "I think it's better now, honestly.",
    "Somebody check the string on those tin cans!",
    "Five stars for the party line.",
    "I'm framing that one.",
)

_START = re.compile(
    r"\b(?:(?:play|start|lets play|lets do|do|have)(?: a| the)?(?: game of)? (?:telephone game|telephone|"
    r"chinese whispers?|broken telephone|pass it on|add a word)|telephone game|game of telephone|"
    r"chinese whispers?|broken telephone|add a word game|pass it on|pass (?:this|it|a message|a phrase|"
    r"something) (?:along|around|down the line|on))\b")
_PHRASE = re.compile(
    r"\b(?:telephone game|telephone|whispers?|pass it on|add a word game|add a word|along|around|"
    r"down the line|on)\s+(?:with|using|starting with|start with|and say|saying)?\s*(?P<p>.+)$")
_WHAT = re.compile(r"^(?:what|whats|how)\b.*\b(?:telephone game|game of telephone|chinese whispers?|"
                   r"pass it on|play telephone|telephone work|broken telephone)\b")
_WHO = re.compile(r"\b(who added (what|which)|what did (each|every|the) (node|nodes|one)s? (add|say)|"
                  r"who said what|which words did they add|what words did they add|how did it (change|grow))\b")
_AGAIN = re.compile(r"^(?:read (?:it|that) back|say the phrase again|what did it (?:turn into|end up as))$")
_ROUND = re.compile(r"^(?:another round|one more round|lets play another round)$")


def asked(prompt: str, now: Optional[float] = None, last_at: float = 0.0) -> Optional[Tuple[str, str]]:
    """What a normalized request wants: ('play', phrase or ''), ('what', ''), ('who', ''),
    ('again', ''), or None when it isn't about the game. last_at: when the last game ended."""
    if not ENABLED or not prompt:
        return None
    p = re.sub(r"\s+", " ", prompt.strip())
    now = time.time() if now is None else now
    recent = last_at and now - last_at < FOLLOW_UP
    if recent and _WHO.search(p):
        return "who", ""
    if recent and _AGAIN.search(p):
        return "again", ""
    if recent and _ROUND.search(p):
        return "play", ""
    if _WHAT.search(p) and not p.startswith("how about"):
        return "what", ""
    m = _START.search(p)
    if not m:
        return None
    rest = p[m.start():]
    pm = _PHRASE.search(rest)
    phrase = clean_phrase(pm.group("p")) if pm else ""
    return "play", phrase


def clean_phrase(text: str) -> str:
    """A spoken phrase made ready for the game ('' if it's too short to play with)."""
    words = re.sub(r"[^a-z0-9' ]", " ", (text or "").lower()).split()
    while words and words[0] in ("hey", "chatty", "um", "uh", "okay", "ok"):
        words = words[1:]
    words = words[:MAX_START]
    return " ".join(words) if len(words) >= MIN_WORDS else ""


def add_word(words: Sequence[str], node: str, rng: random.Random) -> Tuple[List[str], int, str]:
    """The phrase with one word from the node's pool slipped in.
    Returns (new words, where it went, the word)."""
    pool = [w for w in WORDS.get(node, WORDS[""]) if w not in words] or \
           [w for w in WORDS[""] if w not in words] or list(WORDS[""])
    word = rng.choice(pool)
    # in front of a word of the phrase itself, one that has no added word in front yet if we can
    spots = [i for i, w in enumerate(words) if w not in STOP and w not in VOCAB]
    free = [i for i in spots if not (i and words[i - 1] in VOCAB)]
    at = rng.choice(free or spots) if spots else len(words)
    new = list(words)
    new.insert(at, word)
    return new, at, word


def one_word_added(before: Sequence[str], after: Sequence[str]) -> Optional[Tuple[int, str]]:
    """(where, word) when `after` is `before` with exactly one word from the game's list
    slipped in, else None. This is all a node's own player is allowed to send back."""
    before, after = list(before), list(after)
    if len(after) != len(before) + 1:
        return None
    for i, w in enumerate(after):
        if after[:i] + after[i + 1:] == before:
            if w in VOCAB and w not in before:
                return i, w
    return None


def _say_join(items: List[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def title(node: str) -> str:
    return TITLES.get(node, node.replace("_", " ").replace("-", " ").title())


def label(node: str) -> str:
    return LABELS.get(node, node.replace("_", " ").replace("-", " ").title())[:10]


def face_message(kind: str, players: List[str], words: Sequence[str], added: Sequence[int],
                 start: Sequence[str] = ()) -> str:
    """`phone:<hop>|<labels>|<words>|<added>[|<start>]` (`kind` is the hop number or 'reveal')."""
    def clean(s):
        return re.sub(r"[|:\n]", " ", s)
    msg = (f"phone:{kind}|{','.join(clean(label(p)) for p in players)}|{clean(' '.join(words))}|"
           f"{','.join(str(i) for i in sorted(added))}")
    if kind == "reveal":
        msg += "|" + clean(" ".join(start))
    return msg


class Telephone:
    """One game at a time. The voice node gives it what it needs, so it's easy to test:
    online() lists the nodes online now, link (telephone_link.Link or None) reaches the
    nodes' own players."""

    def __init__(self, online: Callable[[], Sequence[str]] = lambda: (), link=None,
                 rng: Optional[random.Random] = None, clock=time.time, sleep=time.sleep):
        self.online = online
        self.link = link
        self.rng = rng or random.Random()
        self.clock = clock
        self.sleep = sleep
        self.last: Optional[dict] = None    # the last game, in RAM only

    @property
    def last_at(self) -> float:
        return self.last["at"] if self.last else 0.0

    def lineup(self) -> Tuple[List[str], bool]:
        """The nodes on the line, in order, and whether she's doing their voices."""
        try:
            here = {n.lower() for n in self.online()}
        except Exception:
            here = set()
        line = [n for n in LINE if n in here][:MAX_HOPS]
        if not line:
            return list(STAND_INS), True
        return line, False

    def play(self, phrase: str, say: Callable[..., None], face: Callable[[str], None],
             stop: Callable[[], bool] = lambda: False, private: bool = False) -> Optional[dict]:
        """Play one round. say(text, mood) speaks; face(msg) updates her screen.
        Returns the game, or None if it was stopped (a Red Alert came in)."""
        mine = not phrase
        start = (phrase or self.rng.choice(STARTERS)).split()[:MAX_START]
        line, stand_in = self.lineup()
        if self.rng.random() < TINY_SHARE:
            line.insert(self.rng.randint(1, len(line)), "tiny")     # a kind surprise on the line
        players = ["chatty"] + line
        game = secrets.token_hex(4)
        names = _say_join([title(n) for n in line if n != "tiny"])
        if stand_in:
            intro = f"The nodes are napping, so I'll do their voices: {names}."
        elif private:
            intro = f"That sounds private, so it stays on my Pi. I'll do the voices for {names}."
        else:
            intro = f"Passing it down the line to {names}."
        if mine:
            intro = f"Here's mine: {' '.join(start)}. " + intro
        face(face_message("0", players, start, ()))
        say(intro)
        words, added, hops = list(start), [], []
        for i, node in enumerate(line, 1):
            if stop():
                return None
            new = None
            own = False
            if (self.link is not None and node != "tiny" and not stand_in and not private
                    and self.link.has_player(node)):
                got = self.link.pass_to(node, game, i, words, WAIT)
                check = one_word_added(words, got) if got else None
                if check:
                    new, at, word, own = list(got), check[0], check[1], True
            if new is None:
                new, at, word = add_word(words, node, self.rng)
            added = [a + 1 if a >= at else a for a in added] + [at]
            words = new
            hops.append({"node": node, "word": word, "own": own})
            face(face_message(str(i), players, words, added))
            self.sleep(PAUSE)
        if stop():
            return None
        face(face_message("reveal", players, words, added, start))
        say(f"It started as: {' '.join(start)}.")
        say(f"And it came home as: {' '.join(words)}!", "mischief_talk")
        say(self.credits(hops) + " " + self.rng.choice(_CLOSERS))
        self.last = {"start": start, "end": words, "hops": hops, "at": self.clock(),
                     "players": players, "added": added}
        return self.last

    @staticmethod
    def credits(hops: List[dict]) -> str:
        text = _say_join([f"{title(h['node'])} added {h['word']}" for h in hops]) + "."
        text = text[:1].upper() + text[1:]
        if any(h["node"] == "tiny" for h in hops):
            text += " Yes, Tiny sneaked onto the line."
        return text

    def who_added(self) -> str:
        if not self.last:
            return "We haven't played yet. Say: play telephone."
        own = [title(h["node"]) for h in self.last["hops"] if h["own"]]
        text = self.credits(self.last["hops"])
        if own:
            text += f" {_say_join(own)} picked {'its' if len(own) == 1 else 'their'} own word over the network."
        return text

    def again(self) -> str:
        if not self.last:
            return "We haven't played yet. Say: play telephone."
        return (f"It started as: {' '.join(self.last['start'])}. "
                f"And it came home as: {' '.join(self.last['end'])}.")


if __name__ == "__main__":
    import sys
    t = Telephone(online=lambda: LINE, sleep=lambda s: None)
    t.play(clean_phrase(" ".join(sys.argv[1:])), say=lambda text, mood="speaking": print("Chatty:", text),
           face=lambda m: print("  face:", m))
