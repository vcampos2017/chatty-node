"""
Preview Joseph Marie Jacquard's loom on Chatty's face (jacquard.py) as PNGs (Pillow, no
pygame): the shuttle running mid-flower, the batten beating in, the finished flowers and
leaves, and her little woven portrait.
Usage: python3 scripts/preview_jacquard.py [output_dir]
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("CHATTY_NIGHT_MODE", "0")    # full colors, whatever time it is
os.environ.setdefault("CHATTY_FORCE_THANKSGIVING", "0")
os.environ.setdefault("CHATTY_FORCE_HOLIDAY", "0")
import loom_art  # noqa: E402
from preview_engines import frame  # noqa: E402

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "jacquard_preview"
    os.makedirs(out, exist_ok=True)
    pick, design = loom_art.PICK_SECONDS, loom_art.DESIGN_SECONDS
    for name, kw in [("jacquard-shuttle.png", dict(state="idle", engine="300:jacquard", seconds=pick * 19.5)),
                     ("jacquard-talking.png", dict(state="speaking", engine="300:jacquard", seconds=pick * 24.78, level=0.6)),
                     ("jacquard-flowers.png", dict(state="idle", engine="300:jacquard", seconds=design - 1)),
                     ("jacquard-portrait.png", dict(state="idle", engine="300:jacquard", seconds=design * 2 - 1)),
                     ("jacquard-portrait-weaving.png", dict(state="speaking", engine="300:jacquard",
                                                            seconds=design + pick * 20.45, level=0.4))]:
        path = os.path.join(out, name)
        frame(**kw).save(path)
        print("wrote", path)
