"""Heteronyms: words spelled the same but said differently ("close the door" / "the storm is close").

Piper reads words through espeak-ng, which already gets many of these right from the words around
them ("I live here" / "live music", "to record" / "a record", "I object" / "an object"). It got these
wrong when checked with espeak-ng (en-us) on 2026-12-16, and some are in her own lines:

  "It's wind-down time" (said like the weather), "Close the windows!" (said like "close by"),
  "I read it yesterday" (said "reed"), "made of lead" ("leed"), "excuse me" (the noun),
  "Tiny looks content" (the noun), "tear it apart" (crying), "separate the eggs" / "estimate the
  cost" (said like the adjective), "she dove in" (the bird), "caught a bass" (the guitar).

So before speaking, those words are respelled the way they sound in that sentence ("wined down",
"cloze the windows", "I red it yesterday"). Small word-pattern rules only: no model, no cloud,
a fraction of a millisecond on the Pi. Only the words sent to Piper change; the screen, panel and
logs keep the real spelling. A rule fires only where the meaning is clear from the next or previous
word; anything unsure is left to espeak, which is usually right.

CHATTY_HETERONYMS=0 turns it off.
Try it:  python3 src/heteronyms.py "Close the windows, the storm is close."
Hear it: python3 src/heteronyms.py --say "I read it yesterday."   (with chatty-voice stopped)
"""
from __future__ import annotations

import os
import re
import sys
from typing import Callable, List, Tuple

ON = os.getenv("CHATTY_HETERONYMS", "1").strip().lower() not in ("0", "off", "no", "false")

# The respellings. Each was checked with espeak-ng (the phonemizer Piper uses) to give the sound
# on the right, e.g. `espeak-ng -v en-us -q --ipa "cloze the door"`.
SAY = {
    "wind": "wined",       # waɪnd: wind a clock, wind down
    "wound": "wownd",      # waʊnd: wound up (not an injury)
    "close": "cloze",      # kloʊz: close the door
    "read": "red",         # rɛd: past tense
    "lead": "led",         # lɛd: the metal
    "excuse": "excuze",    # ɛkskjuːz: excuse me
    "content": "contentt",  # kənˈtɛnt: happy, satisfied
    "tear": "tair",        # tɛɹ: rip
    "dove": "doave",       # doʊv: dived
    "bass": "bas",         # bæs: the fish
    "bow": "bough",        # baʊ: take a bow
    "minute": "my-newt",   # maɪˈnuːt: very small
}
# -ate words said "-ayt" as verbs ("separate the eggs") and "-it" otherwise ("a separate room").
ATE_VERBS = ("separate", "estimate", "approximate", "moderate", "alternate", "duplicate",
             "graduate", "advocate", "associate", "delegate", "articulate", "deliberate",
             "elaborate", "designate", "animate")

OBJ = r"(?:the|a|an|it|them|him|her|me|us|my|your|his|its|our|their|this|that|these|those|all|every|each|some|any)"
MODAL = r"(?:to|will|'ll|would|'d|can|could|should|must|might|may|shall|please|don't|didn't|doesn't|do|does|did|let's|let|never|always|just|then|and|or|i|you|we|they)"
SENT_START = r"(?:^|(?<=[.!?:;]\s)|(?<=[.!?:;]\s\s)|(?<=\n)|(?<=[\"(]))"

Rule = Tuple["re.Pattern[str]", Callable[["re.Match[str]"], str]]


def _case(old: str, new: str) -> str:
    """The respelling with the original's capital letters (READ -> RED, Read -> Red)."""
    if old.isupper() and len(old) > 1:
        return new.upper()
    if old[:1].isupper():
        return new[:1].upper() + new[1:]
    return new


def _rule(pattern: str, word_group: str = "w") -> Rule:
    """A regex whose named group `w` is the word to respell (by its lower-case spelling)."""
    rx = re.compile(pattern, re.I)

    def swap(m: "re.Match[str]") -> str:
        start, end = m.span(word_group)
        word = m.group(word_group)
        new = _case(word, SAY.get(word.lower(), word))
        a, b = m.span()
        return m.string[a:start] + new + m.string[end:b]
    return rx, swap


