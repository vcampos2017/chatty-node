"""
Callbacks: "How did the job interview go?" Chatty remembers the plans you mention and
asks about them later, the way a friend would.

Vincent (2027-01-01) asked for better conversation skills. A conversation feels real when
the other side remembers what you said yesterday. Her chat memory (chat_memory.py) forgets
after 5 quiet minutes, so "I have a job interview tomorrow" was gone by the next day.

What counts as a plan (a short statement about yourself, never a question):
  "I have a job interview tomorrow"   -> next day, "How did the job interview go?"
  "I've got a dentist appointment at 3" -> a couple of hours later
  "I'm going to the gym" / "heading to the store" -> "How was the gym?" when you're back
  "I'm making lasagna for dinner"     -> "How did the lasagna turn out?"
Only known kinds of events, places and dishes count (an interview, a game, the store,
work...), so "I have a cat" or "I'm going to bed" never turn into a callback.

When she asks (once per plan, in the daytime only):
  - when you wake her ("Hey Chatty") and a plan is due: "Hi! Before I forget: how did the
    job interview go?", then she listens as usual;
  - when you say "I'm back": "Welcome back! How was the store?"
Your answer gets a fitting word ("That's wonderful!", "Oh no, I'm sorry it was rough.",
"It got moved? Okay, I'll ask another time."); a question instead just gets answered.

Privacy: only the event's few words and its times are kept, owner-only, in
~/.local/share/chatty/plans.json, never sent anywhere; each one is deleted once asked or
a day and a half after it was due. "Forget my plans" wipes them. CHATTY_PLANS=0 off.
Pure Python; tests run it on a computer.
"""
from __future__ import annotations

import os
import random
import re
import time
from datetime import datetime, timedelta
from typing import Callable, List, Optional

import storage

ENABLED = os.getenv("CHATTY_PLANS", "1") != "0"
PATH = os.getenv("CHATTY_PLANS_FILE",
                 os.path.expanduser("~/.local/share/chatty/plans.json"))
KEEP = 5                    # plans remembered at once
EXPIRE_HOURS = 36           # after it was due, too late to ask
ANSWER_SECONDS = 120        # how long her question counts as "just asked"

EVENTS = ("interview", "appointment", "meeting", "test", "exam", "quiz", "date", "game", "match",
          "class", "lesson", "practice", "rehearsal", "recital", "concert", "show", "performance",
          "presentation", "party", "dinner", "lunch", "brunch", "trip", "flight", "checkup",
          "check up", "haircut", "review", "call", "deadline", "workout", "race", "tournament",
          "shift", "demo", "audition", "speech", "visit", "barbecue", "bbq", "wedding", "potluck",
          "tryout", "tryouts", "hike", "run", "ride", "picnic", "cookout", "night", "event",
          "conference", "seminar", "workshop", "lecture", "recital", "jam session", "session")
# "I'm going to the ___"
PLACES = ("store", "grocery store", "gym", "doctor", "dentist", "movies", "park", "beach", "library",
          "office", "work", "school", "mall", "post office", "bank", "hardware store", "market",
          "farmers market", "restaurant", "pharmacy", "vet", "church", "airport", "zoo", "museum",
          "lake", "pool", "game", "concert", "party", "interview", "meeting", "class", "appointment",
          "practice", "show", "dentists", "doctors", "salon", "barber", "barbershop", "garden center",
          "nursery", "hospital")
# never a callback, even in a list above: sad or tender things are not small talk
SKIP = re.compile(r"\b(funeral|memorial|hurt|pain|scared|afraid|emergency|bleeding|sick|died|dead|"
                  r"death|divorce|court|police|surgery|biopsy|chemo|er)\b")

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_WHEN = (r"(?P<when>today|tonight|this morning|this afternoon|this evening|later( today| tonight)?|"
         r"tomorrow( morning| afternoon| evening| night)?|this weekend|(on )?(" + "|".join(DAYS) + r")"
         r"( morning| afternoon| evening| night)?|at \d{1,2}( \d{2})?( ?[ap] ?m| oclock| thirty)?|"
         r"in the (morning|afternoon|evening)|in an hour|in a (few|couple) (hours|minutes))")
