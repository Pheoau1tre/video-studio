#!/usr/bin/env python3
"""check_bounds.py — every rig/prop coordinate must stay inside the frame.

Parses the built composition, applies the figure's static transform, and checks
static attributes plus every tween target (attr x2/y2, cx/cy). Catches an arm
posed beyond the resolution even if the sampled frames happen to miss it.

usage: check_bounds.py hf/<name>/index.html [--margin 4]
"""
import re
import sys


def main():
    html = open(sys.argv[1]).read()
    margin = int(sys.argv[sys.argv.index("--margin") + 1]) if "--margin" in sys.argv else 4
    W = H = None
    m = re.search(r'data-width="(\d+)" data-height="(\d+)"', html)
    if m:
        W, H = int(m.group(1)), int(m.group(2))
    else:
        W, H = 1080, 1920

    # figure transform: translate(0,ty) translate(cx,cy) scale(s) translate(-cx,-cy)
    tf = re.search(r'id="figScale" transform="translate\(0,?([0-9.]+)\) translate\(([0-9.]+),([0-9.]+)\) scale\(([0-9.]+)\)', html)
    ty, cx, cy, s = (float(tf.group(1)), float(tf.group(2)), float(tf.group(3)), float(tf.group(4))) if tf else (0.0, 540.0, 1350.0, 1.0)

    def tx(x, y):
        return (cx + (x - cx) * s, cy + (y - cy) * s + ty)

    fails = []
    pts = []
    for tag in re.findall(r'<line id="[^"]+"[^>]*>', html):
        lid = re.search(r'id="([^"]+)"', tag).group(1)
        for a in ("x1", "x2"):
            v = re.search(rf'{a}="(-?[0-9.]+)"', tag)
            if v:
                pts.append((lid, float(v.group(1)), "x"))
        for a in ("y1", "y2"):
            v = re.search(rf'{a}="(-?[0-9.]+)"', tag)
            if v:
                pts.append((lid, float(v.group(1)), "y"))
    pairs = []
    for tag in re.findall(r'<line id="[^"]+"[^>]*>', html):
        lid = re.search(r'id="([^"]+)"', tag).group(1)
        vals = {}
        for a in ("x1", "y1", "x2", "y2"):
            v = re.search(rf'{a}="(-?[0-9.]+)"', tag)
            vals[a] = float(v.group(1)) if v else 0.0
        pairs.append((lid, vals["x1"], vals["y1"]))
        pairs.append((lid, vals["x2"], vals["y2"]))

    for lid, x, y in pairs:
        X, Y = tx(x, y)
        if not (margin <= X <= W - margin and margin <= Y <= H - margin):
            fails.append(f"{lid} static ({X:.0f},{Y:.0f}) outside frame")

    for mm in re.finditer(r'attr:\{(x2|y2|cx|cy):([0-9.]+)', html):
        pass
    for tween in re.findall(r'attr:\{[^}]*x2:([0-9.]+)[^}]*y2:([0-9.]+)', html):
        X, Y = tx(float(tween[0]), float(tween[1]))
        if not (margin <= X <= W - margin and margin <= Y <= H - margin):
            fails.append(f"tween endpoint ({X:.0f},{Y:.0f}) outside frame")
    for tween in re.findall(r'attr:\{cx:([0-9.]+), cy:([0-9.]+)\}', html):
        X, Y = tx(float(tween[0]), float(tween[1]))
        if not (margin <= X <= W - margin and margin <= Y <= H - margin):
            fails.append(f"tween dot ({X:.0f},{Y:.0f}) outside frame")

    if fails:
        for f in fails[:10]:
            print("FAIL:", f)
        return 1
    print(f"PASS: all rig coordinates inside {W}x{H}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
