#!/usr/bin/env python3
"""check_physics.py — verify the engine's baked motion against slider-crank.

Reads proj.json written by blender_engine.py and re-derives piston height and
crank-pin radius from the closed form:
    z = z_crank + r cos(a) + sqrt(l^2 - (r sin a)^2)

Fails on any pre-explode frame outside tolerance. Includes a negative control
that must fail, so the check cannot pass by accident.

usage: check_physics.py build/engine_frames_v/proj.json
"""
import json
import math
import sys

TOL = 0.002  # scene units; stroke is 2r = 0.52


def model(a, r, l, zc):
    return zc + r * math.cos(a) + math.sqrt(l * l - (r * math.sin(a)) ** 2)


def main():
    data = json.load(open(sys.argv[1]))
    c = data["crank"]
    r, l, zc = c["r"], c["l"], c["z"]
    frames = data["proj"]
    n = data["frames"]
    explode_from = int(n * 0.6)

    worst = 0.0
    worst_at = -1
    pin_err = 0.0
    for i in range(min(explode_from, len(frames))):
        fp = frames[i]
        a = fp["_crank"]
        for k, za in enumerate(fp["_pistons"]):
            aa = a + k * math.pi / 2
            err = abs(model(aa, r, l, zc) - za)
            if err > worst:
                worst, worst_at = err, i
        for (py, pz) in fp["_pins"]:
            rad = math.hypot(py, pz - zc)
            pin_err = max(pin_err, abs(rad - r))

    # negative control: a wrong crank radius must produce a visible error
    bad = 0.0
    for i in range(min(3, len(frames))):
        fp = frames[i]
        a = fp["_crank"]
        for k, za in enumerate(fp["_pistons"]):
            bad = max(bad, abs(model(a + k * math.pi / 2, r * 1.10, l, zc) - za))

    print(f"frames checked={min(explode_from, len(frames))} piston_err={worst:.5f} "
          f"pin_err={pin_err:.5f} (tol {TOL})")
    print(f"negative control (r+10%): err={bad:.4f} -> "
          f"{'rejected' if bad > TOL else 'NOT REJECTED'}")
    if worst > TOL:
        print(f"FAIL: piston deviates from slider-crank at frame {worst_at}")
        return 1
    if pin_err > TOL:
        print("FAIL: crank pin is not on a circle of radius r")
        return 1
    if bad <= TOL:
        print("FAIL: negative control passed, the check is insensitive")
        return 1
    print("PASS: baked motion matches slider-crank")
    return 0


if __name__ == "__main__":
    sys.exit(main())