_TAIL = rf"(?: {_WHEN})?(?: (?:so|and) .*)?$"

HAVE = re.compile(r"^(?:(?:today|tomorrow|tonight) )?(?:i have|ive got|i got|i have got|i have to go to|"
                  r"im having|i am having|we have|weve got|we got)"
                  r" (?P<art>a|an|my|the|our)? ?(?P<what>[a-z]+(?: [a-z]+){0,3}?)" + _TAIL)
GOING = re.compile(r"^(?:(?:today|tomorrow|tonight) )?(?:(?:im|i am|were|we are)"
                   r" (?:going|heading|off|driving|walking|running|leaving)|i (?:have|need|got|gotta) to go|"
                   r"ive got to go|i gotta go) to"
                   r" (?:(?P<art>the|a|an|my|our) )?(?P<what>[a-z]+(?: [a-z]+){0,2}?)"
                   r"(?: (?:to|for|with) [a-z ]+?)?" + _TAIL)
COOKING = re.compile(r"^(?:(?:today|tonight) )?(?:im|i am|were|we are) (?:making|cooking|baking|grilling)"
                     r" (?:(?P<art>a|an|some|the|my|our) )?(?P<what>[a-z]+(?: [a-z]+){0,2}?)"
                     r"(?: for (?:dinner|lunch|breakfast|dessert|the party|everyone))?" + _TAIL)
NOT_FOOD = {"sure", "it", "that", "this", "money", "progress", "a", "sense", "noise", "plans", "time",
            "friends", "fun", "mistakes", "a mistake", "music", "art", "space", "room", "changes",
            "a list", "a call", "an appointment", "me", "you", "them", "things", "stuff", "something",
            "the bed", "bed", "my bed", "a mess", "coffee", "tea", "do", "up", "over", "out"}

ACK_EVENT = ["Good luck with {the} {what}! I'll ask you how it went.",
             "Ooh, {a} {what}! I hope it goes great. Tell me about it after.",
             "Good luck! I'll remember to ask how {the} {what} went."]
# fun things get "have fun", not "good luck"
FUN = ("party", "dinner", "lunch", "brunch", "concert", "show", "trip", "barbecue", "bbq", "wedding",
       "potluck", "picnic", "cookout", "hike", "date", "night", "visit", "game", "ride", "jam session")
ACK_FUN = ["Ooh, {a} {what}! Have fun. I'll want to hear all about it.",
           "Have a great time at {the} {what}! Tell me about it after."]
VISITS = ("doctor", "dentist", "vet", "hospital", "doctors", "dentists", "pharmacy", "bank", "post office")
ACK_VISIT = ["Okay! I hope it goes smoothly. Tell me how it went when you're back.",
             "Got it. I'll hold down the fort until you're back."]
ACK_TRIP = ["Okay! Have a good time at {the} {what}. Tell me how it was when you're back.",
            "Have fun! I'll hold down the fort until you're back."]
ACK_WORK = ["Have a good day at {what}! I'll be right here.",
            "Okay! Have a good one at {what}. Tell me about it later."]
ACK_FOOD = ["Ooh, {what}! That sounds delicious. Let me know how it turns out.",
            "Yum, {what}! I wish I could taste it. Tell me how it turns out."]

OPENERS = ["Hi! Before I forget:", "Hey there! Oh, I was wondering:", "Hi! Quick question first:"]

GOOD = re.compile(r"\b(good|great|well|awesome|fine|amazing|fantastic|wonderful|perfect|excellent|fun|"
                  r"nice|delicious|yummy|tasty|passed|won|aced|nailed|loved|smooth|smoothly|lovely|"
                  r"brilliant|terrific|superb|incredible|killed it|got the job|got it|not bad|success|"
                  r"successful|better than expected)\b")
