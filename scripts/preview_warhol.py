"""
Preview pop art Chatty (the Andy Warhol tribute) as PNGs (Pillow, no pygame): the
four-color portrait, a node famous for 15 minutes, her talking while you're the
star, and the last seconds ("That's 15 minutes!").
Usage: python3 scripts/preview_warhol.py [output_dir]
"""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("CHATTY_NIGHT_MODE", "0")    # full colors, whatever time it is
os.environ.setdefault("CHATTY_FORCE_THANKSGIVING", "0")
from face_model import FaceModel  # noqa: E402
from preview_face import PILCanvas  # noqa: E402

W, H = 800, 480
T = 1_000_000.0


def frame(state, pop, seconds=3.0, level=0.0):
    face = FaceModel(W, H, rng=random.Random(5))
    face.set_rec("off")
    face.next_blink = 1e12
    face.set_state(state, now=T)
    face.set_pop(pop, now=T)
    face.set_level(level)
    steps = max(1, int(seconds * 30))
    for i in range(steps + 1):
        face.update(1 / 30, T + i * seconds / steps)
    c = PILCanvas(W, H)
    face.draw(c, T + seconds)
    return c.image()


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "warhol_preview"
    os.makedirs(out, exist_ok=True)
    for name, kw in [("warhol-portrait.png", dict(state="idle", pop="60", seconds=4.2)),
                     ("warhol-famous-node.png", dict(state="idle", pop="900:RAIN GAUGE", seconds=118)),
                     ("warhol-famous-you.png", dict(state="speaking", pop="900:YOU", level=0.6)),
                     ("warhol-bow.png", dict(state="idle", pop="900:GREENHOUSE", seconds=895))]:
        path = os.path.join(out, name)
        frame(**kw).save(path)
        print("wrote", path)
