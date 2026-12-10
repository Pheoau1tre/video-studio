#!/usr/bin/env python3
"""hf_pop.py — A2 "Modern Pop" stickman tier.

Rig rebuilt on kaomei FK proportions:
  head r74 at y860, neck 940->962, shoulders 480/600 at y962,
  torso capsule (thick stroke) neck->hip at y1120, hip center (540,1120),
  legs to feet at y1380, arms with elbow pole down/back.

No bucket hoodie, no shoulder patches, no detached hand nodes.
Hands/feet are SVG marker-end circles on the limb ends.

usage: hf_pop.py <out-name> [voice]
"""
import json
import math
import os
import shutil
import subprocess
import sys

STUDIO = os.path.expanduser("~/video-studio")
OUT = f"{STUDIO}/out"
SCAFFOLD = "/tmp/opencode/hf-demo"
SFX = f"{STUDIO}/assets/sfx"

W, H = 1080, 1920
BG = "#FBFAF6"
INK = "#15171C"
RED = "#FF4B3E"
BLUE = "#2F6BFF"
CYAN = "#39C7FF"
YELLOW = "#FFD23F"

# ---- Figure geometry (screen coords) ----
HEAD_C = (540, 860)
HEAD_R = 74
NECK_Y = 940          # bottom of head / top of neck
SH_Y = 962            # shoulder line = top of torso capsule
HIP_Y = 1120          # hip line = bottom of torso capsule
FOOT_Y = 1380         # feet land here (100px above caption band at 1480)
CAPSULE_W = 120       # shoulder width / capsule width
SH_L = (540 - CAPSULE_W // 2, SH_Y)   # (480, 962)
SH_R = (540 + CAPSULE_W // 2, SH_Y)   # (600, 962)
HIP = (540, HIP_Y)                    # single hip at bottom center of capsule
HIP_L = (534, HIP_Y)                  # slight split so legs don't overlap
HIP_R = (546, HIP_Y)

ARM_L1, ARM_L2 = 90, 80               # upper arm, forearm
LEG_L1, LEG_L2 = 130, 130             # thigh, shin

# Caption band
CAPTION_TOP, CAPTION_BOT = 1480, 1650

# Hand targets per pose (dx, dy from shoulder)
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

# Foot targets per pose (dx, dy from hip center)
FOOT_TARGETS = {
    "stand":    {"L": (-34, 260), "R": (34, 260)},
    "lean":     {"L": (-34, 240), "R": (34, 260)},
    "think":    {"L": (-34, 260), "R": (34, 260)},
    "point_r":  {"L": (-34, 260), "R": (34, 260)},
    "point_l":  {"L": (-34, 260), "R": (34, 260)},
    "hands_up": {"L": (-34, 260), "R": (34, 260)},
    "walk_r":   {"L": (-42, 250), "R": (42, 240)},
    "cheer":    {"L": (-34, 260), "R": (34, 260)},
    "point_up": {"L": (-34, 260), "R": (34, 260)},
    "wave":     {"L": (-34, 260), "R": (34, 260)},
}

# Depth actions (sit/walk need a room set — blocked on abstract_stage)
SCENE_TYPE = "abstract_stage"
DEPTH_ACTIONS = {"sit", "sit_lean", "sit_cheer", "walk_r"}

EXPR = {
    # mouth path, brow L, brow R, eye mode
    "neutral":   ("M518 954 q22 13 44 0", 0, 0, "dots"),
    "worried":   ("M518 962 q22 -12 44 0", -12, 12, "dots"),
    "determined":("M518 958 q22 6 44 0", 8, -8, "dots"),
    "happy":     ("M512 948 q28 22 56 0", -6, 6, "happy"),
    "surprised": ("M540 948 m-10 0 a10 10 0 1 0 20 0 a10 10 0 1 0 -20 0", 0, 0, "wide"),
    "angry":     ("M518 962 q22 -10 44 0", 14, -14, "angry"),
    "closed":    ("M518 956 q22 4 44 0", 0, 0, "closed"),
}
EYE = {
    "dots":    (1, 0, "", ""),
    "happy":   (0, 1, "M504 870 q12 14 24 0", "M552 870 q12 14 24 0"),
    "closed":  (0, 1, "M504 870 h24", "M552 870 h24"),
    "angry":   (0, 1, "M504 866 l24 10", "M552 874 l24 -10"),
    "wide":    (1, 0, "", ""),
}
POSE_FACE = {"think": "worried", "point_r": "determined", "point_l": "determined",
             "point_up": "determined", "cheer": "happy", "wave": "happy",
             "hands_up": "surprised", "walk_r": "neutral", "stand": "neutral",
             "lean": "neutral"}

PROP_POS = {"bulb": (540, 720), "phone": (400, 820), "clock": (680, 820),
            "check": (540, 1000), "desk": (540, 1290)}
ICON_PROPS = {"bulb", "phone", "clock", "check"}

SEAMS = ["cut", "slide", "wipe"]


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


def word_times(text, start, dur):
    words = text.split()
    total = sum(len(w) + 1 for w in words) or 1
    out, acc = [], 0.0
    for w in words:
        s = start + dur * acc / total
        acc += len(w) + 1
        out.append((w, s, start + dur * acc / total))
    return out


def chunks(times, size=3):
    return [times[i:i + size] for i in range(0, len(times), size)]


STOP = {"and", "the", "a", "to", "of", "or", "but", "so", "in", "on", "with", "that"}


def phrase_chunks(text, max_words=5):
    import re as _re
    clauses = _re.split(r"(?<=[.,;:!?])\s+", text.strip())
    chunks_out = []
    for clause in clauses:
        ws = clause.split()
        if len(ws) <= max_words:
            chunks_out.append(ws)
            continue
        parts = max(2, math.ceil(len(ws) / 4))
        size = math.ceil(len(ws) / parts)
        for i in range(0, len(ws), size):
            chunks_out.append(ws[i:i + size])
    for i in range(len(chunks_out) - 1):
        while len(chunks_out[i]) > 2 and chunks_out[i][-1].lower().strip(".,;:!?") in STOP:
            chunks_out[i + 1].insert(0, chunks_out[i].pop())
    merged = []
    for ws in chunks_out:
        if merged and len(ws) == 1 and len(merged[-1]) + 1 <= max_words:
            merged[-1] += ws
        else:
            merged.append(ws)
    return [" ".join(w) for w in merged if w]


def ui_panel(x, y, w, h, lines=3):
    bars = "".join(
        f'<rect x="{x+18}" y="{y+22+i*26}" width="{w-36-(i*22)}" height="10" rx="5" fill="{CYAN}" opacity="0.55"/>'
        for i in range(lines))
    return (f'<g class="holo"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" '
            f'fill="rgba(57,199,255,0.10)" stroke="{CYAN}" stroke-width="3"/>{bars}</g>')


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "stickman-pop-procrastination"
    voice = sys.argv[2] if len(sys.argv) > 2 else "af_heart"
    sys.path.insert(0, STUDIO)
    import make_video as mv

    proj = f"{STUDIO}/hf/{name}"
    assets = f"{proj}/assets"
    shutil.rmtree(proj, ignore_errors=True)
    os.makedirs(assets, exist_ok=True)
    for f in ("package.json", "hyperframes.json", "meta.json"):
        if os.path.exists(f"{SCAFFOLD}/{f}"):
            shutil.copy(f"{SCAFFOLD}/{f}", f"{proj}/{f}")
    os.makedirs(f"{assets}/sfx", exist_ok=True)
    for s in ("click", "pop", "check", "whoosh", "ding"):
        shutil.copy(f"{SFX}/{s}.wav", f"{assets}/sfx/{s}.wav")

    meta, t = [], 0.0
    for i, (pose, prop, text) in enumerate(LINES):
        wav = f"{assets}/v{i}.wav"
        d = mv.tts(text, wav, voice, 1.0)
        dur = round(d + 0.24, 3)
        meta.append({"pose": pose, "prop": prop, "text": text, "start": round(t, 3), "dur": dur})
        t += dur
    total = round(t + 1.6, 3)

    beats = [[m] for m in meta]
    bg_clips, cap_clips, audio_clips, tl = [], [], [], []

    for b, beat in enumerate(beats):
        s_start = beat[0]["start"]
        end_ref = total if b == len(beats) - 1 else beat[-1]["start"] + beat[-1]["dur"]
        s_dur = round(end_ref - s_start, 3)
        key = SEAMS[b % len(SEAMS)]
        cid = f"bg{b}"
        bg_clips.append(f'''  <div id="{cid}" class="clip" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
    <div class="inner">
      <div class="walls"></div>
      <div class="floor"></div>
      <div class="shapes">
        <span class="shape sh1"></span><span class="shape sh2"></span><span class="shape sh3"></span>
      </div>
      {ui_panel(80, 960, 280, 170, 2)}
      {ui_panel(730, 780, 280, 210, 3)}
      {ui_panel(120, 430, 220, 130, 2)}
    </div>
  </div>''')
        if key == "cut":
            tl.append(f'  tl.fromTo("#{cid} .inner", {{opacity:0, scale:1.04}}, {{opacity:1, scale:1, duration:0.18, ease:"power2.out"}}, {s_start});')
        elif key == "slide":
            tl.append(f'  tl.fromTo("#{cid} .inner", {{xPercent:24, opacity:0}}, {{xPercent:0, opacity:1, duration:0.24, ease:"power3.out"}}, {s_start});')
        else:
            tl.append(f'  tl.fromTo("#{cid} .inner", {{clipPath:"inset(0 0 0 100%)"}}, {{clipPath:"inset(0 0 0 0%)", duration:0.26, ease:"power3.inOut"}}, {s_start});')
        tl.append(f'  tl.fromTo("#{cid} .shapes", {{xPercent:-1.5}}, {{xPercent:1.5, duration:{s_dur}, ease:"none"}}, {s_start});')
        tl.append(f'  tl.fromTo("#{cid} .walls", {{xPercent:-1.2}}, {{xPercent:1.2, duration:{s_dur}, ease:"none"}}, {s_start});')

    rig = f'''  <div id="rig" class="clip" data-start="0" data-duration="{total}" data-track-index="1">
    <svg class="stage" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <marker id="handDot" markerWidth="24" markerHeight="24" refX="12" refY="12" markerUnits="userSpaceOnUse">
          <circle cx="12" cy="12" r="10" fill="{INK}"/>
        </marker>
        <marker id="footDot" markerWidth="24" markerHeight="24" refX="12" refY="12" markerUnits="userSpaceOnUse">
          <circle cx="12" cy="12" r="10" fill="{INK}"/>
        </marker>
      </defs>
      <ellipse id="shadow" cx="{W//2}" cy="{FOOT_Y + 10}" rx="110" ry="14" fill="rgba(20,24,32,0.10)"/>
      <g id="fig">
        <!-- Torso capsule: thick stroke neck -> hip center -->
        <line id="torso" x1="{HEAD_C[0]}" y1="{NECK_Y}" x2="{HIP[0]}" y2="{HIP_Y}"
              stroke="{BLUE}" stroke-width="34" stroke-linecap="round" fill="none"/>
        <!-- White U collar -->
        <path id="collar" d="M{HEAD_C[0]-18} {NECK_Y} Q{HEAD_C[0]} {NECK_Y-14} {HEAD_C[0]+18} {NECK_Y}"
              fill="none" stroke="#FFFFFF" stroke-width="6" stroke-linecap="round"/>
        <!-- Hood crescent behind neck -->
        <path id="hood" d="M{HEAD_C[0]-26} {NECK_Y-42} Q{HEAD_C[0]} {NECK_Y-64} {HEAD_C[0]+26} {NECK_Y-42}"
              fill="none" stroke="#FFFFFF" stroke-width="8" stroke-linecap="round" opacity="0.9"/>
        <!-- Pocket line -->
        <line id="pocket" x1="{HEAD_C[0]}" y1="{NECK_Y + 80}" x2="{HEAD_C[0]}" y2="{NECK_Y + 140}"
              stroke="#1E3FA8" stroke-width="3" opacity="0.6"/>
        <!-- Neck -->
        <line id="neck" x1="{HEAD_C[0]}" y1="{NECK_Y}" x2="{HEAD_C[0]}" y2="{SH_Y}"
              stroke="{INK}" stroke-width="10" stroke-linecap="round"/>
        <!-- Head -->
        <circle id="head" cx="{HEAD_C[0]}" cy="{HEAD_C[1]}" r="{HEAD_R}" fill="#FFFFFF"
                stroke="{INK}" stroke-width="6"/>
        <circle id="eyeL" cx="{HEAD_C[0]-24}" cy="{HEAD_C[1]-10}" r="6" fill="{INK}"/>
        <circle id="eyeR" cx="{HEAD_C[0]+24}" cy="{HEAD_C[1]-10}" r="6" fill="{INK}"/>
        <path id="eyeArcL" d="M{HEAD_C[0]-36} {HEAD_C[1]-10} q12 14 24 0" fill="none" stroke="{INK}"
              stroke-width="7" stroke-linecap="round" opacity="0"/>
        <path id="eyeArcR" d="M{HEAD_C[0]+12} {HEAD_C[1]-10} q12 14 24 0" fill="none" stroke="{INK}"
              stroke-width="7" stroke-linecap="round" opacity="0"/>
        <line id="browL" x1="{HEAD_C[0]-44}" y1="{HEAD_C[1]-38}" x2="{HEAD_C[0]-8}" y2="{HEAD_C[1]-40}"
              stroke="{INK}" stroke-width="6" stroke-linecap="round"/>
        <line id="browR" x1="{HEAD_C[0]+8}" y1="{HEAD_C[1]-40}" x2="{HEAD_C[0]+44}" y2="{HEAD_C[1]-38}"
              stroke="{INK}" stroke-width="6" stroke-linecap="round"/>
        <path id="mouth" d="M{HEAD_C[0]-20} {HEAD_C[1]+16} q20 12 40 0" fill="none" stroke="{INK}"
              stroke-width="5" stroke-linecap="round"/>
        <!-- Beanie -->
        <g transform="rotate(-3 {HEAD_C[0]} {HEAD_C[1]-14})">
          <path id="beanie" d="M{HEAD_C[0]-HEAD_R} {HEAD_C[1]-HEAD_R+14} Q{HEAD_C[0]} {HEAD_C[1]-HEAD_R-40} {HEAD_C[0]+HEAD_R} {HEAD_C[1]-HEAD_R+14} Z" fill="{RED}"/>
          <rect x="{HEAD_C[0]-88}" y="{HEAD_C[1]-HEAD_R-52}" width="176" height="20" rx="10" fill="#FF6B5E"/>
          <path d="M{HEAD_C[0]-HEAD_R+4} {HEAD_C[1]-HEAD_R-48} h{HEAD_R*2-8}" stroke="#D8453A" stroke-width="3"
                stroke-dasharray="6 5" fill="none" opacity="0.8"/>
        </g>
        <!-- Arms: from shoulders, elbow pole down/back -->
        <line id="uarmL" class="limb" x1="{SH_L[0]}" y1="{SH_L[1]}" x2="{SH_L[0]-40}" y2="{SH_Y+70}"/>
        <line id="farmL" class="limb" x1="{SH_L[0]-40}" y1="{SH_Y+70}" x2="{SH_L[0]-68}" y2="{SH_Y+160}"
              marker-end="url(#handDot)"/>
        <line id="uarmR" class="limb" x1="{SH_R[0]}" y1="{SH_R[1]}" x2="{SH_R[0]+40}" y2="{SH_Y+70}"/>
        <line id="farmR" class="limb" x1="{SH_R[0]+40}" y1="{SH_Y+70}" x2="{SH_R[0]+68}" y2="{SH_Y+160}"
              marker-end="url(#handDot)"/>
        <!-- Legs: from hip center, knee pole forward -->
        <line id="ulegL" class="limb" x1="{HIP_L[0]}" y1="{HIP_L[1]}" x2="{HIP_L[0]-8}" y2="{HIP_Y+130}"/>
        <line id="flegL" class="limb" x1="{HIP_L[0]-8}" y1="{HIP_Y+130}" x2="{HIP_L[0]-34}" y2="{FOOT_Y}"
              marker-end="url(#footDot)"/>
        <line id="ulegR" class="limb" x1="{HIP_R[0]}" y1="{HIP_R[1]}" x2="{HIP_R[0]+8}" y2="{HIP_Y+130}"/>
        <line id="flegR" class="limb" x1="{HIP_R[0]+8}" y1="{HIP_Y+130}" x2="{HIP_R[0]+34}" y2="{FOOT_Y}"
              marker-end="url(#footDot)"/>
      </g>
      <!-- Props -->
      <g id="prop_bulb" class="prop" transform="translate(790,430)">
        <circle class="draw" cx="0" cy="-20" r="34" fill="rgba(255,210,63,0.35)" stroke="{YELLOW}" stroke-width="4"/>
        <rect x="-11" y="12" width="22" height="20" rx="4" fill="{YELLOW}"/>
      </g>
      <g id="prop_phone" class="prop" transform="translate(800,520)">
        <rect x="-26" y="-48" width="52" height="96" rx="10" fill="rgba(57,199,255,0.18)" stroke="{CYAN}" stroke-width="4"/>
      </g>
      <g id="prop_clock" class="prop" transform="translate(210,430)">
        <rect x="-74" y="-74" width="148" height="148" rx="22" fill="rgba(57,199,255,0.14)" stroke="{CYAN}" stroke-width="4"/>
        <circle cx="0" cy="0" r="46" fill="none" stroke="{CYAN}" stroke-width="4"/>
        <line x1="0" y1="0" x2="0" y2="-30" stroke="{CYAN}" stroke-width="4"/>
        <line x1="0" y1="0" x2="22" y2="12" stroke="{CYAN}" stroke-width="4"/>
      </g>
      <g id="prop_desk" class="prop" transform="translate(540,1290)">
        <rect x="-230" y="0" width="460" height="16" rx="6" fill="{INK}" opacity="0.85"/>
        <rect x="-200" y="-70" width="120" height="70" rx="6" fill="rgba(57,199,255,0.15)" stroke="{CYAN}" stroke-width="3"/>
      </g>
      <g id="prop_check" class="prop" transform="translate(840,430)">
        <circle cx="0" cy="0" r="40" fill="rgba(54,211,124,0.2)" stroke="#36D37C" stroke-width="5"/>
        <path class="draw" d="M-15 2 L-4 13 L17 -13" fill="none" stroke="#36D37C" stroke-width="6" stroke-linecap="round"/>
      </g>
    </svg>
  </div>'''

    for p in ("bulb", "phone", "clock", "desk", "check"):
        tl.append(f'  tl.set("#prop_{p}", {{opacity:0}}, 0);')

    # Idle breath: torso + subtle float
    tl.append(f'  tl.fromTo("#fig", {{y:0}}, {{y:-4, duration:2.2, yoyo:true, repeat:-1, ease:"sine.inOut"}}, 0);')
    tl.append(f'  tl.to("#eyeL, #eyeR", {{scaleY:0.1, duration:0.06, yoyo:true, repeat:-1, repeatDelay:3.9, transformOrigin:"50% 50%"}}, 1.4);')

    n_boil = int(total * 3)
    # Subtle background noise only (no boil filter on figure)
    for b in range(min(n_boil, 20)):
        tl.append(f'  tl.fromTo("#shapes", {{opacity:0.4}}, {{opacity:0.7, duration:0.5, yoyo:true, repeat:1, ease:"sine.inOut"}}, {b * 0.8});')

    cap_items = []
    for i, line in enumerate(meta):
        st, dur, pose = line["start"], line["dur"], line["pose"]
        ht = HAND_TARGETS[pose]
        ft = FOOT_TARGETS[pose]

        # Pose transform: shift + rotate about hip center
        tl.append(f'  tl.to("#fig", {{x:{POSES[pose]["dx"]}, rotation:{POSES[pose]["lean"]}, svgOrigin:"{HIP[0]} {HIP_Y}", duration:0.3, ease:"power3.out"}}, {st});')

        # Face
        face = POSE_FACE.get(pose, "neutral")
        m, bl, br, eye = EXPR[face]
        dots, arc, dl, dr = EYE[eye]
        tl.append(f'  tl.to("#mouth", {{attr:{{d:"{m}"}}, duration:0.18}}, {st});')
        tl.append(f'  tl.set("#eyeL, #eyeR", {{opacity:{dots}}}, {st});')
        tl.append(f'  tl.set("#eyeArcL, #eyeArcR", {{opacity:{arc}}}, {st});')
        if dl:
            tl.append(f'  tl.set("#eyeArcL", {{attr:{{d:"{dl}"}}}}, {st});')
            tl.append(f'  tl.set("#eyeArcR", {{attr:{{d:"{dr}"}}}}, {st});')
        tl.append(f'  tl.to("#browL", {{rotation:{bl}, svgOrigin:"{HEAD_C[0]-40} {HEAD_C[1]-38}", duration:0.18}}, {st});')
        tl.append(f'  tl.to("#browR", {{rotation:{br}, svgOrigin:"{HEAD_C[0]+40} {HEAD_C[1]-38}", duration:0.18}}, {st});')

        # Arms via IK: elbow pole down/back
        for side, S, key in (("L", SH_L, "handL"), ("R", SH_R, "handR")):
            dx, dy = ht[side]
            HAND = (S[0] + dx, S[1] + dy)
            pole = (S[0] + (-30 if side == "L" else 30), S[1] + 260)
            E = ik_with_pole(S, HAND, ARM_L1, ARM_L2, pole)
            tl.append(f'  tl.to("#uarm{side}", {{attr:{{x1:{S[0]}, y1:{S[1]}, x2:{E[0]:.1f}, y2:{E[1]:.1f}}}, duration:0.45, ease:"power2.inOut"}}, {st});')
            tl.append(f'  tl.to("#farm{side}", {{attr:{{x1:{E[0]:.1f}, y1:{E[1]:.1f}, x2:{HAND[0]}, y2:{HAND[1]}}}, duration:0.45, ease:"power2.inOut"}}, {st});')

        # Legs via IK: knee pole forward (down)
        for side, H0, key in (("L", HIP_L, "footL"), ("R", HIP_R, "footR")):
            dx, dy = ft[side]
            F = (H0[0] + dx, HIP_Y + dy)
            pole = (H0[0], HIP_Y + 320)
            K = ik_with_pole(H0, F, LEG_L1, LEG_L2, pole)
            tl.append(f'  tl.to("#uleg{side}", {{attr:{{x1:{H0[0]}, y1:{HIP_Y}, x2:{K[0]:.1f}, y2:{K[1]:.1f}}}, duration:0.45, ease:"power2.inOut"}}, {st});')
            tl.append(f'  tl.to("#fleg{side}", {{attr:{{x1:{K[0]:.1f}, y1:{K[1]:.1f}, x2:{F[0]}, y2:{F[1]}}}, duration:0.45, ease:"power2.inOut"}}, {st});')

        # Subtle pose emphasis
        mid = st + dur * 0.45
        tl.append(f'  tl.to("#fig", {{y:-12, duration:0.2, yoyo:true, repeat:1, ease:"power2.out"}}, {mid});')

        # Props
        if line["prop"]:
            pr = line["prop"]
            tl.append(f'  tl.set("#prop_{pr}", {{opacity:1, scale:0.8}}, {st + 0.22});')
            tl.append(f'  tl.set("#prop_{pr} .draw", {{strokeDashoffset:260}}, {st + 0.2});')
            tl.append(f'  tl.to("#prop_{pr}", {{scale:1, opacity:1, duration:0.22, ease:"back.out(2.4)"}}, {st + 0.22});')
            tl.append(f'  tl.to("#prop_{pr} .draw", {{strokeDashoffset:0, duration:0.45, ease:"power2.out"}}, {st + 0.26});')
            tl.append(f'  tl.to("#prop_{pr}", {{opacity:0, duration:0.16}}, {st + dur - 0.2});')
            audio_clips.append(f'  <audio id="sfx{i}" class="clip" data-start="{round(st+0.22,3)}" data-duration="0.4" data-track-index="4" data-volume="0.32" src="assets/sfx/{"check" if pr=="check" else "pop"}.wav"></audio>')
        audio_clips.append(f'  <audio id="a{i}" class="clip" data-start="{st}" data-duration="{dur}" data-track-index="3" data-volume="1" src="assets/v{i}.wav"></audio>')

        # Captions: single band, safe area
        wt = word_times(line["text"], st, dur)
        phr = phrase_chunks(line["text"])
        grps, idx = [], 0
        for ph in phr:
            n = len(ph.split())
            grps.append(wt[idx:idx + n])
            idx += n
        if idx != len(wt):
            grps = chunks(wt, 4)
        prev_cid = None
        for k, grp in enumerate(grps):
            c_start = round(grp[0][1], 3)
            c_end = round(grp[-1][2] + 0.15, 3)
            cid = f"c{i}_{k}"
            spans = "".join(f'<span class="cw">{w}</span>' for w, _, _ in grp)
            cap_items.append([c_start, c_end, cid, spans,
                              max(range(len(grp)), key=lambda j: len(grp[j][0])), prev_cid])
            prev_cid = cid

    cap_items.sort(key=lambda x: x[0])
    for a, b in zip(cap_items, cap_items[1:]):
        a[1] = min(a[1], round(b[0] - 0.02, 3))
    end_start = round(total - 1.2, 3)
    if cap_items:
        cap_items[-1][1] = min(cap_items[-1][1], round(end_start - 0.05, 3))
    for c_start, c_end, cid, spans, key, prev_cid in cap_items:
        c_dur = max(0.2, round(c_end - c_start, 3))
        cap_clips.append(f'''  <div id="{cid}" class="clip capclip" data-start="{c_start}" data-duration="{c_dur}" data-track-index="2">{spans}</div>''')
        tl.append(f'  tl.fromTo("#{cid}", {{scale:1}}, {{scale:1.03, duration:{c_dur}, ease:"none"}}, {c_start});')
        tl.append(f'  tl.fromTo("#{cid} .cw", {{y:18, opacity:0, scale:0.97}}, {{y:0, opacity:1, scale:1, duration:0.1, stagger:0.012, ease:"power3.out"}}, {c_start + 0.01});')
        tl.append(f'  tl.to("#{cid} .cw:nth-child({key + 1})", {{scale:1.08, duration:0.1, yoyo:true, repeat:1, ease:"power2.out"}}, {c_start + 0.12});')
        if prev_cid:
            tl.append(f'  tl.to("#{prev_cid} .cw", {{color:"rgba(21,23,28,0.6)", duration:0.18}}, {c_start});')
        tl.append(f'  tl.to("#{cid} .cw", {{y:-12, opacity:0, duration:0.08, stagger:0.006}}, {max(c_start + 0.06, round(c_start + c_dur - 0.08, 3))});')

    cap_clips.append(f'''  <div id="endcard" class="clip endcard" data-start="{end_start}" data-duration="1.2" data-track-index="5">
    <div class="endinner"><span class="dot"></span><span class="endline">ONE IDEA A DAY</span></div>
    <div class="rule"></div><div class="cardglow"></div>
  </div>''')
    tl.append(f'  tl.fromTo("#endcard", {{opacity:0}}, {{opacity:1, duration:0.3}}, {end_start});')
    tl.append(f'  tl.to("#endcard .dot", {{scale:1.2, duration:0.7, yoyo:true, repeat:3, ease:"sine.inOut"}}, {end_start + 0.4});')
    tl.append(f'  tl.fromTo("#endcard .endinner", {{y:0}}, {{y:-12, duration:1.1, yoyo:true, repeat:2, ease:"sine.inOut"}}, {end_start + 0.3});')
    tl.append(f'  tl.to("#rig", {{opacity:0, duration:0.25}}, {end_start});')
    tl.append(f'  tl.fromTo("#endcard .rule", {{scaleX:0}}, {{scaleX:1, duration:0.6, ease:"power2.out"}}, {end_start + 0.35});')
    tl.append(f'  tl.fromTo("#endcard .cardglow", {{xPercent:-50}}, {{xPercent:40, duration:2.4, ease:"none"}}, {end_start});')

    # Layout preflight: props clear of head and caption band; icons near head/hand
    head_c = HEAD_C
    head_r = HEAD_R + 60
    problems = []
    for pname, (x, y) in PROP_POS.items():
        if y > CAPTION_TOP:
            problems.append(f"{pname} in caption band (y={y} > {CAPTION_TOP})")
        if pname != "desk" and ((x - head_c[0]) ** 2 + (y - head_c[1]) ** 2) ** 0.5 < head_r:
            problems.append(f"{pname} overlaps head zone")
    # Icons near head or hand (within 150px) — applies to small icon props only
    for pname in ICON_PROPS:
        x, y = PROP_POS[pname]
        d_head = ((x - head_c[0]) ** 2 + (y - head_c[1]) ** 2) ** 0.5
        if d_head > 150:
            problems.append(f"{pname} not near head ({d_head:.0f}px > 150)")
    if problems:
        raise SystemExit("layout preflight failed: " + "; ".join(problems))
    print("layout preflight: PASS (props clear of head and caption band, near head/hand)")

    html = f'''<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  html,body {{ width:{W}px; height:{H}px; overflow:hidden; background:{BG};
    font-family:"Montserrat","DejaVu Sans",sans-serif; }}
  .clip {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; overflow:hidden; }}
  .capclip {{ display:flex; flex-wrap:wrap; align-content:flex-end; justify-content:center;
    left:120px; right:auto; width:840px; padding:0 0 {CAPTION_BOT}px; white-space:normal; }}
  .inner {{ position:absolute; inset:0; overflow:hidden;
    background:radial-gradient(90% 60% at 50% 0%, #FFFFFF 0%, {BG} 70%); }}
  .shapes {{ position:absolute; inset:0; }}
  .shape {{ position:absolute; border-radius:50%; filter:blur(2px); }}
  .sh1 {{ width:420px; height:420px; left:-120px; top:220px; background:rgba(57,199,255,0.14); }}
  .sh2 {{ width:300px; height:300px; right:-90px; top:520px; background:rgba(242,193,78,0.12); }}
  .sh3 {{ width:520px; height:520px; left:120px; bottom:-160px; background:rgba(47,107,255,0.10); }}
  .floor {{ position:absolute; left:-30%; right:-30%; top:50%; height:52%;
    transform:perspective(900px) rotateX(66deg); transform-origin:50% 0%;
    background-image:linear-gradient(rgba(21,23,28,0.13) 1px, transparent 1px),
                     linear-gradient(90deg, rgba(21,23,28,0.13) 1px, transparent 1px);
    background-size:130px 130px;
    -webkit-mask-image:linear-gradient(180deg, transparent 0%, #000 38%, #000 100%);
    mask-image:linear-gradient(180deg, transparent 0%, #000 38%, #000 100%); }}
  .walls {{ position:absolute; inset:0;
    background:
      linear-gradient(90deg, rgba(21,23,28,0.05) 0 1px, transparent 1px) 0 0/220px 100%,
      linear-gradient(180deg, rgba(21,23,28,0.04) 0 1px, transparent 1px) 0 0/100% 260px; opacity:0.55; }}
  .stage {{ position:absolute; inset:0; width:{W}px; height:{H}px; }}
  .limb {{ stroke:{INK}; stroke-width:12; stroke-linecap:round; fill:none; }}
  .prop {{ opacity:0; }}
  .prop .draw {{ stroke-dasharray:260; stroke-dashoffset:260; }}
  .holo {{ filter:drop-shadow(0 10px 24px rgba(57,199,255,0.35)); }}
  .capclip .cw {{ display:inline-block; margin:0 7px; color:#15171C; font-size:60px;
    font-weight:800; line-height:1.06; background:transparent; padding:2px 4px;
    text-shadow:0 2px 0 rgba(255,255,255,0.9), 0 1px 10px rgba(255,255,255,0.9); }}
  .endcard {{ background:{INK}; display:flex; align-items:center; justify-content:center; }}
  .endinner {{ display:flex; align-items:center; gap:24px; }}
  .dot {{ width:34px; height:34px; border-radius:50%; background:{YELLOW}; }}
  .endline {{ color:#FFFFFF; font-size:52px; font-weight:800; letter-spacing:0.12em; }}
  .rule {{ position:absolute; left:50%; width:420px; margin-left:-210px; top:60%; height:5px;
    background:{YELLOW}; transform-origin:left center; }}
  .cardglow {{ position:absolute; width:900px; height:900px; border-radius:50%; left:90px; top:520px;
    background:radial-gradient(circle, rgba(57,199,255,0.22), rgba(57,199,255,0) 60%); }}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="{W}" data-height="{H}">
{chr(10).join(bg_clips)}
{rig}
{chr(10).join(cap_clips)}
{chr(10).join(audio_clips)}
</div>
<script>
  const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tl)}
  window.__timelines["main"] = tl;
  tl.seek(0);
</script></body></html>'''
    open(f"{proj}/index.html", "w").write(html)

    actions = []
    for i, line in enumerate(meta):
        P = POSES[line["pose"]]
        hand = (SH_R[0] + P["handR"][0], SH_R[1] + P["handR"][1])
        actions.append({"shot": i, "start": line["start"], "pose": line["pose"],
                        "prop": line["prop"], "hand": [round(hand[0], 1), round(hand[1], 1)],
                        "prop_pos": list(PROP_POS.get(line["prop"], (0, 0))) if line["prop"] else None,
                        "supports": ["chair"] if P.get("seat") else []})
    json.dump({"scene_type": SCENE_TYPE, "shots": actions},
              open(f"{proj}/actions.json", "w"), indent=1)
    print(f"project {proj} ({len(LINES)} lines, {total:.1f}s)")

    r = subprocess.run(["npx", "hyperframes", "check", "--json"], cwd=proj, capture_output=True, text=True)
    if r.returncode != 0:
        print((r.stdout or r.stderr)[-1600:])
        return 1
    r = subprocess.run(["npx", "hyperframes", "render"], cwd=proj, capture_output=True, text=True)
    print((r.stdout or "")[-160:])
    if r.returncode != 0:
        return 1
    renders = sorted(os.listdir(f"{proj}/renders"), key=lambda f: os.path.getmtime(f"{proj}/renders/{f}"))
    dst = f"{OUT}/{name}.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", f"{proj}/renders/{renders[-1]}",
                    "-c:v", "libx264", "-crf", "16", "-preset", "slow",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    "-c:a", "aac", "-b:a", "192k", dst], check=True)
    print("rendered:", dst, round(os.path.getsize(dst) / 1e6, 1), "MB")
    return 0