RULES: List[Rule] = [
    # wind (a clock, down, up): "wind-down", "Hey Chatty, wind down", "wind the clock"
    _rule(r"\b(?P<w>wind)(?=[- ](?:down|up)\b(?![- ](?:here|there|north|south|east|west|from)\b))"),
    _rule(r"(?:" + SENT_START + r"|\b" + MODAL + r"\s+)(?P<w>wind)(?=\s+" + OBJ + r"\b)"),
    # wound up / wound down / wound the clock (past of wind)
    _rule(r"\b(?P<w>wound)(?=[- ](?:up|down)\b|\s+(?:it|them|the\s+(?:clock|watch|spring|string|rope|yarn|thread)))"),
    # close (the door): followed by an object, not "so close the ..." / "close to"
    _rule(r"(?<!\bso )(?<!\btoo )(?<!\bas )(?<!\bvery )(?<!\bhow )(?<!\bpretty )(?<!\bquite )"
          r"(?<!\breally )\b(?P<w>close)(?=\s+(?:" + OBJ[3:-1] + r"|down|out|off|windows?|doors?|tabs?|everything|shop)\b)"),
    # lead the metal
    _rule(r"\b(?P<w>lead)(?=[- ]?(?:paint|pipes?|poisoning|pencils?|weights?|shot|aprons?|acid|based|free|"
          r"crystal|levels?|exposure|sinkers?|bullets?|ore|balloon|sheet|flashing|solder)\b)"),
    _rule(r"\b(?:made of|full of|heavy as|of pure|pencil|unleaded|leaded|of the)\s+(?P<w>lead)(?=\s*(?:[.,!?;:)]|$|\s+(?:and|or|in|is|was)\b))"),
    _rule(r"\b(?P<w>lead)(?=\s+in\s+(?:the\s+|your\s+|our\s+)?(?:water|paint|pipes?|soil|gas|gasoline|blood)\b)"),
    # excuse me / us / the mess (the verb), not "no excuse" / "an excuse"
    _rule(r"(?<!\bno )(?<!\ban )(?<!\bthe )(?<!\bgood )(?<!\bbad )(?<!\bany )(?<!\bmy )(?<!\byour )"
          r"(?<!\bthat )(?<!\blame )(?<!\bperfect )\b(?P<w>excuse)(?=\s+(?:me|us|him|her|them|yourself|myself|ourselves|my|the|this|our)\b)"),
    # content = happy: "I'm content", "Tiny looks content"
    _rule(r"\b(?:'m|am|'re|are|is|'s|was|were|be|been|being|feel|feels|felt|feeling|seem|seems|seemed|"
          r"look|looks|looked|stay|stays|so|quite|very|perfectly|truly|more|most|happy and|perfectly)\s+"
          r"(?P<w>content)\b(?!\s+(?:creators?|warnings?|filters?|policy|policies|types?|marketing|moderation|"
          r"management|strategy|area|page|pages|is|are|was)\b)"),
    _rule(r"\b(?P<w>content)(?=\s+to\s+(?:sit|stay|be|wait|watch|let|just|nap|listen|rest)\b)"),
    # tear = rip: "tear it apart", "wear and tear", "to tear"
    _rule(r"\b(?P<w>tear)(?=\s+(?:apart|open|off|out|down|into|through|it|them|the|this|that|a\s+hole|at)\b)"),
    _rule(r"\b(?:wear and|to|don't|didn't|will|'ll|can|could|would|might|not)\s+(?P<w>tear)\b(?!\s+(?:up|of|in|from|fell|rolled|ran|drop|drops)\b)"),
    # dove = dived: "she dove in", not "a dove in the tree"
    _rule(r"\b(?:i|he|she|we|they|you|it|then|and|tiny|cat|someone|everyone)\s+(?P<w>dove)"
          r"(?=\s+(?:in|into|under|off|for|down|deep|headfirst|right|straight|back|onto|after|through|out)\b)"),
    # bass the fish
    _rule(r"\b(?:largemouth|smallmouth|striped|sea|spotted|rock|white|caught a|catch a|caught|catch|"
          r"fishing for|fish for|a big)\s+(?P<w>bass)\b"),
    _rule(r"\b(?P<w>bass)(?=\s+(?:fishing|boat|lures?|pond|fish|fillets?)\b)"),
    # bow = bend: "take a bow", "bow down"
    _rule(r"\b(?:take a|took a|takes a|taking a)\s+(?P<w>bow)\b"),
    _rule(r"\b(?P<w>bow)(?=\s+(?:down|to|before)\b)(?<!\ba bow)"),
    # minute = tiny
    _rule(r"\b(?P<w>minute)(?=\s+(?:details?|amounts?|particles?|differences?|traces?|fractions?|"
          r"quantities|quantity|changes|cracks?|specks?)\b)"),
]