BAD = re.compile(r"\b(bad|terrible|awful|horrible|failed|lost|burned|burnt|rough|stressful|disaster|"
                 r"hard|tough|boring|meh|not (good|great|well|fun|so good|so great)|didnt go well|"
                 r"went wrong|ugh|sad|worse|worst|tired|exhausting|long)\b")
MOVED = re.compile(r"\b(cancel+ed|postponed|moved|rescheduled|called off|didnt happen|didnt go|"
                   r"never went|not yet|hasnt happened|havent gone|still waiting|pushed back)\b")
QUESTIONISH = re.compile(r"^(who|what|when|where|why|how|which|is|are|can|could|do|does|did|will|"
                         r"would|should|tell|play|set|turn|start|stop|please|give|find|make|say|read|"
                         r"draw|sing|remind|explain|hey|chatty)\b")
GOOD_LINES = ["That's wonderful! I'm so glad it went well.", "Yay! That makes me happy to hear.",
              "Oh, that's great news! Thanks for telling me."]
BAD_LINES = ["Oh no, I'm sorry it was rough. Thanks for telling me anyway.",
             "Aw, I'm sorry. Some days are like that. I'm here if you want to talk about it."]
MIXED_LINES = ["Thanks for telling me! I was curious how it went.",
               "Ah, thanks for filling me in!"]
MOVED_LINES = ["Oh, change of plans? Okay, no problem.",
               "Ah, it didn't happen yet? No worries. Good luck when it does!"]

FORGET = re.compile(r"^(please )?(forget|clear|delete|erase) (all )?(my|about my|the) plans$|"
                    r"^(stop|dont) (asking|ask) (me )?(about|how) (my plans|it went|things went)$")
LIST = re.compile(r"^(what are my plans|what plans do you (remember|know about)|"
                  r"what did i tell you (about )?my plans|do you remember my plans)$")


def _clean(text: str) -> str:
    p = re.sub(r"[^a-z0-9\s]", "", (text or "").lower().replace("'", "").replace("’", ""))
    p = " ".join(p.split())
    p = re.sub(r"^(chatty |so |well |oh |hey |hi |um |uh |guess what |by the way |btw )+", "", p)
    return re.sub(r"( chatty)$", "", p).strip()


def _at(day: datetime, hour: int) -> float:
    return day.replace(hour=hour, minute=0, second=0, microsecond=0).timestamp()


def due_time(when: Optional[str], now: float, soon_minutes: float = 120) -> float:
    """When it makes sense to ask how it went (local time)."""
    dt = datetime.fromtimestamp(now)
    w = (when or "").replace("on ", "", 1) if when else ""
    if not w or w.startswith(("today", "this morning", "this afternoon", "later", "at ", "in an",
                              "in a ", "in the morning", "in the afternoon")):
        if w.startswith("at "):
            return now + 3 * 3600
        if w.startswith("in a"):
            return now + 2 * 3600
        return now + soon_minutes * 60
    if w in ("tonight", "this evening", "in the evening") or w.startswith("later tonight"):
        return _at(dt + timedelta(days=1), 9)             # the next morning
    if w.startswith("tomorrow"):
        nxt = dt + timedelta(days=1)
        if w.endswith(("evening", "night")):
            return _at(nxt + timedelta(days=1), 9)
        return _at(nxt, 12 if w.endswith("morning") else 17)
    if w == "this weekend":
        ahead = (6 - dt.weekday()) % 7                  # Sunday
        return _at(dt + timedelta(days=ahead), 17)
    for i, name in enumerate(DAYS):
        if w.startswith(name):
            ahead = (i - dt.weekday()) % 7
            if ahead == 0:
                return now + soon_minutes * 60
            day = dt + timedelta(days=ahead)
            if w.endswith(("evening", "night")):
                return _at(day + timedelta(days=1), 9)
            return _at(day, 12 if w.endswith("morning") else 17)
    return now + soon_minutes * 60


