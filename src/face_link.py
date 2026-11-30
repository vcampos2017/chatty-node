"""
Tell Chatty's face what's happening. Fire-and-forget UDP, so the voice node
never waits on (or breaks because of) the face.
"""
import os
import socket

_ADDR = ("127.0.0.1", int(os.getenv("CHATTY_FACE_PORT", "47474")))
_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)


def _send(msg: str) -> None:
    try:
        _sock.sendto(msg.encode("utf-8"), _ADDR)
    except OSError:
        pass  # face not running: that's fine


def state(name: str) -> None:
    """idle, listening, thinking, speaking, puzzled, sleepy, resting,
    mischief, mischief_talk, love, love_talk,
    actually, actually_talk,
    snapped, snapped_talk, tiny, tiny_talk, morse or piano"""
    _send(f"state:{name}")


def level(value: float) -> None:
    """Mouth openness while speaking, 0..1."""
    _send(f"level:{max(0.0, min(1.0, value)):.2f}")


def ponder(node: str = "") -> None:
    """Have the face wonder about another node now ('' = the next one)."""
    _send(f"ponder:{node}")


def caption(text: str) -> None:
    """Show the words Chatty heard at the top of the screen ('' clears)."""
    _send(f"heard:{(text or '')[:300]}")


def notice(text: str) -> None:
    """Show a notice on screen (night mode: shown instead of spoken). It
    stays until someone taps the screen, or until it is CHATTY_NOTICE_HOURS
    old (default 12). The same text again replaces the older copy."""
    _send(f"notice:{(text or '')[:300]}")


def listen(seconds: float) -> None:
    """Show the listening timer bar for this many seconds."""
    _send(f"listen:{seconds:.1f}")


def rec(mode: str) -> None:
    """Recording indicator: 'full' (REC), 'private', 'stats' or 'off'."""
    _send(f"rec:{mode}")


def play() -> None:
    """Start a tic-tac-toe game with the person (they tap squares)."""
    _send("play:1")


def doodle(style: str = "") -> None:
    """Draw something on the screen (screensaver): '', 'spiro', 'stars', 'rain', 'fractal'
    or one fractal ('mandel', 'julia', 'fern', 'snowflake', 'tree', 'dragon')."""
    _send(f"doodle:{style}")


def chess(node: str = "") -> None:
    """Play chess with another node now: '' (she picks) or e.g. 'rain' (see chess_match.py)."""
    _send(f"chess:{node}")


def trickster(what: str = "") -> None:
    """Who's the Trickster? '' starts a game, 'meeting' rings the bell, 'vote:rain' votes (see trickster.py)."""
    _send(f"trickster:{what}" if what else "trickster")


def night_red(value: str) -> None:
    """The red night-vision glow: 'on' (until morning), 'off' (for tonight) or 'auto' (see night_red.py)."""
    _send(f"nightred:{value}")


def forecast_hat(on: bool = True, seconds: float = 240) -> None:
    """Her weather forecaster hat: on while she talks weather (at most `seconds`, so it
    never sticks), off with a tip of the hat a moment later (see forecast_hat.py)."""
    _send(f"forecast:{seconds:.0f}" if on else "forecast:off")


def send(msg: str) -> None:
    """Any raw face message, e.g. 'sky:rain' or 'sky:strike:4.3' (see sky.py)."""
    _send(msg)
