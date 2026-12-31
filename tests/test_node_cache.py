import os
import stat
import sys
import tempfile
import time

FOLDER = tempfile.mkdtemp()
os.environ["CHATTY_NODE_CACHE"] = os.path.join(FOLDER, "nodes.json")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import node_cache  # noqa: E402
import nodes  # noqa: E402

GREEN = {"metrics": {"soil_moisture_percent": 62, "soil_voltage": 1.4, "air_temperature_f": 71,
                     "soil_moisture_band": "wet"}, "node": "greenhouse-node"}


def _no_web(url):
    raise AssertionError("asked the web page although the node network had it: " + url)


def _fresh_start():
    try:
        os.remove(node_cache.cache_file())
    except OSError:
        pass


def test_pondering_uses_what_the_network_said():
    _fresh_start()
    w = node_cache.Writer()
    w.on_data("greenhouse", GREEN)
    w.on_data("rain", {"rain_mm": 5.08, "rate_mm_hr": 0, "tip_count": 18})
    saved = nodes.get_json
    nodes.get_json = _no_web
    try:
        g = nodes.read_greenhouse(rain=lambda: None)
        r = nodes.read_rain()
    finally:
        nodes.get_json = saved
    assert g.ok and g.big == "62%" and g.state == "wet" and g.detail.startswith("71 F")
    assert r.ok and r.big == '0.20"', r.big          # 5.08 mm = 0.20 in


def test_the_file_is_private():
    _fresh_start()
    node_cache.Writer().on_data("rain", {"rain_in": 0.1})
    mode = stat.S_IMODE(os.stat(node_cache.cache_file()).st_mode)
    assert mode == 0o600, oct(mode)


def test_old_or_missing_readings_ask_the_web_page():
    _fresh_start()
    asked = []

    def web(url):
        asked.append(url)
        return GREEN

    saved = nodes.get_json
    nodes.get_json = web
    try:
        assert nodes.read_greenhouse(rain=lambda: None).ok      # nothing heard yet
        node_cache.Writer(clock=lambda: time.time() - 3600).on_data("greenhouse", GREEN)
        assert nodes.read_greenhouse(rain=lambda: None).ok      # an hour old: too stale
        node_cache.Writer().on_data("greenhouse", {"air_temperature_f": 70})
        assert nodes.read_greenhouse(rain=lambda: None).ok      # no soil in it
    finally:
        nodes.get_json = saved
    assert len(asked) == 3


def test_only_her_neighbors_and_never_a_crash():
    _fresh_start()
    w = node_cache.Writer()
    w.on_data("stranger", {"x": 1})
    w.on_data("rain", "not a dict")
    assert node_cache.latest("stranger") is None and node_cache.latest("rain") is None
    with open(node_cache.cache_file(), "w") as f:
        f.write("{garbled")
    assert node_cache.latest("greenhouse") is None


def test_fresh_zero_turns_it_off():
    _fresh_start()
    node_cache.Writer().on_data("rain", {"rain_in": 0.1})
    os.environ["CHATTY_NODE_FRESH"] = "0"
    try:
        assert node_cache.latest("rain") is None
    finally:
        del os.environ["CHATTY_NODE_FRESH"]
    assert node_cache.latest("rain") == {"rain_in": 0.1}


def test_lightning_from_the_network_or_its_web_page():
    _fresh_start()
    now = time.time()
    node_cache.Writer().on_data("lightning", {"sensor": "ok", "storm_active": False, "strikes_today": 2,
                                              "last_strike": {"ts": now - 600, "distance_mi": 4.3}})
    saved = nodes.get_json
    nodes.get_json = _no_web
    try:
        r = nodes.read_lightning(now=now)
    finally:
        nodes.get_json = saved
    assert r.ok and r.big == "2" and r.label == "strikes today" and r.detail == "last 10 min ago, 4.3 mi"
    web = nodes.read_lightning(fetch=lambda url: {"node": "lightning-node",
                                                  "metrics": {"sensor": "missing", "strikes_today": 0}})
    assert web.ok and web.mood == "puzzled" and "sensor" in web.comment
    assert not nodes.read_lightning(fetch=lambda url: 1 / 0).ok
    assert "lightning" in nodes.NODES and nodes.NODES["lightning"]["icon"] == "bolt"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
