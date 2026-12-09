#!/usr/bin/env python3
"""check_motion.py — fail if any 0.5s window in the video is static."""
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

FPS = 6
STATIC_DIFF = 0.45
MAX_STATIC = 3  # samples at 6fps = 0.5s


def main():
    video = sys.argv[1]
    tmp = tempfile.mkdtemp(prefix="motion-")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video,
                    "-vf", f"fps={FPS},scale=320:-1", f"{tmp}/f_%04d.png"], check=True)
    files = sorted(os.listdir(tmp))
    prev = None
    diffs = []
    static_run = 0
    worst = 0
    for f in files:
        im = np.asarray(Image.open(os.path.join(tmp, f)).convert("L"), dtype=np.float32)
        if prev is not None:
            d = float(np.abs(im - prev).mean())
            diffs.append(d)
            if d < STATIC_DIFF:
                static_run += 1
                worst = max(worst, static_run)
            else:
                static_run = 0
        prev = im
    subprocess.run(["rm", "-rf", tmp])
    arr = np.array(diffs)
    print(f"{os.path.basename(video)}: samples={len(diffs)} "
          f"median={arr.mean():.2f} min={arr.min():.2f} longest_static={worst/FPS:.2f}s")
    if worst >= MAX_STATIC:
        print("FAIL: static window longer than 0.5s")
        import debugutil
        debugutil.capture(video, "motion", f"longest static {worst/FPS:.2f}s")
        return 1
    print("PASS: continuous motion")
    return 0


if __name__ == "__main__":
    sys.exit(main())
