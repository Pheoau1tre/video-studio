#!/usr/bin/env python3
"""check_scene.py — render-free preflight for a Blender template.

Reads proj.json before any GPU frames exist and fails early if:
  1. the frame size does not match the requested aspect
  2. a label is outside the frame for most of the explode section
  3. the focused part has no visible label while the camera holds on it

usage: check_scene.py <proj.json> [9:16|16:9]
"""
import json
import sys

MIN_VISIBLE = 0.85  # fraction of explode frames each label must be on screen


def main():
    data = json.load(open(sys.argv[1]))
    want = sys.argv[2] if len(sys.argv) > 2 else None
    W, H = data["width"], data["height"]
    frames = data["proj"]
    n = data["frames"]
    fails = []

    if want == "9:16" and not (H > W):
        fails.append(f"aspect: expected portrait, got {W}x{H}")
    if want == "16:9" and not (W > H):
        fails.append(f"aspect: expected landscape, got {W}x{H}")

    explode = frames[int(n * 0.62):]
    names = [k for k in frames[0] if not k.startswith("_")]
    for name in names:
        good = sum(1 for fp in explode
                   if name in fp and 0 <= fp[name][0] <= 1 and 0 <= fp[name][1] <= 1)
        frac = good / max(1, len(explode))
        if frac < MIN_VISIBLE:
            fails.append(f"label '{name}' visible in only {frac:.0%} of explode frames")

    focus_frames = [fp for fp in frames if fp.get("_focus")]
    if not focus_frames:
        fails.append("no focused part in the shot list")
    else:
        covered = sum(1 for fp in focus_frames if fp["_focus"] in fp
                      and 0 <= fp[fp["_focus"]][0] <= 1
                      and 0 <= fp[fp["_focus"]][1] <= 1)
        if covered < len(focus_frames):
            fails.append(f"focused label off-screen on {len(focus_frames) - covered} frames")

    print(f"scene {W}x{H} frames={n} labels={len(names)} focus_frames={len(focus_frames)}")
    if fails:
        for f in fails:
            print("FAIL:", f)
        return 1
    print("PASS: scene preflight")
    return 0


if __name__ == "__main__":
    sys.exit(main())
