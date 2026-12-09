#!/usr/bin/env python3
"""check_story.py — subject-only motion and story-event clock.

The motion gate counts every pixel; line boil and parallax can pass it while the
subject stands still. This gate looks only at the central subject region, counts
real change events, and fails if the subject is unchanged for more than 2.5 s.

usage: check_story.py <video> [--window 2.5]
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
    window = float(sys.argv[sys.argv.index("--window") + 1]) if "--window" in sys.argv else 2.5
    tmp = tempfile.mkdtemp(prefix="story-")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video,
                    "-vf", f"fps={FPS},scale=320:-1", f"{tmp}/f_%05d.png"], check=True)
    files = sorted(os.listdir(tmp))
    diffs, prev = [], None
    for f in files:
        im = np.asarray(Image.open(os.path.join(tmp, f)).convert("L"), dtype=np.float32)
        h, w = im.shape
        subj = im[int(h * 0.18):int(h * 0.88), int(w * 0.22):int(w * 0.78)]
        diffs.append(0.0 if prev is None else float(np.abs(subj - prev).mean()))
        prev = subj
    subprocess.run(["rm", "-rf", tmp])
    arr = np.array(diffs[1:])
    thr = max(1.2, float(np.median(arr)) * 3.5)
    events, last = [], -9.0
    for i, d in enumerate(arr):
        t = i / FPS
        if d > thr and t - last > 0.45:
            events.append(t)
            last = t
    gaps = [b - a for a, b in zip([0.0] + events, events + [len(arr) / FPS])]
    worst = max(gaps)
    print(f"{video}: subject events {len(events)}, subject mean {arr.mean():.2f}, "
          f"worst gap {worst:.2f}s (max {window})")
    if worst > window:
        print("FAIL: subject unchanged longer than the change clock")
        import debugutil
        debugutil.capture(video, "story", f"worst gap {worst:.2f}s, events {len(events)}")
        return 1
    print("PASS: story events keep the clock")
    return 0


if __name__ == "__main__":
    sys.exit(main())
