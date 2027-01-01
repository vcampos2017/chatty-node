"""
Preview Babbage's engines on Chatty's face (the Ada Lovelace and Charles Babbage tribute) as
PNGs (Pillow, no pygame): the Analytical Engine part way through Ada's Bernoulli numbers, its
finale (B8 = -1/30), the Difference Engine mid-crank, and it reaching 1681 = 41 x 41.
Usage: python3 scripts/preview_engines.py [output_dir]
"""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("CHATTY_NIGHT_MODE", "0")    # full colors, whatever time it is
os.environ.setdefault("CHATTY_FORCE_THANKSGIVING", "0")
os.environ.setdefault("CHATTY_FORCE_HOLIDAY", "0")
import engine_art  # noqa: E402
from face_model import FaceModel  # noqa: E402
from preview_face import PILCanvas  # noqa: E402

W, H = 800, 480
T = 1_000_000.0


def frame(state, engine, seconds, level=0.0):
    face = FaceModel(W, H, rng=random.Random(5))
    face.set_rec("off")
    face.next_blink = 1e12
    face.set_state(state, now=T)
    face.set_engine(engine, now=T)
    face.set_level(level)
    steps = max(1, int(min(seconds, 4) * 30))
    for i in range(steps + 1):
        face.update(1 / 30, T + seconds - min(seconds, 4) + i * min(seconds, 4) / steps)
    c = PILCanvas(W, H)
    face.draw(c, T + seconds)
    return c.image()


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "engines_preview"
    os.makedirs(out, exist_ok=True)
    op = engine_art.OP_SECONDS
    finale = len(engine_art.PROGRAM) * op + 2
    for name, kw in [("engines-ada-working.png", dict(state="idle", engine="300:ada", seconds=op * 28 + op * 0.5)),
                     ("engines-ada-talking.png", dict(state="speaking", engine="300:ada", seconds=op * 12 + op * 0.9, level=0.6)),
                     ("engines-ada-done.png", dict(state="idle", engine="300:ada", seconds=finale)),
                     ("engines-babbage-crank.png", dict(state="idle", engine="300:babbage",
                                                        seconds=engine_art.STEP_SECONDS * 9.3)),
                     ("engines-babbage-1681.png", dict(state="idle", engine="300:babbage",
                                                       seconds=engine_art.STEP_SECONDS * engine_art.LAST_N + 1))]:
        path = os.path.join(out, name)
        frame(**kw).save(path)
        print("wrote", path)