# read: past tense when the sentence says it happened before ("I read it yesterday"), after "was /
# were / been / being / is / are / be" ("it was read aloud"), or after he/she/it ("she read the note":
# the present would be "reads"). "Have read" espeak already gets.
_READ = re.compile(r"\bread\b", re.I)
_PAST_WORDS = re.compile(r"\b(yesterday|ago|last\s+(?:night|week|month|year|time|summer|winter|spring|fall|"
                         r"weekend|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|already|"
                         r"earlier\s+today|the\s+other\s+day|back\s+in|when\s+i\s+was)\b", re.I)
_NOT_PAST = re.compile(r"\b(?:to|will|'ll|would|'d|can|could|should|must|might|may|shall|did|didn't|do|does|"
                       r"don't|doesn't|let's|let|please|gonna|wanna|help|make|i'll|you'll|me|him|her|them|us|"
                       r"not|cannot|can't|couldn't|won't|wouldn't|shouldn't)\s+$|"
                       r"\b(?:did|didn't|do|don't|does|doesn't|will|won't|would|can|could|should)\s+\w+\s+$", re.I)
_BE_BEFORE = re.compile(r"\b(?:was|were|been|being|is|are|be|got|well|widely|newly|proof)[- ]$", re.I)
_PRONOUN_BEFORE = re.compile(r"\b(?:he|she|it)\s+(?:just\s+|already\s+|then\s+|also\s+|once\s+)?$", re.I)
_ASK_BEFORE = re.compile(r"\b(?:will|would|can|could|should|did|does|do|must|might|may|make|makes|made|let|lets|help|"
                         r"helps|have|has|had|watch|watched|hear|heard|see|saw|to|'ll|'d)\s+(?:he|she|it)\s+(?:\w+\s+)?$", re.I)
_SENTENCES = re.compile(r"[^.!?\n]+[.!?]*\s*|\n")


def _fix_read(text: str) -> str:
    out = []
    for sentence in _SENTENCES.findall(text):
        if "read" not in sentence.lower():
            out.append(sentence)
            continue
        past_time = bool(_PAST_WORDS.search(sentence))
        pieces, last = [], 0
        for m in _READ.finditer(sentence):
            before = sentence[:m.start()]
            stripped = before.strip(" \t\"'(,")
            first_word = not stripped or stripped.endswith(":")  # "Read me the news." is a request
            past = bool(_BE_BEFORE.search(before)) or (
                bool(_PRONOUN_BEFORE.search(before)) and not _ASK_BEFORE.search(before)) or (
                past_time and not first_word and not _NOT_PAST.search(before))
            if past:
                pieces.append(sentence[last:m.start()] + _case(m.group(0), SAY["read"]))
                last = m.end()
        pieces.append(sentence[last:])
        out.append("".join(pieces))
    return "".join(out)


def _fix_ate(text: str) -> str:
    def swap(m: "re.Match[str]") -> str:
        word = m.group("w")
        return m.group(0).replace(word, _case(word, word[:-3] + "ayt"), 1)
    pattern = r"\b(?P<w>" + "|".join(ATE_VERBS) + r")(?=\s+" + OBJ + r"\b)"
    return re.sub(pattern, swap, text, flags=re.I)


def fix(text: str) -> str:
    """The text with heteronyms respelled the way they sound here. Unsure words are left alone."""
    if not ON or not text:
        return text
    for rx, swap in RULES:
        text = rx.sub(swap, text)
    text = _fix_read(text)
    return _fix_ate(text)


# The Easter egg: "Hey Chatty, what's a heteronym?" Her own lines, and a little test of the rules.
DEMO = ("A heteronym is a word that's spelled the same but said two ways. Listen: "
        "Please close the windows, the storm is close. "
        "I read the forecast yesterday, and I'll read it again tomorrow. "
        "And Tiny? Tiny looks content, curled up on the warmest spot, which is the best content I know.")
_ASKED = re.compile(r"\b(heteronyms?|homographs?)\b|\bwords? (that are )?spelled the same but (said|pronounced) "
                    r"differently\b", re.I)


def handle(text: str) -> str | None:
    """Her local answer to "what's a heteronym?" / "say some heteronyms", else None."""
    return DEMO if _ASKED.search(text or "") else None


if __name__ == "__main__":
    args = sys.argv[1:]
    say = bool(args) and args[0] == "--say"
    if say:
        args = args[1:]
    for line in args or [DEMO, "It's wind-down time.", "Hey Chatty, wind down.", "I read it yesterday.",
                         "The pipes are made of lead.", "Excuse me, I'm content."]:
        print(line)
        print("  ->", fix(line))
        if say:
            import tts_piper
            tts_piper.speak(line)
