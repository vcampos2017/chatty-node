"""The optional bigger brain: an Ollama on another computer (CHATTY_REMOTE_OLLAMA_URL),
asked before the Pi model, with a timeout and a fall back to the Pi."""
import os
import sys
import types

os.environ["CHATTY_REMOTE_OLLAMA_URL"] = "http://bigger-brain.example:11434/"
os.environ["CHATTY_REMOTE_MODEL"] = "qwen2.5:3b"

calls = []
behaviour = {}   # url prefix -> "ok" | "timeout" | "down" | "escalate"


class Timeout(Exception):
    pass


class _Resp:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass

    def json(self):
        return {"message": {"content": self.text}}


def _post(url, json=None, timeout=None):
    calls.append((url, json, timeout))
    remote = url.startswith("http://bigger-brain.example")
    which = "remote" if remote else "pi"
    if url.startswith("http://second-brain.example"):
        remote, which = True, "second"
    how = behaviour.get(which, "ok")
    if how == "timeout":
        raise Timeout("read timed out")
    if how == "down":
        raise ConnectionError("refused")
    if how == "escalate":
        return _Resp("ESCALATE")
    if which == "second":
        return _Resp("From the second brain. Two. Three. Four.")
    return _Resp("From the big brain. Sentence two. Sentence three. Four." if remote
                 else "From the Pi. Second. Third.")


sys.modules["requests"] = types.SimpleNamespace(post=_post)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import local_llm  # noqa: E402


def _reset(**how):
    calls.clear()
    behaviour.clear()
    behaviour.update(how)
    local_llm.BRAINS = local_llm.parse_brains("", "http://bigger-brain.example:11434/")


def test_off_without_a_url():
    # the setting's default is empty: nothing changes for anyone who doesn't set it
    assert "CHATTY_REMOTE_OLLAMA_URL\", \"\")" in open(local_llm.__file__).read()


def test_bigger_brain_answers_first():
    _reset()
    reply = local_llm.ask("why do cats purr", "t1")
    assert reply == "From the big brain. Sentence two. Sentence three."
    assert len(calls) == 1
    url, body, timeout = calls[0]
    assert url == "http://bigger-brain.example:11434/api/chat"   # trailing slash trimmed
    assert body["model"] == "qwen2.5:3b"
    # a short wait to reach it, then the usual wait for the answer
    assert timeout == (local_llm.REMOTE_CONNECT_TIMEOUT, local_llm.REMOTE_TIMEOUT)
    assert body["messages"][0]["content"] == local_llm.REMOTE_SYSTEM
    assert local_llm.last_model == "remote:qwen2.5:3b"


def test_explain_questions_go_to_the_bigger_brain_only():
    # the Pi model always passes "explain" up; the bigger brain gets a try
    _reset()
    assert local_llm.should_skip("explain how rainbows form")
    assert local_llm.ask("explain how rainbows form", "t2")
    _reset(remote="down")
    assert local_llm.ask("explain how rainbows form", "t2") is None
    assert all(c[0].startswith("http://bigger-brain") for c in calls)


def test_slow_or_down_falls_back_to_the_pi_and_rests():
    for how in ("timeout", "down"):
        _reset(remote=how)
        assert local_llm.ask("why do cats purr", "t3") == "From the Pi. Second."
        assert [c[0].startswith("http://bigger-brain") for c in calls] == [True, False]
        assert local_llm.last_model == local_llm.MODEL
        # for a while she doesn't knock again
        calls.clear()
        assert not local_llm.remote_ready()
        assert local_llm.ask("why is the sky blue", "t3") == "From the Pi. Second."
        assert len(calls) == 1 and not calls[0][0].startswith("http://bigger-brain")


def test_escalate_goes_up_without_asking_the_pi():
    _reset(remote="escalate")
    assert local_llm.ask("why do cats purr", "t4") is None
    assert len(calls) == 1
    assert local_llm.remote_ready()   # a pass isn't a failure


def test_private_questions_stay_on_the_pi():
    _reset()
    q = "remember my phone number is 555 123 4567"
    assert not local_llm.remote_suits(q)
    local_llm.ask(q, "t5")
    assert not any(c[0].startswith("http://bigger-brain") for c in calls)


