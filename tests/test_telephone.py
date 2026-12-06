"""The word game ("play telephone"): asking, adding words, the node line, nodes' own players,
the party line on her face, and the voice node's part."""
import ast
import json
import os
import random
import sys

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
os.environ["CHATTY_NIGHT_MODE"] = "0"
os.environ["CHATTY_TELEPHONE_PAUSE"] = "0"
import telephone  # noqa: E402
import telephone_line  # noqa: E402
import telephone_link  # noqa: E402
import telephone_peer  # noqa: E402
from face_model import FaceModel  # noqa: E402

T = 1_000_000.0


class Recorder:
    """A canvas that only counts calls, so drawing can run without a screen."""

    def __init__(self):
        self.texts = []

    def measure(self, txt, size):
        return len(txt) * size * 0.5

    def __getattr__(self, name):
        def call(*args, **kwargs):
            if name == "text":
                self.texts.append(args[0])
        return call


def _game(online=("rain", "greenhouse", "lightning"), link=None, seed=1):
    telephone.TINY_SHARE = 0.0
    return telephone.Telephone(online=lambda: list(online), link=link, rng=random.Random(seed),
                               clock=lambda: T, sleep=lambda s: None)


def _play(game, phrase="the cat sat on the mat", **kw):
    said, faces = [], []
    out = game.play(phrase, say=lambda text, mood="speaking": said.append((mood, text)),
                    face=faces.append, **kw)
    return out, said, faces


def test_what_counts_as_the_game():
    a = telephone.asked
    assert a("play telephone") == ("play", "")
    assert a("lets play telephone with the cat sat on the mat") == ("play", "the cat sat on the mat")
    assert a("play the telephone game pancakes for dinner") == ("play", "pancakes for dinner")
    assert a("pass this along pancakes for dinner") == ("play", "pancakes for dinner")
    assert a("chinese whispers") == ("play", "")
    assert a("pass it on") == ("play", "")
    assert a("add a word game") == ("play", "")
    assert a("what is the telephone game") == ("what", "")
    assert a("how do you play telephone") == ("what", "")
    for not_it in ("whats your telephone number", "call me on the telephone", "play ode to joy",
                   "pass the salt", "who added what", "another round"):
        assert a(not_it) is None, not_it


def test_follow_ups_only_right_after_a_game():
    assert telephone.asked("who added what", now=T + 60, last_at=T) == ("who", "")
    assert telephone.asked("what did it turn into", now=T + 60, last_at=T) == ("again", "")
    assert telephone.asked("another round", now=T + 60, last_at=T) == ("play", "")
    assert telephone.asked("who added what", now=T + 3600, last_at=T) is None


def test_phrase_is_cleaned_and_capped():
    assert telephone.clean_phrase("Hey Chatty, pancakes for dinner!") == "pancakes for dinner"
    assert telephone.clean_phrase("hi") == ""
    assert len(telephone.clean_phrase(" ".join(["word"] * 30)).split()) == telephone.MAX_START


def test_each_node_slips_in_one_of_its_own_words():
    rng = random.Random(3)
    words = "the cat sat on the mat".split()
    for node in ("rain", "greenhouse", "lightning", "wordclock", "matrix", "somebody"):
        new, at, word = telephone.add_word(words, node, rng)
        assert len(new) == len(words) + 1 and new[at] == word
        assert word in telephone.WORDS.get(node, telephone.WORDS[""])
        assert telephone.one_word_added(words, new) == (at, word)
        assert new[at + 1] not in telephone.STOP if at < len(words) else True


def test_only_a_one_word_addition_from_the_list_counts():
    before = "pancakes for dinner".split()
    ok = telephone.one_word_added
    assert ok(before, "soggy pancakes for dinner".split()) == (0, "soggy")
    assert ok(before, "pancakes for dinner".split()) is None                 # nothing added
    assert ok(before, "rude pancakes for dinner".split()) is None             # not her word
    assert ok(before, "soggy leafy pancakes for dinner".split()) is None      # two words
    assert ok(before, "soggy waffles for dinner".split()) is None             # changed a word


