"""
Asking the other nodes how they're doing (read-only).

Each node is a small web service that answers GET /status with JSON. Chatty only
ever READS from them: she never sends commands (no watering, no switches).

Settings (in /etc/chatty/secrets.env):
    CHATTY_GREENHOUSE_URL   greenhouse status   (default http://greenhouse-pi.local:5000/status)
    CHATTY_RAIN_URL         rain gauge status   (default http://rain-node:5000/status)
    CHATTY_LIGHTNING_URL    lightning status    (default http://lightning-node:5000/status)
    CHATTY_NODES            which ones she asks (default "greenhouse,rain"; add ",lightning")
    CHATTY_SOIL_DRY         soil % she worries about (default 35)

Tailscale names work too, e.g. CHATTY_GREENHOUSE_URL=http://greenhouse-pi:5000/status

What the node network already said comes first: the voice node keeps each node's last
MQTT reading in a small in-memory file (node_cache.py). Only when that is missing or
older than CHATTY_NODE_FRESH (15 min) does she ask the node's web page.
"""
from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

import soil as soil_mod  # how dry: the greenhouse's own label first (soil.py)

try:
    import node_cache
except ImportError:  # running from another folder
    from . import node_cache  # type: ignore

try:
    import rain_hold
except ImportError:  # running from another folder
    from . import rain_hold  # type: ignore

TIMEOUT = float(os.getenv("CHATTY_NODE_TIMEOUT", "4"))
SOIL_DRY = float(os.getenv("CHATTY_SOIL_DRY", "35"))
SOIL_OK = 50.0


@dataclass
class Reading:
    node: str                     # "greenhouse"
    ok: bool                      # did the node answer?
    big: str = ""                 # the headline number, e.g. "42%"
    label: str = ""               # what the number is, e.g. "soil moisture"
    detail: str = ""              # a second fact, e.g. "78 F inside"
    comment: str = ""             # Chatty's reaction
    mood: str = "happy"           # happy / puzzled / worried
    spoken: str = ""              # said out loud only when it matters (alert)
    state: str = ""               # soil: "dry" / "okay" / "wet" (soil.py: the greenhouse's own label first)
    hold: str = ""                # why a thirsty nag waits, e.g. "it rained about 2 hours ago"
    raw: dict = field(default_factory=dict)


def get_json(url: str, timeout: float = TIMEOUT) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "chatty-node"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "ignore"))


def heard(node: str) -> Optional[dict]:
    """The node's last reading from the node network, if it's fresh (node_cache.py)."""
    try:
        return node_cache.latest(node)
    except Exception as e:   # a strange file must never stop the face
        print("Node cache unreadable:", repr(e), flush=True)
        return None


# ----------------------------
# greenhouse
# ----------------------------

def greenhouse_url() -> str:
    return os.getenv("CHATTY_GREENHOUSE_URL", "http://greenhouse-pi.local:5000/status")


def read_greenhouse(fetch: Optional[Callable[[str], dict]] = None,
                    rain: Optional[Callable[[], Optional[str]]] = None) -> Reading:
    rain = rain or rain_hold.reason
    try:
        body = None if fetch else heard("greenhouse")
        if body is not None:
            m = body.get("metrics") if isinstance(body.get("metrics"), dict) else body
            if "soil_moisture_percent" not in m:
                body = None             # no soil in that reading: ask the web page
        if body is None:
            m = (fetch or get_json)(greenhouse_url()).get("metrics", {})
        soil = float(m["soil_moisture_percent"])
    except Exception as e:
        print("Greenhouse didn't answer:", repr(e), flush=True)
        return Reading("greenhouse", False, comment="No answer. Maybe the greenhouse is napping.",
                       mood="puzzled")
    temp = m.get("air_temperature_f")
    detail = f"{float(temp):.0f} F inside" if temp is not None else ""
    import co2
    air = co2.short(m)                   # "CO2 640" from the SCD-40, if it has one
    if air:
        detail = f"{detail}, {air}" if detail else air
    volts = m.get("soil_voltage")
    if volts is not None and abs(float(volts)) < 0.05:
        # 0 volts reads as "100% wet", but really means the soil probe isn't connected
        big = f"{float(temp):.0f} F" if temp is not None else "?"
        return Reading("greenhouse", True, big=big, label="inside the greenhouse",
                       detail="soil probe: no signal",
                       comment="I can't feel the soil. Is the probe unplugged?", mood="puzzled", raw=m)
    r = Reading("greenhouse", True, big=f"{soil:.0f}%", label="soil moisture", detail=detail, raw=m)
    r.state = soil_mod.of(m)             # the greenhouse's own call (soil.py)
    if r.state == "dry":
        r.comment, r.mood = "The plants are thirsty!", "worried"
        r.spoken = (f"Just so you know, the greenhouse soil is down to {soil:.0f} percent. "
                    "The plants are thirsty.")
        try:
            why = rain()
        except Exception:
            why = None
        if why:
            # rain just fell or is about to: no nag (see rain_hold.py), just say why
            r.hold = why
            r.comment, r.mood, r.spoken = f"Dry, but {why}.", "happy", ""
            print(f"Greenhouse soil {soil:.0f}%: holding the thirsty nag, {why}", flush=True)
    elif r.state == "okay":
        r.comment = "Doing okay. Water soon?"
    else:
        r.comment = "Nice and damp. Happy plants."
    if temp is not None and float(temp) >= 100:
        r.comment, r.mood = "It's really hot in there!", "worried"
        r.spoken = r.spoken or f"Heads up, it's {float(temp):.0f} degrees in the greenhouse."
    return r


