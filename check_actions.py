#!/usr/bin/env python3
"""check_actions.py — reject depth actions on a flat 2D stage.

Rule: a 2D stickman scene with no room/furniture set may not perform actions that
presuppose 3D space (sit on a chair, walk behind something, handoff through depth).
A scene that declares itself a room may use them only when the required support
is present in that shot.

usage: check_actions.py hf/<name>/actions.json
"""
import json
import sys

DEPTH = {"sit", "sit_lean", "sit_cheer", "walk_r"}
SUPPORT = {"sit": "chair", "sit_lean": "chair", "sit_cheer": "chair", "walk_r": "ground"}
MAX_HAND_PROP = 140  # px between hand and prop anchor for a contact pose


def main():
    data = json.load(open(sys.argv[1]))
    scene = data.get("scene_type", "abstract_stage")
    room = scene == "room"
    fails = []
    for s in data.get("shots", []):
        pose = s.get("pose")
        if pose in DEPTH and not room:
            fails.append(f"shot {s['shot']} ({s['start']:.1f}s): '{pose}' needs a room set, scene is {scene}")
        need = SUPPORT.get(pose)
        if pose in DEPTH and room and need and need not in s.get("supports", []):
            fails.append(f"shot {s['shot']}: '{pose}' without {need}")
    if fails:
        for f in fails:
            print("FAIL:", f)
        return 1
    print(f"PASS: actions fit the {scene} stage")
    return 0


if __name__ == "__main__":
    sys.exit(main())