def test_a_round_goes_down_the_online_line_and_reads_back():
    out, said, faces = _play(_game(online=("lightning", "rain", "matrix")))
    assert [h["node"] for h in out["hops"]] == ["rain", "lightning", "matrix"]   # the line's order
    assert len(out["end"]) == len(out["start"]) + 3
    assert "Rain, Lightning and the Matrix board" in said[0][1]
    assert said[1][1] == "It started as: the cat sat on the mat."
    assert said[2][0] == "mischief_talk" and " ".join(out["end"]) in said[2][1]
    assert said[3][1].startswith("Rain added ")
    assert faces[0].startswith("phone:0|Chatty,Rain,Lightning,Matrix|")
    assert faces[-1].startswith("phone:reveal|") and faces[-1].endswith("|the cat sat on the mat")
    added = [int(i) for i in faces[-1].split("|")[3].split(",")]
    assert sorted(out["end"][i] for i in added) == sorted(h["word"] for h in out["hops"])


def test_quiet_nodes_skipped_and_nobody_online_means_she_does_the_voices():
    out, said, _ = _play(_game(online=()))
    assert [h["node"] for h in out["hops"]] == list(telephone.STAND_INS)
    assert "napping" in said[0][1]


def test_she_picks_a_phrase_when_none_was_given():
    out, said, _ = _play(_game(), phrase="")
    assert " ".join(out["start"]) in telephone.STARTERS
    assert said[0][1].startswith("Here's mine:")


def test_tiny_sometimes_sneaks_onto_the_line():
    game = _game()
    telephone.TINY_SHARE = 1.0
    out, said, _ = _play(game)
    telephone.TINY_SHARE = 0.0
    assert "tiny" in [h["node"] for h in out["hops"]] and out["hops"][0]["node"] != "tiny"
    assert "Tiny" in said[-1][1]


def test_red_alert_stops_the_round():
    out, said, _ = _play(_game(), stop=lambda: True)
    assert out is None and len(said) == 1


def test_follow_up_answers():
    game = _game()
    assert "haven't played" in game.who_added()
    out, _, _ = _play(game)
    assert game.last_at == T
    assert game.who_added().startswith("Rain added")
    assert game.again().endswith(" ".join(out["end"]) + ".")


class FakeLink:
    def __init__(self, answer):
        self.answer, self.asked = answer, []

    def has_player(self, node):
        return node == "rain"

    def pass_to(self, node, game, hop, words, wait):
        self.asked.append((node, hop, list(words)))
        return self.answer(words)


def test_a_nodes_own_player_picks_its_word():
    link = FakeLink(lambda words: ["umbrella"] + list(words))
    out, _, _ = _play(_game(link=link))
    assert link.asked == [("rain", 1, "the cat sat on the mat".split())]
    assert out["hops"][0] == {"node": "rain", "word": "umbrella", "own": True}
    assert "picked its own word" in _game_who(out)


def _game_who(out):
    g = _game()
    g.last = out
    return g.who_added()


def test_anything_else_from_a_node_is_ignored():
    for bad in (lambda w: ["something", "rude"], lambda w: None, lambda w: ["leafy", "soggy"] + list(w)):
        out, said, _ = _play(_game(link=FakeLink(bad)))
        assert out["hops"][0]["own"] is False and out["hops"][0]["word"] in telephone.WORDS["rain"]
        assert "rude" not in " ".join(t for _, t in said)


def test_a_private_phrase_never_goes_to_the_nodes():
    link = FakeLink(lambda words: ["umbrella"] + list(words))
    out, said, _ = _play(_game(link=link), phrase="my pin is one two three four", private=True)
    assert link.asked == [] and "stays on my Pi" in said[0][1]


class FakeClient:
    def __init__(self, link):
        self.link, self.sent = link, []

    def publish(self, topic, payload, qos=0, retain=False):
        self.sent.append((topic, json.loads(payload)))
        body = json.loads(payload)
        reply = telephone_peer.answer(body, "rain", random.Random(2))
        self.link.message("chatty/telephone/rain/said", json.dumps(reply).encode())


def test_link_hands_off_and_takes_back_a_checked_reply():
    clock = [T]
    link = telephone_link.Link(sleep=lambda s: clock.__setitem__(0, clock[0] + s), clock=lambda: clock[0])
    link.message("chatty/telephone/rain/hello", b'{"plays": "telephone"}')
    assert not link.has_player("rain")          # not connected yet
    link.connected, link.client = True, FakeClient(link)
    assert link.has_player("rain")
    got = link.pass_to("rain", "abcd1234", 1, ["pancakes", "for", "dinner"], 4)
    assert telephone.one_word_added(["pancakes", "for", "dinner"], got)
    assert link.client.sent[0][0] == "chatty/telephone/rain/ask"
    link.message("chatty/telephone/rain/hello", b'{"plays": false}')
    assert not link.has_player("rain")


