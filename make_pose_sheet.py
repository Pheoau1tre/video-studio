#!/usr/bin/env python3
"""make_pose_sheet.py — render every stickman pose as a numbered grid for rig review.

2 columns × 5 rows. Each cell ≥ 540 × 380 px. Figure drawn at readable size with
20 px margin. Joints drawn as numbered dots. Bone lengths printed under each pose.
Ground line at feet; caption band at y=1480-1650 shown for collision reference.

Two sheets: debug skin (stick lines only) and full skin (hoodie, beanie, face).

usage: make_pose_sheet.py [--skin full]
"""
import json
import math
import os
import shutil
import subprocess
import sys

STUDIO = os.path.expanduser("~/video-studio")
W, H = 2160, 3840          # larger canvas so cells are readable
SCAFFOLD = "/tmp/opencode/hf-demo"
SFX = f"{STUDIO}/assets/sfx"
FULL = "--skin" in sys.argv and "full" in sys.argv

INK = "#15171C"
RED = "#FF4B3E"
BLUE = "#2F6BFF"
WHITE = "#FFFFFF"
GREY = "#888888"

# ---- D-based geometry (same as hf_pop.py) ----
D = 240
R = D // 2
HEAD_C = (540, 540)
HEAD_TOP = HEAD_C[1] - R
HEAD_BOTTOM = HEAD_C[1] + R
NECK_BOTTOM = HEAD_BOTTOM + 40
TORSO_TOP = NECK_BOTTOM
TORSO_BOTTOM = TORSO_TOP + 300
TORSO_W = 130
SH_L = (HEAD_C[0] - TORSO_W // 2, TORSO_TOP)
SH_R = (HEAD_C[0] + TORSO_W // 2, TORSO_TOP)
HIP_Y = TORSO_BOTTOM
HIP_L = (HEAD_C[0] - 14, HIP_Y)
HIP_R = (HEAD_C[0] + 14, HIP_Y)
FOOT_Y = 1380
ARM_L1, ARM_L2 = 110, 100
LEG_L1, LEG_L2 = 190, 190

JOINT_ORDER = [
    ("head", 1), ("neck", 2), ("shL", 3), ("shR", 4),
    ("elbowL", 5), ("elbowR", 6), ("handL", 7), ("handR", 8),
    ("hipL", 9), ("hipR", 10), ("kneeL", 11), ("kneeR", 12),
    ("footL", 13), ("footR", 14),
]

HAND_TARGETS = {
    "stand":    {"L": (-40, 180), "R": (40, 180)},
    "lean":     {"L": (-55, 160), "R": (30, 170)},
    "think":    {"L": (-35, 180), "R": (0, -20)},
    "point_r":  {"L": (-35, 180), "R": (210, -40)},
    "point_l":  {"L": (-210, -40), "R": (35, 180)},
    "hands_up": {"L": (-80, -190), "R": (80, -190)},
    "walk_r":   {"L": (-35, 170), "R": (35, 170)},
    "cheer":    {"L": (-130, -260), "R": (130, -260)},
    "point_up": {"L": (-35, 180), "R": (20, -540)},
    "wave":     {"L": (-35, 180), "R": (110, -70)},
}

FOOT_TARGETS = {
    "stand":    {"L": (-34, 380), "R": (34, 380)},
    "lean":     {"L": (-34, 380), "R": (34, 380)},
    "think":    {"L": (-34, 380), "R": (34, 380)},
    "point_r":  {"L": (-34, 380), "R": (34, 380)},
    "point_l":  {"L": (-34, 380), "R": (34, 380)},
    "hands_up": {"L": (-34, 380), "R": (34, 380)},
    "walk_r":   {"L": (-70, 380), "R": (94, 380)},
    "cheer":    {"L": (-34, 380), "R": (34, 380)},
    "point_up": {"L": (-34, 380), "R": (34, 380)},
    "wave":     {"L": (-34, 380), "R": (34, 380)},
}


def ik_with_pole(S, H, L1, L2, pole):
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
    return e1 if cross_pole * cross_e1 >= 0 else e2


def compute_pose(pose, dx_shift=0):
    j = {}
    j["head"] = (HEAD_C[0] + dx_shift, HEAD_C[1])
    j["neck"] = (HEAD_C[0] + dx_shift, NECK_BOTTOM)
    j["shL"] = (SH_L[0] + dx_shift, SH_L[1])
    j["shR"] = (SH_R[0] + dx_shift, SH_R[1])
    j["hipL"] = (HIP_L[0] + dx_shift, HIP_Y)
    j["hipR"] = (HIP_R[0] + dx_shift, HIP_Y)

    for side in ("L", "R"):
        S = j[f"sh{side}"]
        ht = HAND_TARGETS[pose][side]
        H = (S[0] + ht[0], S[1] + ht[1])
        pole = (S[0] + (-40 if side == "L" else 40), S[1] + 300)
        E = ik_with_pole(S, H, ARM_L1, ARM_L2, pole)
        j[f"elbow{side}"] = E
        j[f"hand{side}"] = H

    for side in ("L", "R"):
        S = j[f"hip{side}"]
        ft = FOOT_TARGETS[pose][side]
        F = (S[0] + ft[0], S[1] + ft[1])
        pole = (S[0], HIP_Y + 340)
        K = ik_with_pole(S, F, LEG_L1, LEG_L2, pole)
        j[f"knee{side}"] = K
        j[f"foot{side}"] = F

    return j


def bone_lengths(j):
    def dist(a, b):
        return math.hypot(j[a][0] - j[b][0], j[a][1] - j[b][1])
    return {
        "shL-elbowL": dist("shL", "elbowL"),
        "elbowL-handL": dist("elbowL", "handL"),
        "shR-elbowR": dist("shR", "elbowR"),
        "elbowR-handR": dist("elbowR", "handR"),
        "hipL-kneeL": dist("hipL", "kneeL"),
        "kneeL-footL": dist("kneeL", "footL"),
        "hipR-kneeR": dist("hipR", "kneeR"),
        "kneeR-footR": dist("kneeR", "footR"),
        "shL-shR": dist("shL", "shR"),
        "hipL-hipR": dist("hipL", "hipR"),
        "head-diam": D,
        "torso-len": TORSO_BOTTOM - TORSO_TOP,
        "leg-vert": FOOT_Y - HIP_Y,
    }


def draw_debug_skin(j, cell_x, cell_y, scale):
    """Draw stick figure with numbered joints."""
    lines = []
    sx, sy = cell_x, cell_y

    def tr(x, y):
        return (sx + x * scale, sy + y * scale)

    # Torso capsule
    lines.append(
        f'<line x1="{tr(HEAD_C[0], NECK_BOTTOM)[0]:.0f}" y1="{tr(HEAD_C[0], NECK_BOTTOM)[1]:.0f}" '
        f'x2="{tr(HEAD_C[0], HIP_Y)[0]:.0f}" y2="{tr(HEAD_C[0], HIP_Y)[1]:.0f}" '
        f'stroke="{INK}" stroke-width="{TORSO_W * scale:.0f}" stroke-linecap="round" fill="none"/>')
    # Neck
    lines.append(
        f'<line x1="{tr(HEAD_C[0], HEAD_BOTTOM)[0]:.0f}" y1="{tr(HEAD_C[0], HEAD_BOTTOM)[1]:.0f}" '
        f'x2="{tr(HEAD_C[0], NECK_BOTTOM)[0]:.0f}" y2="{tr(HEAD_C[0], NECK_BOTTOM)[1]:.0f}" '
        f'stroke="{INK}" stroke-width="10" stroke-linecap="round"/>')
    # Head
    lines.append(
        f'<circle cx="{tr(*HEAD_C)[0]:.0f}" cy="{tr(*HEAD_C)[1]:.0f}" r="{R * scale:.0f}" fill="#FFFFFF" stroke="{INK}" stroke-width="6"/>')
    # Eyes (no nose)
    lines.append(f'<circle cx="{tr(HEAD_C[0]-30, HEAD_C[1]+10)[0]:.0f}" cy="{tr(HEAD_C[0]-30, HEAD_C[1]+10)[1]:.0f}" r="{10 * scale:.0f}" fill="{INK}"/>')
    lines.append(f'<circle cx="{tr(HEAD_C[0]+30, HEAD_C[1]+10)[0]:.0f}" cy="{tr(HEAD_C[0]+30, HEAD_C[1]+10)[1]:.0f}" r="{10 * scale:.0f}" fill="{INK}"/>')
    # Mouth
    lines.append(f'<path d="M{tr(HEAD_C[0]-24, HEAD_C[1]+32)[0]:.0f} {tr(HEAD_C[0]-24, HEAD_C[1]+32)[1]:.0f} q24 14 48 0" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>')
    # Arms
    for side in ("L", "R"):
        lines.append(
            f'<line x1="{tr(*j[f"sh{side}"])[0]:.0f}" y1="{tr(*j[f"sh{side}"])[1]:.0f}" '
            f'x2="{tr(*j[f"elbow{side}"])[0]:.0f}" y2="{tr(*j[f"elbow{side}"])[1]:.0f}" '
            f'stroke="{INK}" stroke-width="16" stroke-linecap="round" fill="none"/>')
        lines.append(
            f'<line x1="{tr(*j[f"elbow{side}"])[0]:.0f}" y1="{tr(*j[f"elbow{side}"])[1]:.0f}" '
            f'x2="{tr(*j[f"hand{side}"])[0]:.0f}" y2="{tr(*j[f"hand{side}"])[1]:.0f}" '
            f'stroke="{INK}" stroke-width="16" stroke-linecap="round" fill="none"/>')
        # Hand dot
        lines.append(f'<circle cx="{tr(*j[f"hand{side}"])[0]:.0f}" cy="{tr(*j[f"hand{side}"])[1]:.0f}" r="{13 * scale:.0f}" fill="{INK}"/>')
    # Legs
    for side in ("L", "R"):
        lines.append(
            f'<line x1="{tr(*j[f"hip{side}"])[0]:.0f}" y1="{tr(*j[f"hip{side}"])[1]:.0f}" '
            f'x2="{tr(*j[f"knee{side}"])[0]:.0f}" y2="{tr(*j[f"knee{side}"])[1]:.0f}" '
            f'stroke="{INK}" stroke-width="16" stroke-linecap="round" fill="none"/>')
        lines.append(
            f'<line x1="{tr(*j[f"knee{side}"])[0]:.0f}" y1="{tr(*j[f"knee{side}"])[1]:.0f}" '
            f'x2="{tr(*j[f"foot{side}"])[0]:.0f}" y2="{tr(*j[f"foot{side}"])[1]:.0f}" '
            f'stroke="{INK}" stroke-width="16" stroke-linecap="round" fill="none"/>')
        # Foot dot
        lines.append(f'<circle cx="{tr(*j[f"foot{side}"])[0]:.0f}" cy="{tr(*j[f"foot{side}"])[1]:.0f}" r="{13 * scale:.0f}" fill="{INK}"/>')
    # Numbered joints
    dot_r = 10 * scale
    for name, num in JOINT_ORDER:
        x, y = tr(*j[name])
        lines.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{dot_r:.0f}" fill="#FFFFFF" stroke="{INK}" stroke-width="2"/>')
        lines.append(f'<text x="{x:.0f}" y="{y + dot_r / 2:.0f}" text-anchor="middle" font-size="{14 * scale:.0f}" font-weight="800" fill="{INK}">{num}</text>')
    return "\n".join(lines)


def draw_full_skin(j, cell_x, cell_y, scale):
    """Draw full skin: hoodie, beanie, face."""
    lines = []
    sx, sy = cell_x, cell_y

    def tr(x, y):
        return (sx + x * scale, sy + y * scale)

    # Torso: blue capsule stroke
    lines.append(
        f'<line x1="{tr(HEAD_C[0], NECK_BOTTOM)[0]:.0f}" y1="{tr(HEAD_C[0], NECK_BOTTOM)[1]:.0f}" '
        f'x2="{tr(HEAD_C[0], HIP_Y)[0]:.0f}" y2="{tr(HEAD_C[0], HIP_Y)[1]:.0f}" '
        f'stroke="{BLUE}" stroke-width="{TORSO_W * scale:.0f}" stroke-linecap="round" fill="none"/>')
    # White U collar
    lines.append(
        f'<path d="M{tr(HEAD_C[0]-30, HEAD_BOTTOM)[0]:.0f} {tr(HEAD_C[0]-30, HEAD_BOTTOM)[1]:.0f} Q{tr(HEAD_C[0], HEAD_BOTTOM-20)[0]:.0f} {tr(HEAD_C[0], HEAD_BOTTOM-20)[1]:.0f} {tr(HEAD_C[0]+30, HEAD_BOTTOM)[0]:.0f} {tr(HEAD_C[0]+30, HEAD_BOTTOM)[1]:.0f}" '
        f'fill="none" stroke="{WHITE}" stroke-width="6" stroke-linecap="round"/>')
    # Hood crescent
    lines.append(
        f'<path d="M{tr(HEAD_C[0]-34, HEAD_BOTTOM-40)[0]:.0f} {tr(HEAD_C[0]-34, HEAD_BOTTOM-40)[1]:.0f} Q{tr(HEAD_C[0], HEAD_BOTTOM-62)[0]:.0f} {tr(HEAD_C[0], HEAD_BOTTOM-62)[1]:.0f} {tr(HEAD_C[0]+34, HEAD_BOTTOM-40)[0]:.0f} {tr(HEAD_C[0]+34, HEAD_BOTTOM-40)[1]:.0f}" '
        f'fill="none" stroke="{WHITE}" stroke-width="8" stroke-linecap="round" opacity="0.9"/>')
    # Neck
    lines.append(
        f'<line x1="{tr(HEAD_C[0], HEAD_BOTTOM)[0]:.0f}" y1="{tr(HEAD_C[0], HEAD_BOTTOM)[1]:.0f}" '
        f'x2="{tr(HEAD_C[0], NECK_BOTTOM)[0]:.0f}" y2="{tr(HEAD_C[0], NECK_BOTTOM)[1]:.0f}" '
        f'stroke="{INK}" stroke-width="10" stroke-linecap="round"/>')
    # Head
    lines.append(
        f'<circle cx="{tr(*HEAD_C)[0]:.0f}" cy="{tr(*HEAD_C)[1]:.0f}" r="{R * scale:.0f}" fill="#FFFFFF" stroke="{INK}" stroke-width="7"/>')
    # Beanie cuff
    cuff_w = int(D * 1.06)
    cuff_x = HEAD_C[0] - cuff_w // 2
    cuff_y = HEAD_C[1] - 30
    lines.append(
        f'<rect x="{tr(cuff_x, cuff_y)[0]:.0f}" y="{tr(cuff_x, cuff_y)[1]:.0f}" width="{cuff_w * scale:.0f}" height="{30 * scale:.0f}" rx="8" fill="#FF6B5E"/>')
    # Beanie dome
    lines.append(
        f'<path d="M{tr(cuff_x, cuff_y)[0]:.0f} {tr(cuff_x, cuff_y)[1]:.0f} Q{tr(HEAD_C[0], HEAD_C[1]-110)[0]:.0f} {tr(HEAD_C[0], HEAD_C[1]-110)[1]:.0f} {tr(cuff_x+cuff_w, cuff_y)[0]:.0f} {tr(cuff_x+cuff_w, cuff_y)[1]:.0f}" '
        f'fill="none" stroke="{RED}" stroke-width="26" stroke-linecap="round"/>')
    # Eyes (no nose)
    lines.append(f'<circle cx="{tr(HEAD_C[0]-30, HEAD_C[1]+10)[0]:.0f}" cy="{tr(HEAD_C[0]-30, HEAD_C[1]+10)[1]:.0f}" r="{10 * scale:.0f}" fill="{INK}"/>')
    lines.append(f'<circle cx="{tr(HEAD_C[0]+30, HEAD_C[1]+10)[0]:.0f}" cy="{tr(HEAD_C[0]+30, HEAD_C[1]+10)[1]:.0f}" r="{10 * scale:.0f}" fill="{INK}"/>')
    # Mouth
    lines.append(f'<path d="M{tr(HEAD_C[0]-24, HEAD_C[1]+32)[0]:.0f} {tr(HEAD_C[0]-24, HEAD_C[1]+32)[1]:.0f} q24 14 48 0" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>')
    # Arms
    for side in ("L", "R"):
        lines.append(
            f'<line x1="{tr(*j[f"sh{side}"])[0]:.0f}" y1="{tr(*j[f"sh{side}"])[1]:.0f}" '
            f'x2="{tr(*j[f"elbow{side}"])[0]:.0f}" y2="{tr(*j[f"elbow{side}"])[1]:.0f}" '
            f'stroke="{INK}" stroke-width="16" stroke-linecap="round" fill="none"/>')
        lines.append(
            f'<line x1="{tr(*j[f"elbow{side}"])[0]:.0f}" y1="{tr(*j[f"elbow{side}"])[1]:.0f}" '
            f'x2="{tr(*j[f"hand{side}"])[0]:.0f}" y2="{tr(*j[f"hand{side}"])[1]:.0f}" '
            f'stroke="{INK}" stroke-width="16" stroke-linecap="round" fill="none"/>')
        lines.append(f'<circle cx="{tr(*j[f"hand{side}"])[0]:.0f}" cy="{tr(*j[f"hand{side}"])[1]:.0f}" r="{13 * scale:.0f}" fill="{INK}"/>')
    # Legs
    for side in ("L", "R"):
        lines.append(
            f'<line x1="{tr(*j[f"hip{side}"])[0]:.0f}" y1="{tr(*j[f"hip{side}"])[1]:.0f}" '
            f'x2="{tr(*j[f"knee{side}"])[0]:.0f}" y2="{tr(*j[f"knee{side}"])[1]:.0f}" '
            f'stroke="{INK}" stroke-width="16" stroke-linecap="round" fill="none"/>')
        lines.append(
            f'<line x1="{tr(*j[f"knee{side}"])[0]:.0f}" y1="{tr(*j[f"knee{side}"])[1]:.0f}" '
            f'x2="{tr(*j[f"foot{side}"])[0]:.0f}" y2="{tr(*j[f"foot{side}"])[1]:.0f}" '
            f'stroke="{INK}" stroke-width="16" stroke-linecap="round" fill="none"/>')
        lines.append(f'<circle cx="{tr(*j[f"foot{side}"])[0]:.0f}" cy="{tr(*j[f"foot{side}"])[1]:.0f}" r="{13 * scale:.0f}" fill="{INK}"/>')
    # Numbered joints
    dot_r = 10 * scale
    for name, num in JOINT_ORDER:
        x, y = tr(*j[name])
        lines.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{dot_r:.0f}" fill="#FFFFFF" stroke="{INK}" stroke-width="2"/>')
        lines.append(f'<text x="{x:.0f}" y="{y + dot_r / 2:.0f}" text-anchor="middle" font-size="{14 * scale:.0f}" font-weight="800" fill="{INK}">{num}</text>')
    return "\n".join(lines)


def main():
    poses = list(HAND_TARGETS.keys())
    cols = 2
    rows = math.ceil(len(poses) / cols)
    cell_w, cell_h = W // cols, H // rows
    margin = 20

    # Figure bounds at full size: head top y=420, foot y=1380 → height 960
    # Fit figure in cell with margin: scale = min((cell_w-2m)/fig_w, (cell_h-2m)/fig_h)
    fig_w = 500   # approximate max width (arms out)
    fig_h = FOOT_Y - HEAD_TOP   # 960
    scale = min((cell_w - 2 * margin) / fig_w, (cell_h - 2 * margin) / fig_h)

    # Center figure in cell horizontally, align feet near bottom
    fig_center_x = HEAD_C[0]
    cell_cx = cell_w / 2
    offset_x = cell_cx - fig_center_x * scale
    offset_y = cell_h - FOOT_Y * scale - margin  # feet at bottom with margin

    print(f"Canvas: {W}x{H}, cells: {cell_w}x{cell_h}, scale: {scale:.3f}")

    cells = []
    all_lengths = {}
    for i, pose in enumerate(poses):
        col, row = i % cols, i // cols
        cx, cy = col * cell_w, row * cell_h
        j = compute_pose(pose)

        # Draw cell background
        cell_svg = f'<rect x="{cx}" y="{cy}" width="{cell_w}" height="{cell_h}" fill="#DDDDDD"/>'
        # Cell border
        cell_svg += f'<rect x="{cx+margin}" y="{cy+margin}" width="{cell_w-2*margin}" height="{cell_h-2*margin}" fill="none" stroke="#FFFFFF" stroke-width="2"/>'

        # Draw figure
        if FULL:
            fig_svg = draw_full_skin(j, cx + offset_x, cy + offset_y, scale)
        else:
            fig_svg = draw_debug_skin(j, cx + offset_x, cy + offset_y, scale)

        # Ground line at feet
        foot_y_px = cy + offset_y + FOOT_Y * scale
        cell_svg += f'<line x1="{cx+margin}" y1="{foot_y_px:.0f}" x2="{cx+cell_w-margin}" y2="{foot_y_px:.0f}" stroke="#FFFFFF" stroke-width="3" stroke-dasharray="8 4"/>'

        # Caption band (y 1480-1650 mapped to cell)
        cap_top_px = cy + offset_y + CAPTION_TOP * scale if False else None
        # Caption band is below the figure (foot at 1380, caption at 1480-1650)
        # Map to cell coordinates
        cap_top_cell = cy + offset_y + 1480 * scale
        cap_bot_cell = cy + offset_y + 1650 * scale
        if cap_top_cell < cy + cell_h:
            cell_svg += f'<rect x="{cx+margin}" y="{cap_top_cell:.0f}" width="{cell_w-2*margin}" height="{cap_bot_cell-cap_top_cell:.0f}" fill="none" stroke="#15171C" stroke-width="2" stroke-dasharray="6 4" opacity="0.5"/>'

        # Pose label
        cell_svg += f'<text x="{cx+cell_w//2}" y="{cy+margin+30}" text-anchor="middle" font-size="24" font-weight="800" fill="#15171C">{pose}</text>'

        # Bone lengths text under figure
        bl = bone_lengths(j)
        all_lengths[pose] = bl
        len_text = " | ".join(f"{k}:{v:.0f}" for k, v in bl.items())
        # Find lowest joint y
        max_joint_y = max(cy + offset_y + j[name][1] * scale for name, _ in JOINT_ORDER)
        text_y = min(cy + cell_h - margin - 10, max_joint_y + 30 * scale)
        cell_svg += f'<text x="{cx+cell_w//2}" y="{text_y:.0f}" text-anchor="middle" font-size="{10 * scale:.0f}" font-family="monospace" fill="#15171C">{len_text}</text>'

        cell_svg += fig_svg
        cells.append(cell_svg)

    html = f'''<!doctype html>
<html><head><meta charset="UTF-8"><style>
body{{margin:0;width:{W}px;height:{H}px;background:#DDDDDD;font-family:sans-serif;overflow:hidden;}}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="3.0" data-width="{W}" data-height="{H}">
<svg width="{W}" height="{H}" xmlns="http://www.w3.org/2000/svg">
  {"".join(cells)}
</svg>
</div>
<script>window.__timelines = window.__timelines || {{}}; window.__timelines["main"] = {{progress:()=>0, seek:()=>{{}}, duration:()=>3.0}};</script>
</body></html>'''

    suffix = "-full" if FULL else "-debug"
    proj = f"{STUDIO}/hf/pose-sheet{suffix}"
    shutil.rmtree(proj, ignore_errors=True)
    os.makedirs(proj, exist_ok=True)
    for f in ("package.json", "hyperframes.json", "meta.json"):
        if os.path.exists(f"{SCAFFOLD}/{f}"):
            shutil.copy(f"{SCAFFOLD}/{f}", f"{proj}/{f}")
    os.makedirs(f"{proj}/assets/sfx", exist_ok=True)
    for s in ("click", "pop", "check", "whoosh", "ding"):
        shutil.copy(f"{SFX}/{s}.wav", f"{proj}/assets/sfx/{s}.wav")

    silent = f"{proj}/assets/silent.wav"
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", "1", "-q:a", "9", silent], capture_output=True)

    html_path = f"{proj}/index.html"
    open(html_path, "w").write(html)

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
    dst = f"{STUDIO}/out/pose-sheet{suffix}.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src,
                    "-c:v", "libx264", "-crf", "16", "-preset", "slow",
                    "-pix_fmt", "yuv420p", dst], check=True)
    print("rendered:", dst)

    # Extract first frame as PNG
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", dst, "-frames:v", "1",
                    f"{STUDIO}/out/pose-sheet{suffix}.png"], capture_output=True)
    print("frame:", f"{STUDIO}/out/pose-sheet{suffix}.png")

    # Print bone length table
    print("\n=== Bone length table (px) ===")
    for pose in poses:
        bl = all_lengths[pose]
        print(f"\n{pose}:")
        for k, v in bl.items():
            print(f"  {k}: {v:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
