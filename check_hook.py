#!/usr/bin/env python3
"""check_hook.py — visible change within the first 1.5 s.

usage: check_hook.py <video>
"""
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

FPS = 12
WINDOW = 1.5
DIFF = 0.60


def main():
    video = sys.argv[1]
    tmp = tempfile.mkdtemp(prefix="hook-")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-t", str(WINDOW), "-i", video,
                    "-vf", f"fps={FPS},scale=320:-1", f"{tmp}/f_%04d.png"], check=True)
    files = sorted(os.listdir(tmp))
    prev, best = None, 0.0
    for f in files:
        im = np.asarray(Image.open(os.path.join(tmp, f)).convert("L"), dtype=np.float32)
        if prev is not None:
            best = max(best, float(np.abs(im - prev).mean()))
        prev = im
    subprocess.run(["rm", "-rf", tmp])
    print(f"{video}: hook max change {best:.2f} in first {WINDOW}s (need {DIFF})")
    if best < DIFF:
        print("FAIL: hook is static")
        return 1
    print("PASS: hook moves")
    return 0


if __name__ == "__main__":
    sys.exit(main())
