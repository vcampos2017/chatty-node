"""
One speaker, taken in turns (2026-12-24, with the fireside sounds).

Her USB speakerphone is opened with plughw (no mixing), so only one aplay can use it at a
time. Something that keeps the speaker for a long while in the background (the fireside
room's crackle and music box, fireside_sound.py) registers a `hold` function here; every
other sound (her voice, chimes, the piano, Morse beeps, the Red Alert tone) calls
`before_play()` first, which asks those background sounds to let go of the speaker and
waits until they have. With nothing registered it does nothing.
"""
from __future__ import annotations

import time
from typing import Callable, List

_holders: List[Callable[[], None]] = []
last_used = 0.0          # when something last asked for the speaker


def register(hold: Callable[[], None]) -> None:
    """hold() must stop the background sound and return once the speaker is free."""
    if hold not in _holders:
        _holders.append(hold)


def unregister(hold: Callable[[], None]) -> None:
    if hold in _holders:
        _holders.remove(hold)


def before_play() -> None:
    """Call right before opening the speaker. Never raises."""
    global last_used
    last_used = time.time()
    for hold in list(_holders):
        try:
            hold()
        except Exception as e:      # a background sound must never stop her from talking
            print(f"(speaker: couldn't pause a background sound: {e!r})", flush=True)
