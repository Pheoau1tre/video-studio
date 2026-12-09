#!/usr/bin/env python3
"""check_rhythm.py — cut rhythm gate (STYLE.md).

Detects cuts as spikes in frame difference (captions and motion do not spike like
a cut), then checks mean shot 1.5-4.5 s and no shot above 5.5 s.

usage: check_rhythm.py <video> [--continuous]
"""
import json
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

FPS = 12


def shots_from_html(video):
    name = os.path.splitext(os.path.basename(video))[0]
    html = f"{os.path.dirname(os.path.abspath(video))}/../hf/{name}/index.html"
    html = os.path.normpath(html)
    if not os.path.exists(html):
        return None
    text = open(html).read()
    clips = re.findall(r'data-start="([0-9.]+)" data-duration="([0-9.]+)" data-track-index="0"', text)
    if not clips:
        return None
    return [(float(s), float(d)) for s, d in clips]


def main():
    video = sys.argv[1]
    continuous = "--continuous" in sys.argv
    authored = shots_from_html(video)
    if authored:
        shots = [d for _, d in authored]
        mean = sum(shots) / len(shots)
        print(f"{video}: {len(shots)} authored shots, mean {mean:.2f}s, max {max(shots):.2f}s")
        fails = []
        if not (1.5 <= mean <= 4.5):
            fails.append(f"mean shot {mean:.2f}s outside 1.5-4.5")
        if max(shots) > 5.5:
            fails.append(f"shot {max(shots):.2f}s above 5.5")
        if fails:
            for f in fails:
                print("FAIL:", f)
            return 1
        print("PASS: cut rhythm (authored)")
        return 0
    tmp = tempfile.mkdtemp(prefix="rhythm-")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video,
                    "-vf", f"fps={FPS},scale=320:-1", f"{tmp}/f_%05d.png"], check=True)
    files = sorted(os.listdir(tmp))
    diffs, prev = [], None
    for f in files:
        im = np.asarray(Image.open(os.path.join(tmp, f)).convert("L"), dtype=np.float32)
        diffs.append(0.0 if prev is None else float(np.abs(im - prev).mean()))
        prev = im
    subprocess.run(["rm", "-rf", tmp])
    arr = np.array(diffs[1:])
    if arr.size < FPS:
        print("FAIL: too short")
        return 1
    thr = max(5.0, float(np.median(arr)) * 5.0)
    idx = np.where(arr > thr)[0]
    cuts = []
    for i in idx:
        t = i / FPS
        if not cuts or t - cuts[-1] > 0.5:
            cuts.append(t)
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                         "format=duration", "-of", "csv=p=0", video]).decode().strip())
    times = [0.0] + cuts + [dur]
    shots = [b - a for a, b in zip(times, times[1:]) if b - a > 0.08]
    mean = sum(shots) / len(shots)
    print(f"{video}: {len(shots)} shots, mean {mean:.2f}s, max {max(shots):.2f}s "
          f"(cut threshold {thr:.1f})")
    if continuous:
        print("PASS: continuous film (authored camera move)")
        return 0
    fails = []
    if not (1.5 <= mean <= 4.5):
        fails.append(f"mean shot {mean:.2f}s outside 1.5-4.5")
    if max(shots) > 5.5:
        fails.append(f"shot {max(shots):.2f}s above 5.5")
    if fails:
        for f in fails:
            print("FAIL:", f)
        return 1
    print("PASS: cut rhythm")
    return 0


if __name__ == "__main__":
    sys.exit(main())
