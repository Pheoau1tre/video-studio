#!/usr/bin/env python3
"""check_brightness.py — light-tier background must stay bright.

Samples the top corners and the upper band; fails if median luma < 235.

usage: check_brightness.py <video> [--min 235]
"""
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image


def main():
    video = sys.argv[1]
    minimum = int(sys.argv[sys.argv.index("--min") + 1]) if "--min" in sys.argv else 235
    tmp = tempfile.mkdtemp(prefix="luma-")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-vf",
                    "fps=2,scale=270:480", f"{tmp}/f_%04d.png"], check=True)
    vals = []
    for f in sorted(os.listdir(tmp)):
        im = np.asarray(Image.open(os.path.join(tmp, f)).convert("L"), dtype=np.float32)
        vals.append(np.median(im[:120, :]))
    subprocess.run(["rm", "-rf", tmp])
    m = float(np.median(vals))
    print(f"{video}: upper-band luma {m:.0f} (min {minimum})")
    if m < minimum:
        print("FAIL: light-tier background too dark")
        return 1
    print("PASS: light background")
    return 0


if __name__ == "__main__":
    sys.exit(main())
