#!/usr/bin/env python3
"""make_pose_sheet.py — render every stickman pose as a numbered grid for rig review.

Draws each pose with numbered dots at all 14 joints, prints bone lengths per pose,
and outputs a grid PNG/HTML so you can flicker against the kaomei reference.

usage: make_pose_sheet.py
"""
import json
import math
import os
import shutil
import subprocess
import sys

STUDIO = os.path.expanduser("~/video-studio")
W, H = 1080, 1920
SCAFFOLD = "/tmp/opencode/hf-demo"
SFX = f"{STUDIO}/assets/sfx"

INK = "#15171C"
RED = "#FF4B3E"
BLUE = "#2F6BFF"
GREY = "#D9D9D9"

# Figure geometry (screen coords, centered on 540)
HEAD_R = 74
HEAD_C = (540, 860)          # head center
NECK = (540, 940)            # below head
SH_Y = 962                   # shoulder line (top of torso capsule)
HIP_Y = 1120                 # hip line (bottom of torso capsule)
FOOT_Y = 1380                # feet land here (40px above caption band at 1480)
CAPSULE_W = 120              # torso capsule width
ARM_L1, ARM_L2 = 90, 80      # upper arm, forearm
LEG_L1, LEG_L2 = 130, 130    # thigh, shin

JOINT_ORDER = [
    ("head", 1), ("neck", 2), ("shL", 3), ("shR", 4),
    ("elbowL", 5), ("elbowR", 6), ("handL", 7), ("handR", 8),
    ("hipL", 9), ("hipR", 10), ("kneeL", 11), ("kneeR", 12),
    ("footL", 13), ("footR", 14),
]

# Hand targets per pose (relative to shoulder, in screen dx/dy)
HAND_TARGETS = {
    "stand":    {"L": (-28, 160), "R": (28, 160)},
    "lean":     {"L": (-48, 140), "R": (26, 152)},
    "think":    {"L": (-28, 160), "R": (62, 34)},
    "point_r":  {"L": (-28, 160), "R": (130, 18)},
    "point_l":  {"L": (-130, 18), "R": (28, 160)},
    "hands_up": {"L": (-100, -120), "R": (100, -120)},
    "walk_r":   {"L": (-32, 138), "R": (32, 132)},
    "cheer":    {"L": (-90, -140), "R": (90, -140)},
    "point_up": {"L": (-28, 160), "R": (26, -160)},
    "wave":     {"L": (-28, 160), "R": (100, -70)},
}

# Foot targets per pose (relative to hip center)
FOOT_TARGETS = {
    "stand":    {"L": (-14, 260), "R": (14, 260)},
    "lean":     {"L": (-14, 240), "R": (14, 260)},
    "think":    {"L": (-14, 260), "R": (14, 260)},
    "point_r":  {"L": (-14, 260), "R": (14, 260)},
    "point_l":  {"L": (-14, 260), "R": (14, 260)},
    "hands_up": {"L": (-14, 260), "R": (14, 260)},
    "walk_r":   {"L": (-22, 250), "R": (22, 240)},
    "cheer":    {"L": (-14, 260), "R": (14, 260)},
    "point_up": {"L": (-14, 260), "R": (14, 260)},
    "wave":     {"L": (-14, 260), "R": (14, 260)},
}


def ik_with_pole(S, H, L1, L2, pole):
    """Two-bone IK. Joint bends toward the pole point."""
    dx, dy = H[0] - S[0], H[1] - S[1]
    d = math.hypot(dx, dy) or 1e-6
    d = max(abs(L1 - L2) + 1.0, min(d, L1 + L2 - 1.0))
    ux, uy = dx / d, dy / d
    a = (L1 * L1 - L2 * L2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, L1 * L1 - a * a))
    mx, my = S[0] + ux * a, S[1] + uy * a
    e1 = (mx - uy * h, my + ux * h)
    e2 = (mx + uy * h, my - ux * h)
    cross_pole = dx * (pole[1] - S[1]) - dy * (pole[0] - S[0])
    cross_e1 = dx * (e1[1] - S[1]) - dy * (e1[0] - S[0])
    cross_e2 = dx * (e2[1] - S[1]) - dy * (e2[0] - S[0])
    if cross_pole * cross_e1 >= 0:
        return e1
    return e2