def test_fresh_news_skips_both():
    _reset()
    assert not local_llm.remote_suits("what's the weather right now")
    assert local_llm.ask("what's the weather right now", "t6") is None
    assert calls == []


def test_warm_up_loads_both():
    _reset()
    local_llm.warm_up()
    urls = [c[0] for c in calls]
    assert any(u.startswith("http://bigger-brain") for u in urls)
    assert any(not u.startswith("http://bigger-brain") for u in urls)
    _reset(remote="down")
    local_llm.warm_up()   # a down VPS is harmless


def test_the_old_single_setting_still_works():
    brains = local_llm.parse_brains("", "http://bigger-brain.example:11434/")
    assert [(b.url, b.model, b.timeout) for b in brains] == [
        ("http://bigger-brain.example:11434", "qwen2.5:3b", local_llm.REMOTE_TIMEOUT)]
    assert local_llm.parse_brains("", "") == []        # nothing set: no bigger brain at all


def test_the_list_setting():
    brains = local_llm.parse_brains(
        "pi5=http://bigger-brain.example:11434/|qwen2.5:3b|30, http://second-brain.example:11434,"
        " , vps=http://x.example:11434|llama3.2:3b|oops", "http://ignored.example:11434")
    assert [(b.name, b.url, b.model, b.timeout) for b in brains] == [
        ("pi5", "http://bigger-brain.example:11434", "qwen2.5:3b", 30.0),
        ("2", "http://second-brain.example:11434", "qwen2.5:3b", local_llm.REMOTE_TIMEOUT),
        ("vps", "http://x.example:11434", "llama3.2:3b", local_llm.REMOTE_TIMEOUT)]


def _two_brains():
    local_llm.BRAINS = local_llm.parse_brains(
        "pi5=http://bigger-brain.example:11434|qwen2.5:3b|30, vps=http://second-brain.example:11434")


def test_brains_in_order_the_first_one_answers():
    _reset()
    _two_brains()
    assert local_llm.ask("why do cats purr", "t7") == "From the big brain. Sentence two. Sentence three."
    assert len(calls) == 1 and calls[0][2] == (local_llm.REMOTE_CONNECT_TIMEOUT, 30.0)


def test_first_brain_down_the_next_one_answers_then_it_rests():
    for how in ("timeout", "down"):
        _reset(remote=how)
        _two_brains()
        assert local_llm.ask("why do cats purr", "t8") == "From the second brain. Two. Three."
        assert [c[0].split("/")[2].split(".")[0] for c in calls] == ["bigger-brain", "second-brain"]
        assert local_llm.last_model == "remote:qwen2.5:3b"
        # the first one rests; the second is asked straight away next time
        calls.clear()
        assert local_llm.ask("why is the sky blue", "t8") == "From the second brain. Two. Three."
        assert len(calls) == 1 and calls[0][0].startswith("http://second-brain")


def test_all_brains_down_falls_back_to_the_pi():
    _reset(remote="down", second="timeout")
    _two_brains()
    assert local_llm.ask("why do cats purr", "t9") == "From the Pi. Second."
    assert len(calls) == 3 and not local_llm.remote_ready()


def test_an_escalate_ends_the_round():
    # the next brain runs the same kind of model: an honest pass is the answer
    _reset(remote="escalate")
    _two_brains()
    assert local_llm.ask("why do cats purr", "t10") is None
    assert len(calls) == 1 and local_llm.remote_ready()


def test_writing_and_warm_up_use_the_list():
    _reset(remote="down")
    _two_brains()
    text, model = local_llm.write("write a cheerful line", "system")
    assert text.startswith("From the second brain") and model == "remote:qwen2.5:3b"
    _reset()
    _two_brains()
    local_llm.warm_up()
    urls = [c[0] for c in calls]
    assert any("bigger-brain" in u for u in urls) and any("second-brain" in u for u in urls)


def test_will_try_and_the_address_is_never_printed():
    assert local_llm.will_try("explain how rainbows form")
    src = open(local_llm.__file__).read()
    for part in (src.split("def ask(")[1].split("def _ask_pi(")[0], src.split("def write(")[1]):
        assert "url}" not in part.replace("{brain.url}/api/chat", "")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
