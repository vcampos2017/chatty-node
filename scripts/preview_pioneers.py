"""
Preview Alan Turing's and Herman Hollerith's machines on Chatty's face (pioneers.py) as PNGs
(Pillow, no pygame): the Turing machine mid-count and at 31 (11111), Hollerith's tabulator
with a card under the pins and later in the run.
Usage: python3 scripts/preview_pioneers.py [output_dir]
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("CHATTY_NIGHT_MODE", "0")    # full colors, whatever time it is
os.environ.setdefault("CHATTY_FORCE_THANKSGIVING", "0")
os.environ.setdefault("CHATTY_FORCE_HOLIDAY", "0")
import pioneer_art  # noqa: E402
from preview_engines import frame  # noqa: E402

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "pioneers_preview"
    os.makedirs(out, exist_ok=True)
    step, card = pioneer_art.TURING_STEP, pioneer_art.CARD_SECONDS
    finale = len(pioneer_art.TURING_STEPS) * step + 2
    for name, kw in [("turing-counting.png", dict(state="idle", engine="300:turing", seconds=step * 47.2)),
                     ("turing-talking.png", dict(state="speaking", engine="300:turing", seconds=step * 90.5, level=0.6)),
                     ("turing-31.png", dict(state="idle", engine="300:turing", seconds=finale)),
                     ("hollerith-ding.png", dict(state="idle", engine="300:hollerith", seconds=card * 7.5)),
                     ("hollerith-sorting.png", dict(state="speaking", engine="300:hollerith",
                                                    seconds=card * 41.88, level=0.5))]:
        path = os.path.join(out, name)
        frame(**kw).save(path)
        print("wrote", path)
