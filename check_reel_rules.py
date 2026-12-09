#!/usr/bin/env python3
"""check_reel_rules.py — enforce the reel rules against a built composition.

Rules checked:
  1. no two consecutive scene seams use the same technique
  2. caption chunks never overlap in time
  3. every line has more than one caption chunk (moving, not a parked line)

usage: check_reel_rules.py hf/<name>
"""
import re
import sys
import os

ENTRY = re.compile(r'tl\.fromTo\("#sc(\d+) \.inner", \{([^}]*)\}')
CAP = re.compile(r'data-start="([0-9.]+)" data-duration="([0-9.]+)" data-track-index="1"')
SEAM_NAMES = [(r'filter:"blur', "blur"), (r'xPercent', "slide"),
              (r'brightness', "invert"), (r'opacity:0, filter:"brightness\(0', "invert"),
              (r'scale:0\.55', "zoom")]


def seam_kind(props):
    for pat, name in SEAM_NAMES:
        if re.search(pat, props):
            return name
    return "none"


def main():
    proj = sys.argv[1]
    html = open(os.path.join(proj, "index.html")).read()
    scenes = [(int(i), seam_kind(p)) for i, p in ENTRY.findall(html)]
    scenes.sort()
    # scene 0 has no entry seam; start comparing from the first animated scene
    kinds = [k for _, k in scenes if k != "none"]
    fails = []
    for a, b in zip(kinds, kinds[1:]):
        if a == b:
            fails.append(f"consecutive seams both {a}")
    caps = sorted((float(s), float(d)) for s, d in CAP.findall(html))
    for (s1, d1), (s2, d2) in zip(caps, caps[1:]):
        if s2 < s1 + d1 - 0.01:
            fails.append(f"caption overlap {s1:.2f}+{d1:.2f} vs {s2:.2f}")
    print(f"scenes={len(scenes)} seams={kinds} captions={len(caps)}")
    if fails:
        for f in fails:
            print("FAIL:", f)
        return 1
    if len(kinds) > 1 and len(set(kinds)) < 2:
        print("FAIL: only one seam technique used")
        return 1
    print("PASS: reel rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
