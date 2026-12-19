"""Looking facts up on Wikipedia instead of guessing (src/encyclopedia.py)."""
import os
import sys
import tempfile
import time
import types
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ["CHATTY_ENCYCLOPEDIA"] = "1"
os.environ["CHATTY_HONESTY_STATE"] = os.path.join(tempfile.mkdtemp(), "h.json")
sys.modules.setdefault("requests", types.SimpleNamespace(post=None, get=None))
import encyclopedia as enc  # noqa: E402
import local_llm  # noqa: E402

SRC = os.path.join(os.path.dirname(__file__), "..", "src", "chatty_voice_node.py")

LOVELACE = ("Augusta Ada King, Countess of Lovelace (née Byron; 10 December 1815 – 27 November 1852) "
            "was an English mathematician and writer chiefly known for her work on Charles Babbage's "
            "proposed mechanical general-purpose computer, the Analytical Engine. She was the first to "
            "recognise that the machine had applications beyond pure calculation. She is often regarded "
            "as the first computer programmer.")
EVEREST = ("Mount Everest is Earth's highest mountain above sea level. Its elevation of 8,849 m "
           "(29,032 ft) was most recently established in 2020.")


def wiki(pages):
    """A stand-in for Wikipedia: {search words: (key, title, type, extract)}; records calls."""
    calls = []

    def fetch(url):
        calls.append(url)
        if "/search/page?" in url:
            q = url.split("q=")[1].split("&")[0].replace("+", " ")
            hit = pages.get(q)
            return {"pages": [{"key": hit[0], "title": hit[1]}] if hit else []}
        key = urllib.parse.unquote(url.rsplit("/", 1)[1])
        for k, title, kind, text in pages.values():
            if k == key:
                return {"type": kind, "title": title, "extract": text}
        raise OSError("404")
    fetch.calls = calls
    return fetch


def setup_function(_=None):
    enc._cache.clear()


def test_topics():
    assert enc.topic("How tall is Mount Everest?") == "mount everest"
    assert enc.topic("who was Ada Lovelace") == "ada lovelace"
    assert enc.direct_topic("Who was Ada Lovelace?") == "ada lovelace"
    assert enc.direct_topic("tell me about the moon") == "moon"
    assert enc.direct_topic("what is the capital of france") is None     # a question, not a page
    assert enc.topic("when did the Titanic sink") == "titanic sink"


def test_what_never_leaves():
    assert enc.suits("who was ada lovelace")
    assert enc.suits("tell me about the moon")
    assert not enc.suits("what is your name")                 # about her
    assert not enc.suits("what is my phone number 555 123 4567")
    assert not enc.suits("what is the weather today")         # fresh news / weather
    assert not enc.suits("who won the game last night right now")
    assert not enc.suits("I painted the fence")                # not a question
    enc.ENABLED = False
    try:
        assert not enc.suits("who was ada lovelace")           # opt-in only
    finally:
        enc.ENABLED = True


def test_only_topic_words_are_sent():
    setup_function()
    fetch = wiki({"mount everest": ("Mount_Everest", "Mount Everest", "standard", EVEREST)})
    asked = []
    said, how = enc.answer("How tall is Mount Everest exactly?",
                           lambda q, t, x: asked.append((q, t, x)) or "Mount Everest is 8,849 meters tall.",
                           fetch)
    assert how == "grounded" and said == "According to Wikipedia, Mount Everest is 8,849 meters tall."
    assert "q=mount+everest&limit=1" in fetch.calls[0] and "tall" not in fetch.calls[0]
    assert fetch.calls[1].endswith("/api/rest_v1/page/summary/Mount_Everest")
    assert asked[0][1] == "Mount Everest" and "8,849" in asked[0][2]


def test_who_is_reads_the_article():
    setup_function()
    fetch = wiki({"ada lovelace": ("Ada_Lovelace", "Ada Lovelace", "standard", LOVELACE)})
    said, how = enc.answer("Who was Ada Lovelace?", lambda *a: 1 / 0, fetch)   # no model needed
    assert how == "read"
    assert said.startswith("According to Wikipedia, Augusta Ada King, Countess of Lovelace was an English")
    assert "née" not in said and "1815" not in said and len(said) < 360
    assert said.endswith("Analytical Engine.") or said.endswith("calculation.")


def test_text_that_does_not_say_means_i_dont_know():
    setup_function()
    fetch = wiki({"mount everest": ("Mount_Everest", "Mount Everest", "standard", EVEREST)})
    said, how = enc.answer("how old is mount everest", lambda *a: None, fetch)
    assert said is None and how == "not_in_text"


def test_nothing_found_or_offline_carries_on():
    setup_function()
    said, how = enc.answer("who was zzqx", lambda *a: "made up", wiki({}))
    assert (said, how) == (None, "none")
    fetch = wiki({"titanic": ("Titanic_(disambiguation)", "Titanic", "disambiguation", "Titanic may refer to")})
    assert enc.answer("what is titanic", lambda *a: "made up", fetch) == (None, "none")

    def offline(url):
        raise OSError("no internet")
    assert enc.answer("who was grace hopper", lambda *a: "x", offline) == (None, "none")
    assert "grace hopper" not in enc._cache           # trouble isn't remembered


def test_cache_saves_a_second_trip():
    setup_function()
    fetch = wiki({"ada lovelace": ("Ada_Lovelace", "Ada Lovelace", "standard", LOVELACE)})
    enc.answer("who was ada lovelace", lambda *a: None, fetch)
    enc.answer("who was ada lovelace", lambda *a: None, fetch)
    assert len(fetch.calls) == 2


def test_for_speech_and_credit():
    assert enc.for_speech("The Moon (Latin: Luna) is Earth's only natural satellite [1]. It orbits.") == \
        "The Moon is Earth's only natural satellite. It orbits."
    assert enc.credit("The Moon is big.") == "According to Wikipedia, the Moon is big."
    assert enc.credit("Ada Lovelace was...") == "According to Wikipedia, Ada Lovelace was..."
    long = "Word " * 200 + "end."
    assert len(enc.for_speech(long)) <= enc.SAY_MAX + 3


def test_grounded_prompt_and_escalate():
    seen = {}

    def fake_chat(model, past, prompt, timeout, **kw):
        seen.update(prompt=prompt, system=kw.get("system"))
        return "ESCALATE"
    real = local_llm._chat
    local_llm._chat = fake_chat
    try:
        assert local_llm.grounded("how old is mount everest", "Mount Everest", EVEREST) is None
        assert local_llm.last_passed                     # an honest "I don't know"
        assert "ONLY the encyclopedia text" in seen["system"] and EVEREST in seen["prompt"]
        local_llm._chat = lambda *a, **k: "It is 8,849 meters tall."
        assert local_llm.grounded("how tall is mount everest", "Mount Everest", EVEREST) == "It is 8,849 meters tall."
    finally:
        local_llm._chat = real


def test_voice_node_hooks():
    src = open(SRC, encoding="utf-8").read()
    assert "encyclopedia.answer, prompt, local_llm.grounded" in src
    assert 'honesty.record("lookup"' in src
    assert 'tier != "encyclopedia" and reply is not None and not fact_check.keep_local' in src


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
