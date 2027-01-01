"""Turn-taking: when Chatty keeps listening after she talks, so a conversation flows.

Vincent (2026-12-30): "she says what's up, waits for me, nothing, goes dark", and the talk
felt choppy: after every answer she went back to sleep, so even her own questions ("How
about you?") needed "Hey Chatty" before you could answer them.

- She asked you something (her reply ends in "?"): she keeps listening for
  CHATTY_ASKED_SECONDS (8) with her listening chime, no name needed.
- Any other answer: a short, quiet follow-up window, CHATTY_FOLLOWUP_SECONDS (5; 0 = off),
  no chime, so "what about tomorrow?" just works.
- TV guards for those follow-ups: only short replies count (CHATTY_FOLLOWUP_MAX_WORDS, 12),
  a lone filler word ("uh", "the") is ignored, and anything that doesn't fit is dropped
  quietly (no "I couldn't catch that" to the TV).
- No follow-up after a goodbye, goodnight or "never mind", for panel questions, or when
  the next step already listens (a yes/no question, "Hey Chatty" again).
- After her greeting ("What's up?"): if she heard sound or the start of words but nothing
  she could make out, she asks once "Sorry, I didn't catch that. Say it again?" instead of
  going dark (CHATTY_RETRY_LISTEN=0 off). Silence still ends quietly, as before.

Pure Python: the voice node calls these; tests run them on a computer.
"""
import os
import re
from typing import Iterable, Optional, Tuple

FOLLOWUP_SECONDS = float(os.getenv("CHATTY_FOLLOWUP_SECONDS", "5"))
ASKED_SECONDS = float(os.getenv("CHATTY_ASKED_SECONDS", "8"))
FOLLOWUP_MAX_WORDS = int(os.getenv("CHATTY_FOLLOWUP_MAX_WORDS", "12"))
RETRY_LISTEN = os.getenv("CHATTY_RETRY_LISTEN", "1") != "0"

RETRY_LINES = [
    "Sorry, I didn't catch that. Say it again?",
    "Hmm, I missed that. One more time?",
    "I didn't quite get that. Try again?",
]

# a lone word like this in a follow-up window is the room, not a question
NOISE_WORDS = {"the", "a", "an", "uh", "um", "huh", "hmm", "mm", "oh", "and", "i", "it", "of",
               "to", "in", "so", "but", "hey"}

_ASKS = re.compile(r"\?\s*[\"')\]]*\s*$")


def asks_back(said: str) -> bool:
    """Her last words end in a question, so it's your turn."""
    return bool(said) and bool(_ASKS.search(said.strip()))


def window(said: str, ends_talk: bool = False, panel: bool = False,
           followup_seconds: Optional[float] = None,
           asked_seconds: Optional[float] = None) -> Tuple[float, bool]:
    """How long to keep listening after she spoke: (seconds, asked).
    asked = she asked a question (chime, longer). (0, False) = back to sleep."""
    follow = FOLLOWUP_SECONDS if followup_seconds is None else followup_seconds
    asked = ASKED_SECONDS if asked_seconds is None else asked_seconds
    if panel or ends_talk or not said:
        return 0.0, False
    if asks_back(said) and asked > 0:
        return asked, True
    if follow > 0:
        return follow, False
    return 0.0, False


def is_goodbye(said: str, goodbye_lines: Iterable[str]) -> bool:
    """She just said one of her goodbye lines: the talk is over."""
    s = _plain(said)
    return bool(s) and any(s == _plain(g) for g in goodbye_lines)


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9' ]+", " ", (text or "").lower()).split())


def followup_fits(prompt: str, ran_long: bool = False, max_words: Optional[int] = None) -> bool:
    """Words heard in a follow-up window (no name said): a short real reply, not the TV."""
    limit = FOLLOWUP_MAX_WORDS if max_words is None else max_words
    p = (prompt or "").strip()
    if ran_long or not p or p in NOISE_WORDS:
        return False
    return len(p.split()) <= limit


# a sound in the room this much louder than its quietest moment is someone talking
LOUD_MIN = float(os.getenv("CHATTY_RETRY_LOUD", "400"))     # 16-bit RMS
LOUD_OVER_FLOOR = 4.0


def heard_sound(peak: float, floor: float, loud_min: Optional[float] = None) -> bool:
    """Loudest 16-bit RMS in the window stood well above the room's quietest moment."""
    least = LOUD_MIN if loud_min is None else loud_min
    return peak >= least and peak >= LOUD_OVER_FLOOR * max(floor, 1.0)


def should_retry(heard_something: bool, retried: bool, followup: bool) -> bool:
    """After her greeting nobody's question came through: ask once more, but only if she
    heard something (a mumble, a cut-off start), never into silence or a follow-up."""
    return RETRY_LISTEN and heard_something and not retried and not followup


# ---------- thinking out loud (2027-01-01) ----------
# Before the Pi model thinks she names her brain once per conversation ("Let me run that
# through my local brain."); after that a short "Hmm, let me think." will do, unless the
# brain changed. If the model is still busy after CHATTY_STILL_THINKING seconds (12; 0 off)
# she says one "Still thinking. Hang on." so the quiet doesn't feel like she left.
STILL_THINKING_SECONDS = float(os.getenv("CHATTY_STILL_THINKING", "12"))


class ThinkingWords:
    def __init__(self):
        self.named = {}          # conversation id -> the brain she last named in it

    def before(self, conversation: str, brain: str) -> str:
        """'full' = name the brain (first time in this talk, or a different brain), else 'short'."""
        if self.named.get(conversation) == brain:
            return "short"
        self.named = {conversation: brain}      # only the current talk matters
        return "full"