def compute_pose(pose, dx_shift=0):
    """Compute all 14 joint positions for a pose. Returns dict name->(x,y)."""
    # Arms: pole down and slightly back (away from body center)
    sh = {"L": (540 - CAPSULE_W // 2 + dx_shift, SH_Y),
          "R": (540 + CAPSULE_W // 2 + dx_shift, SH_Y)}
    hip = {"L": (540 - 20 + dx_shift, HIP_Y),
           "R": (540 + 20 + dx_shift, HIP_Y)}

    j = {}
    j["head"] = (HEAD_C[0] + dx_shift, HEAD_C[1])
    j["neck"] = (NECK[0] + dx_shift, NECK[1])
    j["shL"] = (sh["L"][0], sh["L"][1])
    j["shR"] = (sh["R"][0], sh["R"][1])
    j["hipL"] = (hip["L"][0], hip["L"][1])
    j["hipR"] = (hip["R"][0], hip["R"][1])

    # Arms: elbow pole down + back
    for side in ("L", "R"):
        S = sh[side]
        ht = HAND_TARGETS[pose][side]
        H = (S[0] + ht[0], S[1] + ht[1])
        pole = (S[0] + (-30 if side == "L" else 30), S[1] + 260)
        E = ik_with_pole(S, H, ARM_L1, ARM_L2, pole)
        j[f"elbow{side}"] = E
        j[f"hand{side}"] = H

    # Legs: knee pole forward (down toward camera)
    for side in ("L", "R"):
        S = hip[side]
        ft = FOOT_TARGETS[pose][side]
        F = (S[0] + ft[0], S[1] + ft[1])
        pole = (S[0], S[1] + 320)
        K = ik_with_pole(S, F, LEG_L1, LEG_L2, pole)
        j[f"knee{side}"] = K
        j[f"foot{side}"] = F

    return j


def bone_lengths(j):
    """Return dict of bone name -> length in px."""
    def dist(a, b):
        return math.hypot(j[a][0] - j[b][0], j[a][1] - j[b][1])
    return {
        "neck->shL": dist("neck", "shL"),
        "neck->shR": dist("neck", "shR"),
        "shL->elbowL": dist("shL", "elbowL"),
        "elbowL->handL": dist("elbowL", "handL"),
        "shR->elbowR": dist("shR", "elbowR"),
        "elbowR->handR": dist("elbowR", "handR"),
        "hipL->kneeL": dist("hipL", "kneeL"),
        "kneeL->footL": dist("kneeL", "footL"),
        "hipR->kneeR": dist("hipR", "kneeR"),
        "kneeR->footR": dist("kneeR", "footR"),
        "shL->shR": dist("shL", "shR"),
        "hipL->hipR": dist("hipL", "hipR"),
        "headR_diam": HEAD_R * 2,
        "torsoH": HIP_Y - SH_Y,
        "legH": FOOT_Y - HIP_Y,
    }


def pose_svg(j, cx=540, label=""):
    """SVG for one pose with numbered joint dots."""
    lines = []
    # Torso capsule: thick stroke neck->hip center
    hip_cx = (j["hipL"][0] + j["hipR"][0]) / 2
    lines.append(
        f'<line x1="{NECK[0]}" y1="{NECK[1]}" x2="{hip_cx:.0f}" y2="{HIP_Y}" '
        f'stroke="{INK}" stroke-width="34" stroke-linecap="round" fill="none"/>')
    # White collar U
    lines.append(
        f'<path d="M{NECK[0]-18} {NECK[1]} Q{NECK[0]} {NECK[1]-14} {NECK[0]+18} {NECK[1]}" '
        f'fill="none" stroke="#FFFFFF" stroke-width="6" stroke-linecap="round"/>')
    # Hood crescent behind neck
    lines.append(
        f'<path d="M{NECK[0]-26} {NECK[1]-40} Q{NECK[0]} {NECK[1]-62} {NECK[0]+26} {NECK[1]-40}" '
        f'fill="none" stroke="#FFFFFF" stroke-width="8" stroke-linecap="round" opacity="0.9"/>')
    # Beanie
    beanie_top = HEAD_C[1] - HEAD_R - 26
    lines.append(
        f'<path d="M{HEAD_C[0]-HEAD_R} {HEAD_C[1]-HEAD_R+14} Q{HEAD_C[0]} {beanie_top} '
        f'{HEAD_C[0]+HEAD_R} {HEAD_C[1]-HEAD_R+14} Z" fill="{RED}"/>')
    # Head
    lines.append(
        f'<circle cx="{HEAD_C[0]}" cy="{HEAD_C[1]}" r="{HEAD_R}" fill="#FFFFFF" stroke="{INK}" stroke-width="6"/>')
    # Eyes (neutral dots)
    lines.append(f'<circle cx="{HEAD_C[0]-24}" cy="{HEAD_C[1]-10}" r="6" fill="{INK}"/>')
    lines.append(f'<circle cx="{HEAD_C[0]+24}" cy="{HEAD_C[1]-10}" r="6" fill="{INK}"/>')
    # Mouth
    lines.append(f'<path d="M{HEAD_C[0]-16} {HEAD_C[1]+14} q16 10 32 0" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>')
    # Neck
    lines.append(f'<line x1="{NECK[0]}" y1="{NECK[1]}" x2="{NECK[0]}" y2="{SH_Y}" stroke="{INK}" stroke-width="10" stroke-linecap="round"/>')
    # Arms
    for side in ("L", "R"):
        lines.append(
            f'<line id="uarm{side}" x1="{j[f"sh{side}"][0]:.0f}" y1="{j[f"sh{side}"][1]:.0f}" '
            f'x2="{j[f"elbow{side}"][0]:.0f}" y2="{j[f"elbow{side}"][1]:.0f}" '
            f'stroke="{INK}" stroke-width="12" stroke-linecap="round" fill="none"/>')
        lines.append(
            f'<line id="farm{side}" x1="{j[f"elbow{side}"][0]:.0f}" y1="{j[f"elbow{side}"][1]:.0f}" '
            f'x2="{j[f"hand{side}"][0]:.0f}" y2="{j[f"hand{side}"][1]:.0f}" '
            f'stroke="{INK}" stroke-width="12" stroke-linecap="round" fill="none" marker-end="url(#handDot)"/>')
    # Legs
    for side in ("L", "R"):
        lines.append(
            f'<line id="uleg{side}" x1="{j[f"hip{side}"][0]:.0f}" y1="{j[f"hip{side}"][1]:.0f}" '
            f'x2="{j[f"knee{side}"][0]:.0f}" y2="{j[f"knee{side}"][1]:.0f}" '
            f'stroke="{INK}" stroke-width="12" stroke-linecap="round" fill="none"/>')
        lines.append(
            f'<line id="fleg{side}" x1="{j[f"knee{side}"][0]:.0f}" y1="{j[f"knee{side}"][1]:.0f}" '
            f'x2="{j[f"foot{side}"][0]:.0f}" y2="{j[f"foot{side}"][1]:.0f}" '
            f'stroke="{INK}" stroke-width="12" stroke-linecap="round" fill="none" marker-end="url(#footDot)"/>')
    # Numbered joint dots
    for name, num in JOINT_ORDER:
        x, y = j[name]
        lines.append(
            f'<circle cx="{x:.0f}" cy="{y:.0f}" r="7" fill="#FFFFFF" stroke="{INK}" stroke-width="2"/>')
        lines.append(
            f'<text x="{x:.0f}" y="{y+3:.0f}" text-anchor="middle" font-size="11" font-weight="800" fill="{INK}">{num}</text>')
    return "\n".join(lines)


def main():
    poses = list(HAND_TARGETS.keys())
    cols = 2
    rows = math.ceil(len(poses) / cols)
    cell_w, cell_h = W // cols, H // rows

    # Build per-pose SVGs
    pose_svgs = []
    for pose in poses:
        j = compute_pose(pose)
        bl = bone_lengths(j)
        svg = pose_svg(j)
        pose_svgs.append((pose, j, bl, svg))

    # Print bone length table
    print("=== Bone length table (px) ===")
    for pose, j, bl, _ in pose_svgs:
        print(f"\n{pose}:")
        for k, v in bl.items():
            print(f"  {k}: {v:.1f}")

    # Grid HTML
    cells = []
    for i, (pose, j, bl, svg) in enumerate(pose_svgs):
        col, row = i % cols, i // cols
        x0, y0 = col * cell_w, row * cell_h
        cells.append(f'''
        <g transform="translate({x0}, {y0}) scale({cell_w/1080:.3f})">
          <rect x="0" y="0" width="1080" height="{cell_h*1080/cell_w:.0f}" fill="#888888"/>
          <g transform="translate(540, {cell_h*1080/cell_w/2}) scale(0.45) translate(-540, -{cell_h*1080/cell_w/2})">
            {svg}
          </g>
          <text x="{cell_w//2}" y="30" text-anchor="middle" font-size="24" font-weight="800" fill="#FFFFFF">{pose}</text>
        </g>''')

    html = f'''<!doctype html>
<html><head><meta charset="UTF-8"><style>
body{{margin:0;width:{W}px;height:{H}px;background:#888888;font-family:sans-serif;overflow:hidden;}}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="3.0" data-width="{W}" data-height="{H}">
<svg width="{W}" height="{H}" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <marker id="handDot" markerWidth="24" markerHeight="24" refX="12" refY="12" markerUnits="userSpaceOnUse">
      <circle cx="12" cy="12" r="10" fill="{INK}"/>
    </marker>
    <marker id="footDot" markerWidth="24" markerHeight="24" refX="12" refY="12" markerUnits="userSpaceOnUse">
      <circle cx="12" cy="12" r="10" fill="{INK}"/>
    </marker>
  </defs>
  {"".join(cells)}
</svg>
</div>
<script>window.__timelines = window.__timelines || {{}}; window.__timelines["main"] = {{progress:()=>0, seek:()=>{{}}, duration:()=>3.0}};</script>
</body></html>'''

    proj = f"{STUDIO}/hf/pose-sheet"
    shutil.rmtree(proj, ignore_errors=True)
    os.makedirs(proj, exist_ok=True)
    for f in ("package.json", "hyperframes.json", "meta.json"):
        if os.path.exists(f"{SCAFFOLD}/{f}"):
            shutil.copy(f"{SCAFFOLD}/{f}", f"{proj}/{f}")
    os.makedirs(f"{proj}/assets/sfx", exist_ok=True)
    for s in ("click", "pop", "check", "whoosh", "ding"):
        shutil.copy(f"{SFX}/{s}.wav", f"{proj}/assets/sfx/{s}.wav")

    # Minimal audio track (silence) so hyperframes renders
    # Write a 1s silent wav
    silent = f"{proj}/assets/silent.wav"
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", "1", "-q:a", "9", silent], capture_output=True)

    # Pose sheet has no animation; wrap SVG in root div with duration for hyperframes
    html = f'''<div id="root" data-composition-id="main" data-start="0" data-duration="3.0" data-width="{W}" data-height="{H}">{html}</div>
<script>window.__timelines = window.__timelines || {{}}; window.__timelines["main"] = {{progress:()=>0, seek:()=>{{}}, duration:()=>3.0}};</script>'''
    html_path = f"{proj}/index.html"
    open(html_path, "w").write(html)

    # Render via hyperframes
    r = subprocess.run(["npx", "hyperframes", "check", "--json"], cwd=proj, capture_output=True, text=True)
    if r.returncode != 0:
        print((r.stdout or r.stderr)[-1200:])
        return 1
    r = subprocess.run(["npx", "hyperframes", "render"], cwd=proj, capture_output=True, text=True)
    print((r.stdout or "")[-200:])
    if r.returncode != 0:
        return 1
    renders = sorted(os.listdir(f"{proj}/renders"), key=lambda f: os.path.getmtime(f"{proj}/renders/{f}"))
    src = f"{proj}/renders/{renders[-1]}"
    dst = f"{STUDIO}/out/pose-sheet.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src,
                    "-c:v", "libx264", "-crf", "16", "-preset", "slow",
                    "-pix_fmt", "yuv420p", dst], check=True)
    print("rendered:", dst)

    # Also dump a single contact sheet frame (first frame) as PNG via ffmpeg
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", dst, "-frames:v", "1",
                    f"{STUDIO}/out/pose-sheet.png"], capture_output=True)
    print("frame:", f"{STUDIO}/out/pose-sheet.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
