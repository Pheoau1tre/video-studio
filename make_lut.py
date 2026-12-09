#!/usr/bin/env python3
"""make_lut.py — write assets/look.cube (teal shadows, amber highlights).

usage: make_lut.py [assets/look.cube]
"""
import os
import sys

STUDIO = os.path.expanduser("~/video-studio")
SIZE = 33


def grade(r, g, b):
    # lift shadows toward teal, warm highlights, gentle S-curve
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    shadow = max(0.0, 1.0 - lum * 2.2)
    high = max(0.0, (lum - 0.45) * 1.8)
    r = r + high * 0.06 - shadow * 0.03
    g = g + high * 0.02 + shadow * 0.01
    b = b + shadow * 0.07 - high * 0.02
    # contrast S-curve
    def s(x):
        return x * x * (3 - 2 * x)
    r, g, b = s(min(1, max(0, r))), s(min(1, max(0, g))), s(min(1, max(0, b)))
    return min(1, r), min(1, g), min(1, b)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else f"{STUDIO}/assets/look.cube"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    lines = ["TITLE \"video-studio look\"", f"LUT_3D_SIZE {SIZE}", "DOMAIN_MIN 0.0 0.0 0.0",
             "DOMAIN_MAX 1.0 1.0 1.0"]
    for bi in range(SIZE):
        for gi in range(SIZE):
            for ri in range(SIZE):
                r, g, b = grade(ri / (SIZE - 1), gi / (SIZE - 1), bi / (SIZE - 1))
                lines.append(f"{r:.5f} {g:.5f} {b:.5f}")
    open(out, "w").write("\n".join(lines) + "\n")
    print(f"lut: {out} ({SIZE}^3)")


if __name__ == "__main__":
    sys.exit(main())
