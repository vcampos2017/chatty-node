"""
Preview the word game's party line on Chatty's face as PNGs (Pillow, no pygame): a hop
while the phrase travels, and the reveal.
Usage: python3 scripts/preview_telephone.py [output_dir]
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
LINE = "Chatty,Rain,Garden,Lightning,Clock,Matrix"
FRAMES = {
    "telephone-hop.png": ("speaking", f"phone:3|{LINE}|the soggy cat sat on the sparkly mat|1,6", 0.45),
    "telephone-reveal.png": ("mischief_talk", f"phone:reveal|{LINE}|the glowing soggy cat sat on the "
                             f"sparkly punctual mat|1,2,7,8|the cat sat on the mat", 2.0),
}


def frame(state, message, seconds):
    face = FaceModel(W, H, rng=random.Random(5))
    face.set_rec("off")
    face.next_blink = 1e12
    face.set_state(state, now=T)
    face.set_phone(message.split(":", 1)[1], now=T)
    face.set_level(0.5)
    steps = max(1, int(seconds * 30))
    for i in range(steps + 1):
        face.update(1 / 30, T + i * seconds / steps)
    c = PILCanvas(W, H)
    face.draw(c, T + seconds)
    return c.image()


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "telephone_preview"
    os.makedirs(out, exist_ok=True)
    for name, (state, msg, secs) in FRAMES.items():
        path = os.path.join(out, name)
        frame(state, msg, secs).save(path)
        print("wrote", path)
