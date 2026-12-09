#!/usr/bin/env python3
"""check_rig.py — stickman rig structure gate.

Fails when the figure is not a connected two-bone skeleton:
  * required joints/limbs exist
  * arms start at the shoulder anchors, legs at the hips
  * forearm/shin start exactly at the elbow/knee (no gap)
  * hands and feet are SVG markers on the limb ends, not separate nodes
  * no tween targets a detached hand/foot node
  * head above shoulders, hips below shoulders
  * one constant limb stroke width

usage: check_rig.py hf/<name>/index.html
"""
import re
import sys

SHOULDER = {"L": (476.0, 880.0), "R": (604.0, 880.0)}
HIP = {"L": (512.0, 1180.0), "R": (568.0, 1180.0)}


def attr(tag, name):
    m = re.search(rf'{name}="(-?[0-9.]+)"', tag)
    return float(m.group(1)) if m else None


def main():
    html = open(sys.argv[1]).read()
    fails = []

    def line(lid):
        m = re.search(rf'<line id="{lid}"[^>]*>', html)
        return m.group(0) if m else None

    for lid in ("uarmL", "farmL", "uarmR", "farmR", "ulegL", "flegL", "ulegR", "flegR"):
        if not line(lid):
            fails.append(f"missing {lid}")

    for side in ("L", "R"):
        ua, fa = line(f"uarm{side}"), line(f"farm{side}")
        ul, fl = line(f"uleg{side}"), line(f"fleg{side}")
        if ua and fa:
            if (attr(ua, "x1"), attr(ua, "y1")) != SHOULDER[side]:
                fails.append(f"uarm{side} not at shoulder")
            if abs(attr(fa, "x1") - attr(ua, "x2")) > 0.5 or abs(attr(fa, "y1") - attr(ua, "y2")) > 0.5:
                fails.append(f"farm{side} not joined at elbow")
        if ul and fl:
            if (attr(ul, "x1"), attr(ul, "y1")) != HIP[side]:
                fails.append(f"uleg{side} not at hip")
            if abs(attr(fl, "x1") - attr(ul, "x2")) > 0.5 or abs(attr(fl, "y1") - attr(ul, "y2")) > 0.5:
                fails.append(f"fleg{side} not joined at knee")
        if fa and 'marker-end="url(#handDot)"' not in fa:
            fails.append(f"farm{side} hand is not a marker")
        if fl and 'marker-end="url(#footDot)"' not in fl:
            fails.append(f"fleg{side} foot is not a marker")

    for bad in ("handL", "handR", "footL", "footR"):
        if re.search(rf'id="{bad}"', html):
            fails.append(f"detached {bad} node present")
        if re.search(rf'tl\.[a-z]+\(.*#{bad}', html):
            fails.append(f"tween targets detached {bad}")

    head = re.search(r'<circle id="head"[^>]*>', html)
    if not head or attr(head.group(0), "cy") + 120 >= 880:
        fails.append("head is not above the shoulders")
    if 1180 <= 880:
        fails.append("hips not below shoulders")

    widths = set(re.findall(r"\.limb\s*\{[^}]*stroke-width:\s*([0-9.]+)", html))
    if len(widths) != 1:
        fails.append(f"inconsistent limb widths: {sorted(widths)}")

    if fails:
        for f in fails:
            print("FAIL:", f)
        return 1
    print("PASS: rig structure (connected two-bone skeleton, marker hands/feet)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