# ----------------------------
# rain gauge
# ----------------------------

def rain_url() -> str:
    return os.getenv("CHATTY_RAIN_URL", "http://rain-node:5000/status")


def read_rain(fetch: Optional[Callable[[str], dict]] = None) -> Reading:
    try:
        d = None if fetch else heard("rain")
        if d is not None and d.get("rain_in") is None:
            if d.get("rain_mm") is not None:
                d = dict(d, rain_in=float(d["rain_mm"]) / 25.4)
            else:
                d = None                # no total in that reading: ask the web page
        if d is None:
            d = (fetch or get_json)(rain_url())
        rain_in = float(d.get("rain_in", 0))
        rate = float(d.get("rate_mm_hr", 0))
    except Exception as e:
        print("Rain gauge didn't answer:", repr(e), flush=True)
        return Reading("rain", False, comment="No answer from the rain gauge. Dozing, maybe?",
                       mood="puzzled")
    r = Reading("rain", True, big=f'{rain_in:.2f}"', label="of rain", raw=d)
    if rate > 0:
        r.detail = f"{rate:.1f} mm/hr right now"
        r.comment = "It's raining! Good for the garden."
    elif rain_in > 0:
        r.comment = "We got some rain."
    else:
        r.comment = "Dry so far."
    return r


# ----------------------------
# lightning detector
# ----------------------------

def lightning_url() -> str:
    return os.getenv("CHATTY_LIGHTNING_URL", "http://lightning-node:5000/status")


def read_lightning(fetch: Optional[Callable[[str], dict]] = None, now: Optional[float] = None) -> Reading:
    import time
    now = time.time() if now is None else now
    try:
        d = None if fetch else heard("lightning")
        if d is None:
            d = (fetch or get_json)(lightning_url())
            d = d.get("metrics") if isinstance(d.get("metrics"), dict) else d
        strikes = int(d.get("strikes_today") or 0)
    except Exception as e:
        print("Lightning node didn't answer:", repr(e), flush=True)
        return Reading("lightning", False, comment="No answer from the lightning node. Resting?",
                       mood="puzzled")
    r = Reading("lightning", True, big=str(strikes),
                label="strike today" if strikes == 1 else "strikes today", raw=d)
    last = d.get("last_strike") if isinstance(d.get("last_strike"), dict) else None
    if last and last.get("ts"):
        mins = max(0, int((now - float(last["ts"])) / 60))
        when = f"{mins} min ago" if mins < 90 else f"{mins // 60} h ago"
        far = f", {last['distance_mi']} mi" if last.get("distance_mi") is not None else ""
        r.detail = f"last {when}{far}"
    if d.get("sensor") == "missing":
        r.comment, r.mood = "Its sensor isn't answering. A loose wire?", "puzzled"
    elif d.get("storm_active"):
        r.comment = "There's a storm around! Stay inside."
    elif strikes:
        r.comment = "Some sparks today. Quiet now."
    else:
        r.comment = "Calm skies. Not a spark."
    return r


# ----------------------------
# which nodes, and what she wonders about each
# ----------------------------

NODES: Dict[str, dict] = {
    "greenhouse": dict(read=read_greenhouse, title="Greenhouse", icon="sprout",
                       asking="Asking the greenhouse...",
                       questions=["What's the soil moisture in the greenhouse?",
                                  "I wonder how the plants are doing...",
                                  "Is the greenhouse thirsty?"]),
    "rain": dict(read=read_rain, title="Rain gauge", icon="rain",
                 asking="Asking the rain gauge...",
                 questions=["Did it rain today?", "I wonder if it's raining..."]),
    "lightning": dict(read=read_lightning, title="Lightning", icon="bolt",
                      asking="Asking the lightning node...",
                      questions=["Any lightning today?", "I wonder if there's a storm nearby..."]),
}


def enabled() -> List[str]:
    names = [n.strip() for n in os.getenv("CHATTY_NODES", "greenhouse,rain").split(",")]
    return [n for n in names if n in NODES]


def read(node: str) -> Reading:
    try:
        return NODES[node]["read"]()
    except Exception as e:  # never let a node crash the face
        print(f"Node {node} check failed:", repr(e), flush=True)
        return Reading(node, False, comment="Hmm, something went wrong asking.", mood="puzzled")
