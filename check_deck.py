#!/usr/bin/env python3
"""check_deck.py — fail a video that reads as slides instead of motion.

The motion gate only catches total stillness. This catches the pattern behind
"boring, no animation": many seconds where almost nothing changes.

usage: check_deck.py <video>
"""
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

FPS = 8
FLOOR = 0.55      # per-second mean diff below this is slide-like
MAX_SHARE = 0.25  # allowed share of slide-like seconds


def main():
    tmp = tempfile.mkdtemp(prefix="deck-")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", sys.argv[1],
                    "-vf", f"fps={FPS},scale=256:-1", f"{tmp}/f_%05d.png"], check=True)
    files = sorted(os.listdir(tmp))
    prev, diffs = None, []
    for f in files:
        im = np.asarray(Image.open(os.path.join(tmp, f)).convert("L"), dtype=np.float32)
        diffs.append(0.0 if prev is None else float(np.abs(im - prev).mean()))
        prev = im
    subprocess.run(["rm", "-rf", tmp])
    arr = np.array(diffs[1:])
    n = int(arr.size // FPS)
    secs = [float(arr[i * FPS:(i + 1) * FPS].mean()) for i in range(n)]
    slow = [i for i, v in enumerate(secs) if v < FLOOR]
    share = len(slow) / max(1, n)
    print(f"{os.path.basename(sys.argv[1])}: seconds={n} slow={len(slow)} "
          f"share={share:.0%} mean={arr.mean():.2f}")
    if share > MAX_SHARE:
        print("FAIL: slide-like seconds: " + ", ".join(f"{i}s({secs[i]:.2f})" for i in slow[:8]))
        return 1
    print("PASS: motion carries the edit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
