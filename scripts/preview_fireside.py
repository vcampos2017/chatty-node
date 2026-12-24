"""
Preview Chatty's fireside room as PNGs (Pillow, no pygame): the decorated room on
Christmas Eve (sleigh across the moon), Christmas Day (full stockings), talking by the
fire, dozing by the fire, her antenna lighting up when the rain node checks in, and the plain
room the rest of the year.
Usage: python3 scripts/preview_fireside.py [output_dir]
"""
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("CHATTY_NIGHT_MODE", "0")
os.environ["CHATTY_CURIOSITY"] = "0"
os.environ["CHATTY_GAMES"] = "0"
os.environ["CHATTY_DOODLES"] = "0"
from face_model import FaceModel  # noqa: E402
from preview_face import PILCanvas  # noqa: E402

W, H = 800, 480


def at(y, mo, d, hh, mm):
    return time.mktime((y, mo, d, hh, mm, 0, 0, 0, -1))


def frame(start, state="idle", seconds=4.0, level=0.0, sleigh=False, ping=None):
    face = FaceModel(W, H, rng=random.Random(3))
    face.set_rec("off")
    face.next_blink = 1e12
    face.set_fireside("", now=start)
    face.set_state(state, now=start)
    if sleigh:
        face.fireside.next_sleigh = start + seconds - 3.2
    if ping:
        face.set_fireside("ping:" + ping, now=start + seconds - 0.3)
    steps = max(1, int(seconds * 15))
    for i in range(steps + 1):
        t = start + i * seconds / steps
        face.set_level(level)
        face.update(1 / 15, t)
        c = PILCanvas(W, H)
        face.draw(c, t)       # the fire moves only while it's drawn
    return c.image()


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "fireside_preview"
    os.makedirs(out, exist_ok=True)
    shots = [("fireside-christmas-eve.png", dict(start=at(2026, 12, 24, 21, 10), sleigh=True)),
             ("fireside-christmas-day.png", dict(start=at(2026, 12, 25, 9, 30))),
             ("fireside-talking.png", dict(start=at(2026, 12, 24, 19, 45), state="speaking", level=0.8)),
             ("fireside-dozing.png", dict(start=at(2026, 12, 24, 23, 5), state="sleepy")),
             ("fireside-antenna.png", dict(start=at(2026, 12, 24, 20, 20), ping="rain")),
             ("fireside-year-round.png", dict(start=at(2027, 3, 14, 20, 0)))]
    for name, kw in shots:
        path = os.path.join(out, name)
        frame(**kw).save(path)
        print("wrote", path)