def test_link_ignores_odd_messages_and_waits_only_so_long():
    clock = [T]
    link = telephone_link.Link(sleep=lambda s: clock.__setitem__(0, clock[0] + s), clock=lambda: clock[0])
    link.connected = True

    class Quiet:
        def publish(self, *a, **k):
            pass
    link.client = Quiet()
    for topic, body in (("chatty/telephone/rain/said", b'{"game": "abcd", "hop": 1, "words": ["<b>"]}'),
                        ("chatty/telephone/rain/said", b"not json"),
                        ("chatty/telephone/chatty/hello", b'{"plays": "telephone"}'),
                        ("chatty/telephone/Bad Name/hello", b'{"plays": "telephone"}')):
        link.message(topic, body)
    assert link.replies == {} and link.players == {}
    assert link.pass_to("rain", "abcd", 1, ["a", "b"], 2) is None and clock[0] >= T + 2


def test_peer_refuses_odd_asks():
    rng = random.Random(1)
    assert telephone_peer.answer({"game": "zz", "hop": 1, "words": ["a"]}, "rain", rng) is None
    assert telephone_peer.answer({"game": "ab", "hop": 1, "words": ["a b"]}, "rain", rng) is None
    ok = telephone_peer.answer({"game": "ab", "hop": 2, "words": ["hello", "there"]}, "lightning", rng)
    assert ok["hop"] == 2 and ok["added"] in telephone.WORDS["lightning"]


def test_face_message_round_trip_and_drawing():
    msg = telephone.face_message("2", ["chatty", "rain", "wordclock"], "the soggy cat".split(), [1])
    assert msg == "phone:2|Chatty,Rain,Clock|the soggy cat|1"
    line = telephone_line.parse(msg.split(":", 1)[1], T)
    assert line["hop"] == 2 and line["added"] == {1} and line["labels"] == ["Chatty", "Rain", "Clock"]
    c = Recorder()
    telephone_line.draw(c, 800, 480, line, T + 0.3)
    assert "soggy" in c.texts and "Clock" in c.texts
    rev = telephone.face_message("reveal", ["chatty", "rain"], "the soggy cat".split(), [1], "the cat".split())
    line = telephone_line.parse(rev.split(":", 1)[1], T)
    assert line["hop"] == -1 and line["start"] == ["the", "cat"]
    assert telephone_line.parse("off", T) == {} and telephone_line.parse("garbage", T) is None


def test_face_shows_the_line_hides_the_caption_and_steps_aside_for_red_alert():
    face = FaceModel(800, 480, rng=random.Random(1))
    face.set_phone("1|Chatty,Rain|the soggy cat|1", now=T)
    assert face.phone_on(T + 1) and not face.phone_on(T + telephone_line.SHOW_SECONDS + 1)
    face.set_caption("play telephone")
    c = Recorder()
    face.draw(c, T + 1)
    assert "soggy" in c.texts and '"play telephone"' not in c.texts
    face.set_red_alert(f"{T + 600}:test:Tornado Warning", now=T)
    assert not face.phone_on(T + 1)
    face.set_phone("off", now=T)
    assert face.phone is None


def test_voice_node_asks_for_a_phrase_and_clears_the_screen():
    src = os.path.join(HERE, "..", "src", "chatty_voice_node.py")
    tree = ast.parse(open(src).read())
    fn = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "telephone_command"]
    calls = []

    class Face:
        def send(self, m):
            calls.append(("face", m))

    game = _game()
    ns = {"telephone": telephone, "phone_game": game, "privacy": __import__("privacy"), "face": Face(),
          "wake_source": "voice", "pick": lambda lines: lines[0], "strip_wake": lambda t: t,
          "listen_once": lambda s, min_words=1: ("pancakes for dinner", None, 0),
          "say": lambda text, mood="speaking": calls.append(("say", text)),
          "log_turn": lambda *a, **k: calls.append(("log",) + a), "red_waiting": lambda: False,
          "go_to_sleep": lambda: calls.append(("sleep",))}
    exec(compile(ast.Module(body=fn, type_ignores=[]), src, "exec"), ns)
    ns["telephone_command"]("play telephone", "play", "")
    assert calls[0] == ("say", telephone.ASK_LINES[0])
    assert game.last["start"] == ["pancakes", "for", "dinner"]
    assert calls[-2] == ("face", "phone:off") and calls[-1] == ("sleep",)
    calls.clear()
    ns["wake_source"] = "panel"                     # typed on the panel: she picks the phrase
    ns["telephone_command"]("play telephone", "play", "")
    assert " ".join(game.last["start"]) in telephone.STARTERS


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
