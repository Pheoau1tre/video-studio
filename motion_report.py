#!/usr/bin/env python3
"""motion_report.py — diff heatmap: where is the video least alive?

check_motion.py answers pass/fail. This answers WHERE. Prints per-second
mean pixel change and the coldest windows, so a weak section can be fixed
instead of guessed at.

usage: motion_report.py <video> [top]
"""
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

FPS = 12


def main():
    video = sys.argv[1]
    top = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    tmp = tempfile.mkdtemp(prefix="mreport-")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video,
                    "-vf", f"fps={FPS},scale=320:-1", f"{tmp}/f_%05d.png"], check=True)
    files = sorted(os.listdir(tmp))
    prev, diffs = None, []
    for f in files:
        im = np.asarray(Image.open(os.path.join(tmp, f)).convert("L"), dtype=np.float32)
        diffs.append(0.0 if prev is None else float(np.abs(im - prev).mean()))
        prev = im
    subprocess.run(["rm", "-rf", tmp])
    arr = np.array(diffs[1:])
    print(f"{os.path.basename(video)}: {len(arr)/FPS:.1f}s  "
          f"mean={arr.mean():.2f}  p10={np.percentile(arr,10):.2f}  min={arr.min():.2f}")

    sec = int(arr.size // FPS)
    bars = []
    for s in range(sec):
        chunk = arr[s * FPS:(s + 1) * FPS]
        bars.append((s, float(chunk.mean()), float(chunk.min())))
    mx = max(b[1] for b in bars) or 1
    print("per second:")
    for s, m, lo in bars:
        n = int(round(28 * m / mx))
        print(f"  {s:3d}s {m:5.2f} {'#' * n}{'.' * (28 - n)} min={lo:.2f}")

    cold = sorted(bars, key=lambda b: b[2])[:top]
    print("coldest windows (by min diff):")
    for s, m, lo in cold:
        print(f"  {s:3d}s min={lo:.2f} mean={m:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