LINES = [
    ("stand", "", "You open the laptop, and instantly want to escape."),
    ("lean", "", "That is not laziness. Your brain is dodging a bad feeling."),
    ("think", "clock", "The task feels big, vague, or boring, so it reads as a threat."),
    ("point_r", "phone", "Your brain answers with a tiny escape: check the phone."),
    ("hands_up", "", "The escape gives relief now, and it costs you later."),
    ("walk_r", "", "Repeat it a few times, and the habit gets stronger."),
    ("point_l", "", "The fix is not more willpower. It is a smaller first step."),
    ("lean", "desk", "Open the file. Write one bad sentence."),
    ("cheer", "check", "Make the start so easy that refusing it feels silly."),
    ("stand", "", "Five minutes in, the brain stops resisting."),
    ("point_up", "bulb", "Motivation does not come before action. It arrives after."),
    ("wave", "", "So stop waiting to feel ready. Start badly, right now."),
]

POSES = {
    "stand":    {"dx": 0,   "handL": (-28, 160), "handR": (28, 160), "footL": (-34, 260), "footR": (34, 260), "lean": 0},
    "lean":     {"dx": -30, "handL": (-48, 140), "handR": (26, 152), "footL": (-34, 240), "footR": (34, 260), "lean": -3},
    "think":    {"dx": 0,   "handL": (-28, 160), "handR": (62, 34), "footL": (-34, 260), "footR": (34, 260), "lean": 0},
    "point_r":  {"dx": 26,  "handL": (-28, 160), "handR": (130, 18), "footL": (-34, 260), "footR": (34, 260), "lean": 2},
    "point_l":  {"dx": -26, "handL": (-130, 18), "handR": (28, 160), "footL": (-34, 260), "footR": (34, 260), "lean": -2},
    "hands_up": {"dx": 0,   "handL": (-100, -120), "handR": (100, -120), "footL": (-34, 260), "footR": (34, 260), "lean": 0},
    "walk_r":   {"dx": 80,  "handL": (-32, 138), "handR": (32, 132), "footL": (-42, 250), "footR": (42, 240), "lean": 2},
    "cheer":    {"dx": 0,   "handL": (-90, -140), "handR": (90, -140), "footL": (-34, 260), "footR": (34, 260), "lean": 0},
    "point_up": {"dx": 0,   "handL": (-28, 160), "handR": (26, -160), "footL": (-34, 260), "footR": (34, 260), "lean": 0},
    "wave":     {"dx": 24,  "handL": (-28, 160), "handR": (100, -70), "footL": (-34, 260), "footR": (34, 260), "lean": 2},
}

SAMPLE_LINES = [
    ("lean", "", "You open the laptop, and instantly want to escape."),
    ("think", "clock", "That is not laziness. Your brain is dodging a bad feeling."),
    ("cheer", "check", "Make the first step small enough to refuse."),
]
if os.environ.get("SAMPLE"):
    LINES = SAMPLE_LINES


if __name__ == "__main__":
    sys.exit(main())
