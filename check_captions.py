#!/usr/bin/env python3
"""check_captions.py — caption format and placement gate.

A. HTML side (when hf/<name>/index.html exists): every caption chunk is 2-6 words
   and never ends on a stopword.
B. Frame side (Mirage OCR on sampled frames): all caption text in one vertical band,
   inside the safe area, with no two boxes overlapping.

usage: check_captions.py <video> [--frames 6] [--html hf/<name>]
"""
import os
import re
import subprocess
import sys
import tempfile

import os
os.environ.setdefault('HF_HUB_OFFLINE', '1')
import cactus

STOP = {"and", "the", "a", "to", "of", "or", "but", "so", "in", "on", "with", "that"}
SAFE = {"left": 103, "right": 897, "top": 54, "bottom": 878}
BAND = 0.14  # max vertical spread of caption centres, fraction of frame height


def html_checks(video):
    name = os.path.splitext(os.path.basename(video))[0]
    path = os.path.normpath(f"{os.path.dirname(os.path.abspath(video))}/../hf/{name}/index.html")
    if not os.path.exists(path):
        return []
    text = open(path).read()
    fails = []
    groups = re.findall(r'class="clip capclip"[^>]*>(.*?)</div>', text, re.S)
    for g in groups:
        words = re.findall(r'class="cw">([^<]+)', g)
        if not words:
            continue
        if not (2 <= len(words) <= 6):
            fails.append(f"chunk {len(words)} words: {' '.join(words)[:40]}")
        last = words[-1].lower().strip(".,;:!?")
        if last in STOP:
            fails.append(f"chunk ends on stopword: {' '.join(words)[:40]}")
    print(f"  html chunks={len(groups)}")
    return fails


def main():
    video = sys.argv[1]
    n = int(sys.argv[sys.argv.index("--frames") + 1]) if "--frames" in sys.argv else 6
    fails = html_checks(video)
    tmp = tempfile.mkdtemp(prefix="cap-")
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                         "format=duration", "-of", "csv=p=0", video]).decode().strip())
    vision = cactus.Mirage()
    for i in range(n):
        t = dur * (i + 0.5) / n
        p = os.path.join(tmp, f"f{i}.png")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", video,
                        "-frames:v", "1", p], check=True)
        r = vision.describe(p, sections=["text"], fields=["bbox", "score"])
        boxes = [t2["bbox"] for t2 in r.get("text", []) if t2.get("score", 0) >= 0.35
                 and len(t2.get("string", "").strip()) > 2]
        if not boxes:
            continue
        centres = [(b[1] + b[3]) / 2000 for b in boxes]
        spread = max(centres) - min(centres)
        if spread > BAND:
            fails.append(f"{t:.1f}s: caption split across {spread:.0%} of height")
        for b in boxes:
            x1, y1, x2, y2 = b
            if x1 < SAFE["left"] or x2 > SAFE["right"] or y1 < SAFE["top"] or y2 > SAFE["bottom"]:
                fails.append(f"{t:.1f}s: text outside safe {b}")
        for a in range(len(boxes)):
            for c in range(a + 1, len(boxes)):
                ax1, ay1, ax2, ay2 = boxes[a]
                bx1, by1, bx2, by2 = boxes[c]
                ix = max(0, min(ax2, bx2) - max(ax1, bx1))
                iy = max(0, min(ay2, by2) - max(ay1, by1))
                inter = ix * iy
                small = min((ax2 - ax1) * (ay2 - ay1), (bx2 - bx1) * (by2 - by1)) or 1
                if inter / small > 0.25:
                    fails.append(f"{t:.1f}s: caption boxes overlap")
    subprocess.run(["rm", "-rf", tmp])
    if fails:
        for f in fails[:10]:
            print("FAIL:", f)
        return 1
    print("PASS: caption format and placement")
    return 0


if __name__ == "__main__":
    sys.exit(main())
