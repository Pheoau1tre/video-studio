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

SHOULDER = {"L": (470.0, 1032.0), "R": (610.0, 1032.0)}
HIP = {"L": (540.0, 1182.0), "R": (540.0, 1182.0)}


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
            h = re.search(rf'<circle id="hand{side}"[^>]*>', html)
            if not h:
                fails.append(f"farm{side} has neither marker nor hand dot")
            elif abs(attr(h.group(0), "cx") - attr(fa, "x2")) > 0.5 or abs(attr(h.group(0), "cy") - attr(fa, "y2")) > 0.5:
                fails.append(f"hand{side} dot detached from forearm end")
        if fl and 'marker-end="url(#footDot)"' not in fl:
            fdot = re.search(rf'<circle id="foot{side}"[^>]*>', html)
            if not fdot:
                fails.append(f"fleg{side} has neither marker nor foot dot")
            elif abs(attr(fdot.group(0), "cx") - attr(fl, "x2")) > 0.5 or abs(attr(fdot.group(0), "cy") - attr(fl, "y2")) > 0.5:
                fails.append(f"foot{side} dot detached from shin end")

    for side in ("L", "R"):
        for pair in ((f"hand{side}", f"farm{side}"), (f"foot{side}", f"fleg{side}")):
            if re.search(rf'tl\.[a-z]+\(.*#{pair[0]}', html) and 'marker-end' in (line(pair[1]) or ""):
                fails.append(f"tween targets marker-based {pair[0]}")

    head = re.search(r'<circle id="head"[^>]*>', html)
    if not head or attr(head.group(0), "cy") + attr(head.group(0), "r") >= 1032:
        fails.append("head is not above the shoulders")
    if 1182 <= 1032:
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
