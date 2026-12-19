"""
Looking it up instead of guessing (2026-12-19, Vincent: "have her check an online encyclopedia?
Fixed data? I'm trying to prevent hallucinations").

For a factual question about the world ("who was Ada Lovelace?", "how tall is Mount Everest?")
she looks the topic up on Wikipedia (its free public API, no key, no cost) before any model
guesses:

  * "Who is X?" / "What is X?" / "Tell me about X" with a matching article: she reads the
    article's first sentences, tidied for speaking ("According to Wikipedia, ..."). No model
    involved, so nothing is made up.
  * Other questions ("how tall is Mount Everest?"): the article's opening text goes to her
    model (the bigger brain if it's up, else the Pi's) with "answer ONLY from this text, or reply
    ESCALATE". If the text doesn't say, she says she doesn't know (an honesty point) instead
    of letting a model guess.
  * Nothing found, a list of meanings (disambiguation), no internet or slow (CHATTY_ENCYCLOPEDIA_TIMEOUT,
    5 s): she carries on as before.

What leaves the Pi: only the topic words ("Mount Everest"), never the whole sentence, and
never for a private-sounding question (privacy.py), a question about her, or fresh news
("today", "right now"...; Wikipedia isn't a news feed). The last 64 lookups are kept in RAM
only. Credit: she names Wikipedia every time (its text is CC BY-SA).

OFF unless CHATTY_ENCYCLOPEDIA=1: "Pi only" means nothing leaves the Pi (README), so looking
things up is a choice. CHATTY_ENCYCLOPEDIA_URL (https://en.wikipedia.org) can point at another
MediaWiki with the same API. CHATTY_ENCYCLOPEDIA_CHARS (500: how much article text the Pi's
model reads; the Pi reads prompts slowly), _TIMEOUT (5).
Try: python3 src/encyclopedia.py "how tall is mount everest"
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from collections import OrderedDict
from typing import Callable, Optional, Tuple

import privacy

ENABLED = os.getenv("CHATTY_ENCYCLOPEDIA", "0") == "1"
BASE = os.getenv("CHATTY_ENCYCLOPEDIA_URL", "https://en.wikipedia.org").strip().rstrip("/")
TIMEOUT = float(os.getenv("CHATTY_ENCYCLOPEDIA_TIMEOUT", "5"))
CHARS = int(os.getenv("CHATTY_ENCYCLOPEDIA_CHARS", "500"))
# Wikimedia asks for a User-Agent that says who's calling; the public repo, no personal details
USER_AGENT = "ChattyNode/1.0 (home voice assistant; https://github.com/vcampos2017/chatty-node)"
SOURCE = "Wikipedia"
SAY_MAX = 300           # characters she reads out from an article
NOT_IN_TEXT = "I looked it up on Wikipedia, but it doesn't say, so I don't know that one."

# question words in front of the topic
_LEAD = re.compile(
    r"^(please |hey |ok |okay |so |um |uh )*(can you |could you |would you )?"
    r"(tell me (about|who|what|where|when)|do you know (who|what|where|when)|"
    r"who|what|whats|where|wheres|when|which|how (tall|big|old|far|long|deep|high|heavy|large|"
    r"many|much|fast|hot|cold)|why|how)\b")
_DIRECT = re.compile(r"^(who (is|was|were|are)|what (is|was|are|were)|whats|tell me about|"
                     r"who|what)\s+(an? |the )?(?P<topic>.+)$")
_FILLER = re.compile(
    r"\b(is|are|was|were|did|does|do|the|a|an|of|in|on|at|to|from|for|by|about|it|its|"
    r"there|that|this|has|have|had|be|been|get|got|made|called|located|exactly|really|"
    r"tell|me|please|you|know)\b")
FRESH = re.compile(r"\b(today|tonight|tomorrow|yesterday|now|right now|currently|current|latest|"
                   r"news|this (week|month|year)|score|price|stock|weather|forecast)\b")
_ABOUT_HER = re.compile(r"\b(you|your|yours|yourself|chatty|i|my|mine|we|our)\b")  # not "tell me about"

_cache: "OrderedDict[str, Optional[Tuple[str, str]]]" = OrderedDict()


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s']", " ", (text or "").lower()).replace("'", "")).strip()


def suits(question: str) -> bool:
    """A question about the world she could look up (and may send out)."""
    q = _norm(question)
    if not ENABLED or not q or len(q.split()) > 16:
        return False
    if _ABOUT_HER.search(q) or FRESH.search(q) or privacy.find(question):
        return False
    return bool(_LEAD.match(q))


def topic(question: str) -> str:
    """The words worth searching for: 'how tall is mount everest' -> 'mount everest'."""
    q = _norm(question)
    m = _DIRECT.match(q)
    if m and len(m.group("topic").split()) <= 5:
        return m.group("topic").strip()
    rest = _LEAD.sub("", q, count=1)
    words = [w for w in rest.split() if not _FILLER.fullmatch(w)]
    return " ".join(words[:8])


def direct_topic(question: str) -> Optional[str]:
    """'Who was Ada Lovelace?' -> 'ada lovelace' (the article itself is the answer)."""
    m = _DIRECT.match(_norm(question))
    if not m:
        return None
    t = m.group("topic").strip()
    return t if 0 < len(t.split()) <= 5 and " of " not in f" {t} " else None


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def lookup(words: str, fetch: Callable[[str], dict] = None) -> Optional[Tuple[str, str]]:
    """(article title, opening text) for these words, or None. Never raises."""
    words = (words or "").strip()
    if not words:
        return None
    if words in _cache:
        _cache.move_to_end(words)
        return _cache[words]
    fetch = fetch or _get
    found = None
    try:
        hits = fetch(f"{BASE}/w/rest.php/v1/search/page?" + urllib.parse.urlencode({"q": words, "limit": 1}))
        pages = hits.get("pages") or []
        if pages and pages[0].get("key"):
            key = urllib.parse.quote(str(pages[0]["key"]), safe="")
            page = fetch(f"{BASE}/api/rest_v1/page/summary/{key}")
            text = (page.get("extract") or "").strip()
            if page.get("type") == "standard" and text:
                found = (str(page.get("title") or pages[0].get("title") or words), text)
    except Exception as e:  # noqa: BLE001
        print(f"(encyclopedia: no answer ({type(e).__name__}))", flush=True)
        return None              # trouble isn't cached: try again next time
    _cache[words] = found
    while len(_cache) > 64:
        _cache.popitem(last=False)
    return found


def for_speech(text: str, limit: int = SAY_MAX) -> str:
    """Article text tidied for speaking: no (pronunciations, dates in brackets), at most
    two sentences, cut at a sentence end where possible."""
    t = re.sub(r"\s*\([^()]*\)", "", text or "")
    t = re.sub(r"\s*\[[^\]]*\]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", t)
    out = ""
    for s in sentences[:2]:
        if out and len(out) + len(s) + 1 > limit:
            break
        out = f"{out} {s}".strip()
    if len(out) > limit:
        out = out[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "..."
    return out


def matches(title: str, wanted: str) -> bool:
    """The article is about what was asked ('Ada Lovelace' for 'ada lovelace')."""
    t, w = _norm(title), _norm(wanted)
    return bool(t and w) and (t == w or set(w.split()) <= set(t.split()))


_SMALL_START = re.compile(r"^(The|A|An|It|In|On|There|This|These|Its|At|As)\b")


def credit(text: str) -> str:
    """'According to Wikipedia, the Moon is...' (names stay capitalized)."""
    text = text.strip()
    if _SMALL_START.match(text):
        text = text[0].lower() + text[1:]
    return f"According to {SOURCE}, {text}"


def answer(question: str, ask_model: Callable[[str, str, str], Optional[str]],
           fetch: Callable[[str], dict] = None) -> Tuple[Optional[str], str]:
    """(what to say, how): 'read' (the article's own words), 'grounded' (a model answered
    from the article), 'not_in_text' (found it, but the text doesn't answer: say I don't
    know), or (None, 'none') when there was nothing to go on."""
    if not suits(question):
        return None, "none"
    want = direct_topic(question)
    found = lookup(want or topic(question), fetch)
    if not found:
        return None, "none"
    title, text = found
    print(f"(encyclopedia: {SOURCE} article '{title}')", flush=True)
    if want and matches(title, want):
        return credit(for_speech(text)), "read"
    reply = ask_model(question, title, text[:CHARS])
    if reply:
        return credit(reply.strip()), "grounded"
    return None, "not_in_text"


def _demo(question: str):
    print("suits:", suits(question) or "(no: off, private, fresh or about her)",
          "| topic:", topic(question), "| direct:", direct_topic(question))
    if ENABLED:
        print(answer(question, lambda q, t, x: f"(a model would answer from '{t}': {x[:120]}...)"))


if __name__ == "__main__":
    ENABLED = True
    _demo(" ".join(sys.argv[1:]) or "how tall is mount everest")
