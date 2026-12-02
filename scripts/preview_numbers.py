"""
Preview Chatty's Number Board as PNGs (Pillow, no pygame): a slide while she talks, and
the bottom line.
Usage: python3 scripts/preview_numbers.py [output_dir]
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
SLIDES = {
    "numbers-slide.png": "slide|1|3|up|78|°F|Greenhouse high|Warmest in 12 days",
    "numbers-streak.png": "slide|2|3||9|days|Dry streak|Longest dry run in my book",
    "numbers-pressure.png": "slide|3|3|down|1004|mb|Pressure low|Lowest in 6 days",
    "numbers-verdict.png": "verdict|D-R-Y",
}


def frame(message, seconds=2.0, level=0.5):
    face = FaceModel(W, H, rng=random.Random(5))
    face.set_rec("off")
    face.next_blink = 1e12
    face.set_state("speaking", now=T)
    face.set_numbers(message, now=T)
    face.set_level(level)
    steps = max(1, int(seconds * 30))
    for i in range(steps + 1):
        face.update(1 / 30, T + i * seconds / steps)
    c = PILCanvas(W, H)
    face.draw(c, T + seconds)
    return c.image()


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "numbers_preview"
    os.makedirs(out, exist_ok=True)
    for name, msg in SLIDES.items():
        path = os.path.join(out, name)
        frame(msg).save(path)
        print("wrote", path)
