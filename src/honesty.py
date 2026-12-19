"""
Her honesty score: points for saying "I don't know" instead of guessing (2026-12-19,
Vincent asked: "encourage Chatty to not guess when she doesn't know and still award her
points, like in the LLMs").

Why points: a big reason language models make things up is that tests score a blank answer
as zero, so a guess always looks better. The fix suggested in "Why Language Models
Hallucinate" (Kalai, Nachum, Vempala and Zhang, OpenAI, 2025) is to say the rule out loud:
a wrong answer costs more than "I don't know" does, so the model should answer only when
it's confident enough. Her models are never retrained (Ollama runs them as they are), so
the score can't change their weights. What it does:

  1. PROMPT_LINE goes into the Pi model's and the bigger brain's prompts: a right answer
     earns 2 points, ESCALATE ("I don't know") earns 1, a wrong guess loses 2. With those
     numbers a guess is only worth it when she's at least 75% sure: 2p - 2(1 - p) > 1.
     (Same threshold as the paper's 1 / 0 / -3 rule; every number moved up by one, so an
     honest "I don't know" still gets a point, as Vincent asked.)
  2. She also passes on a question herself when her own model was very unsure of its
     answer (Ollama's logprobs below CHATTY_LOCAL_DONT_KNOW, 0.4): no guess is said.
  3. A scoreboard she keeps for real, from things that actually happened:
       pass    +1  a model said "I don't know" / ESCALATE, or she dropped a shaky answer
       right   +2  the cloud double-check agreed with her answer
       caught  -2  the cloud double-check corrected her (a guess that was wrong)
       unsure   0  the cloud said nobody really knows (counted, no points)
       lookup  +1  she answered from an encyclopedia article instead of guessing
                   (encyclopedia.py, opt-in)
     Answers nobody checked earn nothing either way: she can't know if they were right.
     "What's your honesty score?" / "honesty points" / "how does your honesty score
     work?" answer locally. The first honest pass of the day she says so out loud
     ("That's an honesty point for me!").

Kept in ~/.local/share/chatty/honesty.json (CHATTY_HONESTY_STATE): counts per day for 90
days, nothing about the questions themselves. Never raises.

Settings: CHATTY_HONESTY=0 off (no prompt line, no score, no shaky drop), CHATTY_HONESTY_SAY=0
(no spoken point), CHATTY_LOCAL_DONT_KNOW (0.4; 0 = never drop an answer).
Try: python3 src/honesty.py
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Callable, Dict, Optional

import storage

ENABLED = os.getenv("CHATTY_HONESTY", "1") != "0"
SAY_POINT = os.getenv("CHATTY_HONESTY_SAY", "1") != "0"
try:
    DONT_KNOW = float(os.getenv("CHATTY_LOCAL_DONT_KNOW", "0.4"))
except ValueError:
    DONT_KNOW = 0.4
STATE_FILE = Path(os.getenv("CHATTY_HONESTY_STATE",
                            os.path.expanduser("~/.local/share/chatty/honesty.json")))
KEEP_DAYS = 90

POINTS = {"pass": 1, "lookup": 1, "right": 2, "caught": -2, "unsure": 0}
TARGET = 75   # percent sure before a guess pays off with the points above

# One short line for the model prompts (the Pi reads prompts slowly, so it's short).
PROMPT_LINE = ("Scoring: a right answer earns 2 points, ESCALATE earns 1, a wrong guess loses 2, "
               "so answer only if you are at least 75% sure.")

POINT_LINE = "Rather than guess, I'll say I don't know. That's an honesty point for me!"

HOW_IT_WORKS = (
    "I keep an honesty score. Saying I don't know earns me one point, an answer the cloud "
    "double-checks and agrees with earns two, and a guess it catches costs me two. So I only "
    f"answer when I'm at least {TARGET} percent sure. It's like a quiz where a wrong guess "
    "costs more than leaving it blank, which is how researchers suggest teaching AIs not to "
    "make things up.")

_ASK_SCORE = re.compile(r"\b(honesty|honest) (score|points?)\b|\bhow honest (have|were) you\b|"
                        r"\bhow many (times )?(did|have) you (say|said) i dont know\b")
_ASK_HOW = re.compile(r"\bhow (does|do) (your |the )?honesty (score|points?) work\b|"
                      r"\bwhat (is|are) (your |the )?honesty (score|points?) for\b|"
                      r"\bwhy (do you )?(get|earn) points for (saying )?i dont know\b")


def day_key(ts: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(ts))


class Score:
    def __init__(self, state_file: Path = None, clock: Callable[[], float] = time.time):
        self.path = Path(state_file or STATE_FILE)
        self.clock = clock
        data = storage.load_json(self.path, {}) or {}
        self.days: Dict[str, Dict[str, int]] = data.get("days") if isinstance(data.get("days"), dict) else {}
        self.said_on = data.get("said_on", "")

    def _save(self):
        cut = day_key(self.clock() - KEEP_DAYS * 86400)
        self.days = {k: v for k, v in self.days.items() if k >= cut}
        try:
            storage.save_json(self.path, {"days": self.days, "said_on": self.said_on})
        except OSError as e:
            print(f"(honesty score not saved: {e})", flush=True)

    def record(self, kind: str, brain: str = "") -> int:
        """Count one event; returns its points. Unknown kinds count nothing."""
        if not ENABLED or kind not in POINTS:
            return 0
        day = self.days.setdefault(day_key(self.clock()), {})
        day[kind] = int(day.get(kind, 0)) + 1
        if brain:
            key = f"{kind}:{'bigger' if brain.startswith('remote:') else 'pi'}"
            day[key] = int(day.get(key, 0)) + 1
        self._save()
        print(f"(honesty: {kind} {POINTS[kind]:+d})", flush=True)
        return POINTS[kind]

    def say_point_now(self) -> bool:
        """True the first time a day she passed honestly (say POINT_LINE then)."""
        if not (ENABLED and SAY_POINT):
            return False
        today = day_key(self.clock())
        if self.said_on == today:
            return False
        self.said_on = today
        self._save()
        return True

    def totals(self, days: int = 7) -> Dict[str, int]:
        cut = day_key(self.clock() - (days - 1) * 86400)
        out = {k: 0 for k in POINTS}
        for key, counts in self.days.items():
            if key >= cut:
                for kind in POINTS:
                    out[kind] += int(counts.get(kind, 0))
        return out

    def points(self, days: int = 7) -> int:
        return sum(POINTS[k] * n for k, n in self.totals(days).items())

    def summary(self, days: int = 7) -> str:
        t = self.totals(days)
        if not any(t.values()):
            return ("No honesty points yet this week. " + HOW_IT_WORKS.split(". ", 1)[1])
        parts = []
        if t["pass"]:
            parts.append(f"I said I don't know {_times(t['pass'])} instead of guessing, "
                         f"{_pts(t['pass'] * POINTS['pass'])}")
        if t["lookup"]:
            parts.append(f"I looked it up on Wikipedia {_times(t['lookup'])} instead of guessing, "
                         f"{_pts(t['lookup'] * POINTS['lookup'])}")
        if t["right"]:
            parts.append(f"the cloud agreed with me {_times(t['right'])}, "
                         f"{_pts(t['right'] * POINTS['right'])}")
        if t["caught"]:
            parts.append(f"it caught {_count(t['caught'], 'guess', 'guesses')} of mine, "
                         f"minus {-t['caught'] * POINTS['caught']}")
        if t["unsure"]:
            parts.append(f"{_count(t['unsure'], 'answer', 'answers')} nobody could be sure of, no points")
        body = _join(parts)
        return f"My honesty score this week is {self.points(days)}. {body[0].upper()}{body[1:]}."


def _times(n: int) -> str:
    return {1: "once", 2: "twice"}.get(n, f"{n} times")


def _pts(n: int) -> str:
    return "1 point" if n == 1 else f"{n} points"


def _count(n: int, one: str, many: str) -> str:
    return f"{'one' if n == 1 else n} {one if n == 1 else many}"


def _join(parts) -> str:
    if len(parts) <= 1:
        return "".join(parts)
    return "; ".join(parts[:-1]) + "; and " + parts[-1]


def too_shaky(confidence: Optional[float]) -> bool:
    """Her own model was very unsure of its answer: better to say "I don't know"."""
    return ENABLED and DONT_KNOW > 0 and confidence is not None and confidence < DONT_KNOW


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", (text or "").lower())).strip()


_score: Optional[Score] = None


def score() -> Score:
    global _score
    if _score is None:
        _score = Score()
    return _score


def record(kind: str, brain: str = "") -> int:
    """Never raises: a scoreboard hiccup must not stop an answer."""
    try:
        return score().record(kind, brain)
    except Exception as e:  # noqa: BLE001
        print(f"(honesty score: {e!r})", flush=True)
        return 0


def say_point_now() -> bool:
    try:
        return score().say_point_now()
    except Exception:  # noqa: BLE001
        return False


def handle(text: str) -> Optional[str]:
    """'What's your honesty score?', 'how does your honesty score work?'."""
    if not ENABLED:
        return None
    t = _norm(text)
    if _ASK_HOW.search(t):
        return HOW_IT_WORKS
    if _ASK_SCORE.search(t):
        try:
            return score().summary()
        except Exception as e:  # noqa: BLE001
            print(f"(honesty score: {e!r})", flush=True)
            return HOW_IT_WORKS
    return None


if __name__ == "__main__":
    print(PROMPT_LINE)
    print(HOW_IT_WORKS)
    print(handle("what's your honesty score"))