def _your(art: Optional[str]) -> str:
    return "your" if art in ("my", "our") else "the"


def _last_word_in(what: str, words) -> bool:
    return any(what == w or what.endswith(" " + w) for w in words)


def parse(text: str, now: Optional[float] = None) -> Optional[dict]:
    """A plan in a statement about yourself, or None:
    {"kind": event|trip|work|food, "what", "art", "ask", "due", "made"}."""
    now = time.time() if now is None else now
    raw = (text or "").strip()
    p = _clean(raw)
    if not p or raw.endswith("?") or len(p.split()) > 16 or SKIP.search(p):
        return None
    for kind, rx in (("event", HAVE), ("trip", GOING), ("food", COOKING)):
        m = rx.match(p)
        if not m:
            continue
        what, art, when = m.group("what"), m.group("art"), m.group("when")
        if kind == "event" and not _last_word_in(what, EVENTS):
            continue
        if kind == "event" and what in ("call", "night", "run", "ride", "session", "event", "show"):
            continue                # too vague on its own ("I have a call")
        if kind == "trip":
            if not _last_word_in(what, PLACES):
                continue
            if what in ("work", "school", "class", "practice", "church"):
                kind = "work"
        if kind == "food":
            if what in NOT_FOOD or f"{art} {what}" in NOT_FOOD or what.split()[0] in NOT_FOOD:
                continue
        the = _your(art)
        if kind == "work":
            ask = f"How was {what}?"
        elif kind == "trip" and not _last_word_in(what, EVENTS):
            place = what.rstrip("s") if what in ("dentists", "doctors") else what
            if place in ("doctor", "dentist", "vet", "hospital"):
                ask = f"How was the trip to {the} {place}?"
            elif place in ("bank", "post office", "pharmacy"):
                ask = f"Did everything go okay at {the} {place}?"
            else:
                ask = f"How was {the} {place}?"
        elif kind == "food":
            dish = what if what in ("dinner", "lunch", "breakfast", "dessert") else f"{the} {what}"
            ask = f"How did {dish} turn out?"
        else:
            ask = f"How did {the} {what} go?"
        soon = 45 if kind in ("trip",) else 240 if kind == "work" else 120
        return {"kind": kind, "what": what, "art": art or "", "ask": ask, "when": when or "",
                "due": due_time(when, now, soon), "made": now}
    return None


def ack(plan: dict, pick: Callable = random.choice) -> str:
    """What she says right away when you mention it."""
    the, what = _your(plan.get("art") or None), plan["what"]
    a = "an" if what[:1] in "aeiou" else "a"
    if plan.get("art") in ("my", "our"):
        a = "your"
    lines = {"event": ACK_EVENT, "trip": ACK_TRIP, "work": ACK_WORK, "food": ACK_FOOD}[plan["kind"]]
    if plan["kind"] in ("event", "trip") and _last_word_in(what, FUN):
        lines = ACK_FUN
    elif plan["kind"] == "trip" and _last_word_in(what, VISITS):
        lines = ACK_VISIT
    return pick(lines).format(the=the, a=a, what=what)


def reaction(text: str, pick: Callable = random.choice) -> Optional[str]:
    """Her word after you tell her how it went; None for a question (answered as usual)."""
    raw = (text or "").strip()
    p = _clean(raw)
    if not p or raw.endswith("?") or QUESTIONISH.match(p):
        return None
    if MOVED.search(p):
        return pick(MOVED_LINES)
    good, bad = bool(GOOD.search(p)), bool(BAD.search(p))
    if re.search(r"\bnot (too |that |so )?bad\b", p):
        good, bad = True, False
    if good and not bad:
        return pick(GOOD_LINES)
    if bad and not good:
        return pick(BAD_LINES)
    return pick(MIXED_LINES)


