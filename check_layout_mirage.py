#!/usr/bin/env python3
"""check_layout_mirage.py — layout gate using the 22 MB Mirage vision model.

Checks, on sampled frames:
  1. every text box inside the safe area (120 px sides, 120 top, 250 bottom at 1080x1920)
  2. a character is detected and its height fraction is in range
  3. a prop box does not overlap the character's head region

Coordinates from Mirage are 0-1000 relative to the image.

usage: check_layout_mirage.py <video> [--frames 6] [--height 0.40,0.65]
"""
import os
import subprocess
import sys
import tempfile

import os
os.environ.setdefault('HF_HUB_OFFLINE', '1')
import cactus
from PIL import Image

TOL = 8
SAFE = {"left": 111 - TOL, "right": 889 + TOL, "top": 62 - TOL, "bottom": 870 + TOL}
CHARS = {"person", "man", "woman", "boy", "girl", "character", "stick figure",
         "people", "child"}
PROPS = {"phone", "clock", "bulb", "check", "desk", "chair", "laptop", "book",
         "lightbulb", "mark", "checkmark"}


def iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    if x2 <= x1 or y2 <= y1:
        return 0.0
    inter = (x2 - x1) * (y2 - y1)
    area = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])) or 1
    return inter / area


def main():
    video = sys.argv[1]
    n = int(sys.argv[sys.argv.index("--frames") + 1]) if "--frames" in sys.argv else 6
    no_char = "--no-character" in sys.argv
    hmin, hmax = (0.42, 0.62)
    if "--height" in sys.argv:
        hmin, hmax = [float(x) for x in sys.argv[sys.argv.index("--height") + 1].split(",")]
    tmp = tempfile.mkdtemp(prefix="mirage-")
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                         "format=duration", "-of", "csv=p=0", video]).decode().strip())
    vision = cactus.Mirage()
    fails, notes, heights = [], [], []
    missing = 0
    for i in range(n):
        t = dur * (i + 0.5) / n
        p = os.path.join(tmp, f"f{i}.png")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", video,
                        "-frames:v", "1", p], check=True)
        r = vision.describe(p, sections=["objects", "text"], fields=["bbox", "score"])
        objs = r.get("objects", [])
        texts = r.get("text", [])
        chars = [o for o in objs if (o.get("name") or "").lower() in CHARS
                 and o.get("score", 0) >= 0.40]
        if not chars:
            if not no_char:
                missing += 1
            for tx in texts:
                if tx.get("score", 0) >= 0.30:
                    x1, y1, x2, y2 = tx["bbox"]
                    if x1 < SAFE["left"] or x2 > SAFE["right"] or y1 < SAFE["top"] or y2 > SAFE["bottom"]:
                        fails.append(f"{t:.1f}s: text '{tx.get('string','')[:20]}' bbox={tx['bbox']} outside safe")
            notes.append(f"{t:.1f}s (no character) texts={len(texts)}")
            continue
        c = max(chars, key=lambda o: (o["bbox"][3] - o["bbox"][1]))
        bb = c["bbox"]
        hfrac = (bb[3] - bb[1]) / 1000
        heights.append(hfrac)
        if hfrac < 0.35:
            fails.append(f"{t:.1f}s: character too small ({hfrac:.2f})")
        head = [bb[0], bb[1], bb[2], bb[1] + (bb[3] - bb[1]) * 0.28]
        for o in objs:
            nm = (o.get("name") or "").lower()
            if nm in PROPS and o.get("score", 0) >= 0.30:
                if iou(o["bbox"], head) > 0.25:
                    fails.append(f"{t:.1f}s: '{nm}' overlaps the head")
        for tx in texts:
            if tx.get("score", 0) < 0.30:
                continue
            x1, y1, x2, y2 = tx["bbox"]
            if x1 < SAFE["left"] or x2 > SAFE["right"] or y1 < SAFE["top"] or y2 > SAFE["bottom"]:
                fails.append(f"{t:.1f}s: text '{tx.get('string','')[:24]}' bbox={tx['bbox']} outside safe")
        notes.append(f"{t:.1f}s person={hfrac:.2f} texts={len(texts)} objs={len(objs)}")
    subprocess.run(["rm", "-rf", tmp])
    if not no_char and missing > max(1, n // 2):
        fails.append(f"character not detected in {missing}/{n} frames")
    if heights:
        med = sorted(heights)[len(heights) // 2]
        print(f"  median character height {med:.2f} (target {hmin}-{hmax})")
        if not (hmin <= med <= hmax):
            fails.append(f"median character height {med:.2f} outside {hmin}-{hmax}")
    for note in notes:
        print(" ", note)
    if fails:
        for f in fails:
            print("FAIL:", f)
        return 1
    print("PASS: layout (Mirage)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