class Plans:
    """The plans she's keeping an ear out for (a few, on disk, owner-only)."""

    def __init__(self, path: str = PATH, enabled: bool = ENABLED,
                 clock: Callable[[], float] = time.time, pick: Callable = random.choice):
        self.path, self.enabled, self.clock, self.pick = path, enabled, clock, pick
        data = storage.load_json(path, default=[]) if enabled else []
        self.items: List[dict] = [x for x in data if isinstance(x, dict) and x.get("ask")] \
            if isinstance(data, list) else []
        self.asked_at = 0.0          # when she last asked one (your next words are the answer)

    def _save(self):
        try:
            storage.save_json(self.path, self.items)
        except Exception as e:
            print("Plans: couldn't save:", repr(e), flush=True)

    def _tidy(self, now: float):
        keep = [x for x in self.items if now < x.get("due", 0) + EXPIRE_HOURS * 3600]
        if len(keep) != len(self.items):
            self.items = keep
            self._save()

    def note(self, text: str) -> Optional[str]:
        """A plan in what you said: remember it and return her reply, else None."""
        if not self.enabled:
            return None
        now = self.clock()
        plan = parse(text, now)
        if not plan:
            return None
        self.items = [x for x in self.items if x.get("what") != plan["what"]][-(KEEP - 1):] + [plan]
        self._save()
        print(f"(plans: will ask {plan['ask']!r} after "
              f"{datetime.fromtimestamp(plan['due']):%a %H:%M})", flush=True)
        return ack(plan, self.pick)

    def _take(self, plan: dict) -> str:
        self.items = [x for x in self.items if x is not plan]
        self._save()
        self.asked_at = self.clock()
        return plan["ask"]

    def due(self) -> Optional[dict]:
        if not self.enabled:
            return None
        now = self.clock()
        self._tidy(now)
        ready = [x for x in self.items if x.get("due", 0) <= now]
        return min(ready, key=lambda x: x["due"]) if ready else None

    def ask(self) -> Optional[str]:
        """The question for the plan that's due (and forget it), or None."""
        plan = self.due()
        return self._take(plan) if plan else None

    def greeting(self) -> Optional[str]:
        """'Hi! Before I forget: how did the job interview go?' when one is due."""
        q = self.ask()
        if not q:
            return None
        return f"{self.pick(OPENERS)} {q[0].lower()}{q[1:]}"

    def welcome_back(self) -> Optional[str]:
        """You're back: ask about the errand you left for, due or not (the newest one)."""
        if not self.enabled:
            return None
        now = self.clock()
        self._tidy(now)
        trips = [x for x in self.items if x.get("kind") in ("trip", "work") and x.get("made", 0) <= now]
        return self._take(max(trips, key=lambda x: x["made"])) if trips else None

    def answer(self, text: str) -> Optional[str]:
        """Right after she asked: her word about how it went, or None."""
        if not self.asked_at or self.clock() - self.asked_at > ANSWER_SECONDS:
            return None
        self.asked_at = 0.0
        return reaction(text, self.pick)

    def command(self, text: str) -> Optional[str]:
        """'forget my plans' / 'what are my plans?'"""
        p = _clean(text)
        if FORGET.match(p):
            self.items, self.asked_at = [], 0.0
            self._save()
            return "Okay, I've forgotten them. I won't ask."
        if LIST.match(p):
            if not self.enabled:
                return "I'm not keeping track of plans right now."
            self._tidy(self.clock())
            if not self.items:
                return "You haven't told me about any plans lately."
            names = [f"{_your(x.get('art') or None)} {x['what']}" if x["kind"] != "work" else x["what"]
                     for x in self.items]
            listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
            return f"I'm keeping an ear out for {listed}. I'll ask how it went."
        return None


if __name__ == "__main__":
    import sys
    for s in sys.argv[1:] or ["I have a job interview tomorrow", "I'm going to the gym",
                               "I'm making lasagna for dinner", "I have a cat", "I'm going to bed"]:
        plan = parse(s)
        print(f"{s!r}: {plan and plan['ask']!r} {plan and ack(plan, lambda x: x[0])!r}")
