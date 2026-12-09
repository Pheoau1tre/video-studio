#!/usr/bin/env python3
"""hf_pop.py — A2 "Modern Beanie Zeke" style (white studio, red beanie, cyan UI).

Follows the kaomei stickman skill's A2/2A anchor: minimalist stick figure with a
bright red beanie (no pom-pom) and yellow t-shirt, black stick limbs, shorts, in a
bright white studio with a light-gray floor grid and glowing cyan glass UI panels.

usage: hf_pop.py <out-name> [voice]
"""
import json
import os
import shutil
import subprocess
import sys

STUDIO = os.path.expanduser("~/video-studio")
OUT = f"{STUDIO}/out"
W, H = 1080, 1920
SCAFFOLD = "/tmp/opencode/hf-demo"
SFX = f"{STUDIO}/assets/sfx"

BG = "#FBFAF6"
INK = "#15171C"
RED = "#FF4B3E"
YELLOW = "#FFD23F"
BLUE = "#2F6BFF"
CYAN = "#39C7FF"

LINES = [
    ("stand", "", "You sit down to work, and instantly want to do anything else."),
    ("lean", "", "That is not laziness. Your brain is avoiding a bad feeling."),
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
    ("stand", "", "You do not need to finish the whole thing today."),
    ("point_up", "bulb", "You only need to start it once, badly."),
    ("point_r", "", "Close the tab, open the file, and go."),
    ("wave", "", "Follow for one idea a day."),
]

SH_L = (470, 1032)
SH_R = (610, 1032)
HIP_L = (526, 1190)
HIP_R = (554, 1190)
FLOOR = 1350

# dx shifts the whole figure; limb endpoints relative to joints
POSES = {
    "stand":    {"dx": 0,   "handL": (-58, 150), "handR": (58, 150), "footL": (-26, 160), "footR": (26, 160), "lean": 0},
    "lean":     {"dx": -30, "handL": (-72, 140), "handR": (26, 152), "footL": (-30, 158), "footR": (24, 162), "lean": -3},
    "think":    {"dx": 0,   "handL": (-58, 150), "handR": (62, 34), "footL": (-26, 160), "footR": (26, 160), "lean": 0},
    "point_r":  {"dx": 26,  "handL": (-58, 150), "handR": (196, 18), "footL": (-26, 160), "footR": (26, 160), "lean": 2},
    "point_l":  {"dx": -26, "handL": (-196, 18), "handR": (58, 150), "footL": (-26, 160), "footR": (26, 160), "lean": -2},
    "hands_up": {"dx": 0,   "handL": (-104, -126), "handR": (104, -126), "footL": (-30, 160), "footR": (30, 160), "lean": 0},
    "walk_r":   {"dx": 80,  "handL": (-64, 138), "handR": (72, 132), "footL": (-45, 158), "footR": (48, 150), "lean": 2},
    "cheer":    {"dx": 0,   "handL": (-120, -148), "handR": (120, -148), "footL": (-30, 160), "footR": (30, 160), "lean": 0},
    "point_up": {"dx": 0,   "handL": (-58, 150), "handR": (56, -170), "footL": (-26, 160), "footR": (26, 160), "lean": 0},
    "wave":     {"dx": 24,  "handL": (-58, 150), "handR": (146, -74), "footL": (-26, 160), "footR": (26, 160), "lean": 2},
    "sit":      {"seat": True, "dx": 0,  "handL": (-70, 150), "handR": (70, 150), "footL": (-55, 185), "footR": (55, 185), "lean": 0},
    "sit_lean": {"seat": True, "dx": -20, "handL": (-85, 140), "handR": (30, 150), "footL": (-58, 180), "footR": (50, 188), "lean": -2},
    "sit_cheer":{"seat": True, "dx": 0,  "handL": (-110, -120), "handR": (110, -120), "footL": (-55, 185), "footR": (55, 185), "lean": 0},
}

SAMPLE_LINES = [
    ("lean", "", "You open the laptop, and instantly want to escape."),
    ("think", "clock", "That is not laziness. Your brain is dodging a bad feeling."),
    ("cheer", "check", "Make the first step small enough to refuse."),
]
if os.environ.get("SAMPLE"):
    LINES = SAMPLE_LINES

EXPR = {
    # mouth path, brow L, brow R, eye mode
    "neutral":   ("M518 968 q22 13 44 0", 0, 0, "dots"),
    "worried":   ("M518 976 q22 -12 44 0", -12, 12, "dots"),
    "determined":("M518 972 q22 6 44 0", 8, -8, "dots"),
    "happy":     ("M512 962 q28 22 56 0", -6, 6, "happy"),
    "surprised": ("M540 962 m-10 0 a10 10 0 1 0 20 0 a10 10 0 1 0 -20 0", 0, 0, "wide"),
    "angry":     ("M518 976 q22 -10 44 0", 14, -14, "angry"),
    "closed":    ("M518 970 q22 4 44 0", 0, 0, "closed"),
}
EYE = {
    "dots":    (1, 0, "", ""),
    "happy":   (0, 1, "M504 940 q12 14 24 0", "M552 940 q12 14 24 0"),
    "closed":  (0, 1, "M504 940 h24", "M552 940 h24"),
    "angry":   (0, 1, "M504 936 l24 10", "M552 946 l24 -10"),
    "wide":    (1, 0, "", ""),
}
POSE_FACE = {"sit": "neutral", "sit_lean": "worried", "sit_cheer": "happy",
             "think": "worried", "point_r": "determined", "point_l": "determined",
             "point_up": "determined", "cheer": "happy", "wave": "happy",
             "hands_up": "surprised", "walk_r": "neutral", "stand": "neutral",
             "lean": "neutral"}

PROP_POS = {"bulb": (790, 430), "phone": (800, 520), "clock": (210, 430),
            "check": (840, 430), "desk": (540, 1290)}

SCENE_TYPE = "abstract_stage"   # no room, no furniture set; flip to "room" when one exists
DEPTH_ACTIONS = {"sit", "sit_lean", "sit_cheer", "walk_r"}

SEAMS = ["cut", "slide", "wipe"]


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
    import math
    import re as _re
    clauses = _re.split(r"(?<=[.,;:!?])\s+", text.strip())
    chunks = []
    for clause in clauses:
        ws = clause.split()
        if len(ws) <= max_words:
            chunks.append(ws)
            continue
        parts = max(2, math.ceil(len(ws) / 4))
        size = math.ceil(len(ws) / parts)
        for i in range(0, len(ws), size):
            chunks.append(ws[i:i + size])
    # stopword fix: push a trailing stopword into the next chunk
    for i in range(len(chunks) - 1):
        while len(chunks[i]) > 2 and chunks[i][-1].lower().strip(".,;:!?") in STOP:
            chunks[i + 1].insert(0, chunks[i].pop())
    # singleton fix: merge tiny chunks with a neighbour when it fits
    merged = []
    for ws in chunks:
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


def ik2(S, H, L1, L2):
    """Two-bone IK: elbow on the circle intersection, bone lengths preserved."""
    import math
    dx, dy = H[0] - S[0], H[1] - S[1]
    d = math.hypot(dx, dy) or 1e-6
    d = max(abs(L1 - L2) + 1.0, min(d, L1 + L2 - 1.0))
    ux, uy = dx / d, dy / d
    a = (L1 * L1 - L2 * L2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, L1 * L1 - a * a))
    mx, my = S[0] + ux * a, S[1] + uy * a
    e1 = (mx - uy * h, my + ux * h)
    e2 = (mx + uy * h, my - ux * h)
    return e1 if abs(e1[0] - 540) >= abs(e2[0] - 540) else e2


def ik(S, H, bend):
    mx, my = (S[0] + H[0]) / 2, (S[1] + H[1]) / 2
    dx, dy = H[0] - S[0], H[1] - S[1]
    L = (dx * dx + dy * dy) ** 0.5 or 1
    return (mx - dy / L * bend, my + dx / L * bend)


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

    beats = [[m] for m in meta]  # one shot per line: 2-4 s cuts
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
        tl.append(f'  tl.to("#{cid} .holo", {{y:"-=26", rotation:2, duration:1.1, yoyo:true, repeat:{int(s_dur/1.1)+1}, stagger:0.22, ease:"sine.inOut"}}, {s_start});')

    rig = f'''  <div id="rig" class="clip" data-start="0" data-duration="{total}" data-track-index="1">
    <svg class="stage" viewBox="0 0 1080 1920" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <marker id="handDot" markerWidth="24" markerHeight="24" refX="12" refY="12" markerUnits="userSpaceOnUse">
          <circle cx="12" cy="12" r="10" fill="{INK}"/>
        </marker>
        <marker id="footDot" markerWidth="24" markerHeight="24" refX="12" refY="12" markerUnits="userSpaceOnUse">
          <circle cx="12" cy="12" r="10" fill="{INK}"/>
        </marker>
        <filter id="boil" x="-4%" y="-4%" width="108%" height="108%">
          <feTurbulence id="boilNoise" type="fractalNoise" baseFrequency="0.9" numOctaves="1" seed="2" result="n"/>
          <feDisplacementMap in="SourceGraphic" in2="n" scale="0.9"/>
        </filter>
      </defs>
      <ellipse id="shadow" cx="540" cy="1452" rx="150" ry="16" fill="rgba(20,24,32,0.10)"/>
      <g id="world">
        <g id="chair" opacity="0">
          <rect x="452" y="1192" width="176" height="18" rx="8" fill="#2456D8"/>
          <rect x="452" y="1002" width="16" height="176" rx="6" fill="#2456D8"/>
          <rect x="612" y="1186" width="14" height="150" fill="#1E3FA8"/>
          <rect x="470" y="1186" width="14" height="150" fill="#1E3FA8"/>
        </g>
        <g id="figScale" transform="translate(0,120) translate(540,1350) scale(1.75) translate(-540,-1350)">
        <g id="fig">
          <line id="ulegL" class="limb thick" x1="526" y1="1190" x2="508" y2="1300"/>
          <line id="flegL" class="limb thin" x1="508" y1="1300" x2="500" y2="1350" marker-end="url(#footDot)"/>
          <line id="ulegR" class="limb thick" x1="554" y1="1190" x2="572" y2="1300"/>
          <line id="flegR" class="limb thin" x1="572" y1="1300" x2="580" y2="1350" marker-end="url(#footDot)"/>
          <path id="hood" d="M448 1050 Q448 980 540 980 Q632 980 632 1050 Q540 1086 448 1050 Z" fill="#2456D8"/>
          <path id="shirt" d="M500 1014 q40 -14 80 0 q26 8 40 36 v108 q-80 24 -160 0 v-108 q14 -28 40 -36 z" fill="{BLUE}"/>
          <path d="M470 1032 Q540 1002 610 1032" fill="none" stroke="#EAF1FF" stroke-width="5" opacity="0.65"/>
          <line x1="518" y1="1050" x2="514" y2="1094" stroke="#EAF1FF" stroke-width="4" stroke-linecap="round"/>
          <line x1="562" y1="1050" x2="566" y2="1094" stroke="#EAF1FF" stroke-width="4" stroke-linecap="round"/>
          <circle cx="514" cy="1096" r="4" fill="#EAF1FF"/>
          <circle cx="566" cy="1096" r="4" fill="#EAF1FF"/>
          <line id="uarmL" class="limb thick" x1="470" y1="1032" x2="444" y2="1112"/>
          <line id="farmL" class="limb thin" x1="444" y1="1112" x2="412" y2="1182" marker-end="url(#handDot)"/>
          <line id="uarmR" class="limb thick" x1="610" y1="1032" x2="636" y2="1112"/>
          <line id="farmR" class="limb thin" x1="636" y1="1112" x2="668" y2="1182" marker-end="url(#handDot)"/>
          <line id="neck" x1="540" y1="1000" x2="540" y2="1024" stroke="{INK}" stroke-width="10" stroke-linecap="round"/>
          <circle id="head" cx="540" cy="930" r="74" fill="#FFFFFF" stroke="{INK}" stroke-width="8"/>
          <circle id="eyeL" cx="516" cy="940" r="7.5" fill="{INK}"/>
          <circle id="eyeR" cx="564" cy="940" r="7.5" fill="{INK}"/>
          <path id="eyeArcL" d="M504 940 q12 14 24 0" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round" opacity="0"/>
          <path id="eyeArcR" d="M552 940 q12 14 24 0" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round" opacity="0"/>
          <path id="eyeBigL" d="" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round" opacity="0"/>
          <path id="eyeBigR" d="" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round" opacity="0"/>
          <line id="browL" x1="502" y1="920" x2="528" y2="918" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>
          <line id="browR" x1="552" y1="918" x2="578" y2="920" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>
          <path id="mouth" d="M518 968 q22 13 44 0" fill="none" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>
          <g transform="rotate(-3 540 900)">
            <path id="beanie" d="M458 898 q0 -96 82 -96 q82 0 82 96 z" fill="{RED}"/>
            <rect x="450" y="886" width="180" height="20" rx="10" fill="#FF6B5E"/>
            <path d="M456 896 h168" stroke="#D8453A" stroke-width="3" stroke-dasharray="6 5" fill="none" opacity="0.8"/>
          </g>
        </g></g>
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
      </g>
    </svg>
  </div>'''
    for p in ("bulb", "phone", "clock", "desk", "check"):
        tl.append(f'  tl.set("#prop_{p}", {{opacity:0}}, 0);')

    tl.append(f'  tl.fromTo("#shirt", {{scaleY:1}}, {{scaleY:1.02, duration:1.5, yoyo:true, repeat:{int(total/1.5)+2}, svgOrigin:"540 1160", ease:"sine.inOut"}}, 0);')
    tl.append(f'  tl.to("#eyeL, #eyeR", {{scaleY:0.1, duration:0.06, yoyo:true, repeat:{int(total/4)+1}, repeatDelay:3.9, transformOrigin:"50% 50%"}}, 1.4);')
    tl.append(f'  tl.fromTo("#figScale", {{rotation:-0.6}}, {{rotation:0.6, duration:2.2, yoyo:true, repeat:{int(total/2.2)+2}, svgOrigin:"540 1350", ease:"sine.inOut"}}, 0);')
    tl.append(f'  tl.fromTo("#fig", {{y:0}}, {{y:-6, duration:1.15, yoyo:true, repeat:{int(total/1.15)+2}, ease:"sine.inOut"}}, 0);')
    tl.append(f'  tl.fromTo("#beanie", {{rotation:-1.4}}, {{rotation:1.4, duration:1.0, yoyo:true, repeat:{int(total/1.0)+2}, ease:"sine.inOut"}}, 0);')
    tl.append(f'  tl.fromTo("#world", {{scale:1.0}}, {{scale:1.06, duration:{total}, ease:"none"}}, 0);')
    tl.append(f'  tl.fromTo("#rig .stage", {{scale:1.0}}, {{scale:1.028, duration:2.0, yoyo:true, repeat:{int(total/2)+1}, transformOrigin:"50% 55%", ease:"sine.inOut"}}, 0);')
    n_boil = int(total * 3)
    for b in range(n_boil):
        tl.append(f'  tl.set("#boilNoise", {{attr:{{seed:{(b % 9) + 1}}}}}, {b / 3:.3f});')

    cap_items = []
    for i, line in enumerate(meta):
        st, dur, pose = line["start"], line["dur"], line["pose"]
        P = POSES[pose]
        tl.append(f'  tl.to("#fig", {{x:{P["dx"]}, rotation:{P["lean"]}, svgOrigin:"540 962", duration:0.3, ease:"power3.out"}}, {st});')
        face = POSE_FACE.get(pose, "neutral")
        m, bl, br, eye = EXPR[face]
        dots, arc, dl, dr = EYE[eye]
        tl.append(f'  tl.to("#mouth", {{attr:{{d:"{m}"}}, duration:0.18}}, {st});')
        tl.append(f'  tl.set("#eyeL, #eyeR", {{opacity:{dots}}}, {st});')
        tl.append(f'  tl.set("#eyeArcL, #eyeArcR", {{opacity:{arc}}}, {st});')
        if dl:
            tl.append(f'  tl.set("#eyeArcL", {{attr:{{d:"{dl}"}}}}, {st});')
            tl.append(f'  tl.set("#eyeArcR", {{attr:{{d:"{dr}"}}}}, {st});')
        tl.append(f'  tl.to("#browL", {{rotation:{bl}, svgOrigin:"515 920", duration:0.18}}, {st});')
        tl.append(f'  tl.to("#browR", {{rotation:{br}, svgOrigin:"565 920", duration:0.18}}, {st});')
        tl.append(f'  tl.to("#shadow", {{attr:{{cx:{540 + P["dx"]}, rx:{120 + abs(P["dx"]) * 0.2}}}, duration:0.3}}, {st});')
        for side, S, key, up, fore, hand, bend in (
                ("L", SH_L, "handL", "uarmL", "farmL", "handL", 20),
                ("R", SH_R, "handR", "uarmR", "farmR", "handR", -20)):
            dx, dy = P[key]
            HAND = (max(180, min(900, S[0] + dx)), max(260, min(1400, S[1] + dy)))
            E = ik2(S, HAND, 170, 160)
            tl.append(f'  tl.to("#{up}", {{attr:{{x1:{S[0]}, y1:{S[1]}, x2:{E[0]:.1f}, y2:{E[1]:.1f}}}, duration:0.45, ease:"power2.inOut"}}, {st});')
            tl.append(f'  tl.to("#{fore}", {{attr:{{x1:{E[0]:.1f}, y1:{E[1]:.1f}, x2:{HAND[0]}, y2:{HAND[1]}}}, duration:0.45, ease:"power2.inOut"}}, {st});')
        seat = P.get("seat", False)
        hip_y = 1205 if seat else 1190
        tl.append(f'  tl.to("#figScale", {{y:{15 if seat else 0}, duration:0.35, ease:"power2.out"}}, {st});')
        tl.append(f'  tl.set("#chair", {{opacity:{1 if seat else 0}}}, {st});')
        for side, key, up, fore, foot, bend in (("L", "footL", "ulegL", "flegL", "footL", 0),
                                                ("R", "footR", "ulegR", "flegR", "footR", 0)):
            dx, dy = P[key]
            H0 = HIP_L if side == "L" else HIP_R
            F = (H0[0] + dx, hip_y + dy)
            K = ik2((H0[0], hip_y), F, 190, 190)
            tl.append(f'  tl.to("#{up}", {{attr:{{x1:{H0[0]}, y1:{hip_y}, x2:{K[0]:.1f}, y2:{K[1]:.1f}}}, duration:0.45, ease:"power2.inOut"}}, {st});')
            tl.append(f'  tl.to("#{fore}", {{attr:{{x1:{K[0]:.1f}, y1:{K[1]:.1f}, x2:{F[0]}, y2:{F[1]}}}, duration:0.45, ease:"power2.inOut"}}, {st});')
        tl.append(f'  tl.fromTo("#shirt", {{scaleY:1}}, {{scaleY:0.96, duration:0.12, yoyo:true, repeat:1, svgOrigin:"540 1160"}}, {st + 0.04});')
        if pose == "walk_r":
            tl.append(f'  tl.fromTo("#fig", {{x:-160}}, {{x:{P["dx"]}, duration:0.7, ease:"power2.out"}}, {st});')
        mid = st + dur * 0.45
        tl.append(f'  tl.to("#fig", {{y:-16, duration:0.2, yoyo:true, repeat:1, ease:"power2.out"}}, {mid});')
        tl.append(f'  tl.to("#farmR", {{attr:{{y2:"-=22"}}, duration:0.24, yoyo:true, repeat:1, ease:"power2.inOut"}}, {mid});')
        tl.append(f'  tl.to("#shirt", {{rotation:{P["lean"] + (2 if P["lean"] >= 0 else -2)}, duration:0.3, yoyo:true, repeat:1, svgOrigin:"540 1160"}}, {mid});')
        tl.append(f'  tl.fromTo("#rig", {{y:0}}, {{y:-9, duration:0.22, yoyo:true, repeat:1, ease:"power2.out"}}, {st + 0.15});')
        if True:
            mid2 = st + dur * 0.76
            tl.append(f'  tl.to("#farmL", {{attr:{{y2:"-=24"}}, duration:0.2, yoyo:true, repeat:1, ease:"power2.inOut"}}, {mid2});')
            tl.append(f'  tl.to("#figScale", {{y:"-=8", duration:0.2, yoyo:true, repeat:1, ease:"power2.out"}}, {mid2});')
        if line["prop"]:
            pr = line["prop"]
            tl.append(f'  tl.set("#prop_{pr}", {{opacity:1, scale:0.8}}, {st + 0.22});')
            tl.append(f'  tl.set("#prop_{pr} .draw", {{strokeDashoffset:260}}, {st + 0.2});')
            tl.append(f'  tl.to("#prop_{pr}", {{scale:1, opacity:1, duration:0.22, ease:"back.out(2.4)"}}, {st + 0.22});')
            tl.append(f'  tl.to("#prop_{pr} .draw", {{strokeDashoffset:0, duration:0.45, ease:"power2.out"}}, {st + 0.26});')
            tl.append(f'  tl.to("#prop_{pr}", {{opacity:0, duration:0.16}}, {st + dur - 0.2});')
            audio_clips.append(f'  <audio id="sfx{i}" class="clip" data-start="{round(st+0.22,3)}" data-duration="0.4" data-track-index="4" data-volume="0.32" src="assets/sfx/{"check" if pr=="check" else "pop"}.wav"></audio>')
        audio_clips.append(f'  <audio id="a{i}" class="clip" data-start="{st}" data-duration="{dur}" data-track-index="3" data-volume="1" src="assets/v{i}.wav"></audio>')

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

    # pre-render layout solver: props must not sit on the head or the caption band
    head_c = (540, 652)
    head_r = 150
    problems = []
    for pname, (x, y) in PROP_POS.items():
        if y > 1480:
            problems.append(f"{pname} in caption band")
        if pname != "desk" and ((x - head_c[0]) ** 2 + (y - head_c[1]) ** 2) ** 0.5 < head_r + 60:
            problems.append(f"{pname} overlaps the head")
    if problems:
        raise SystemExit("layout preflight failed: " + "; ".join(problems))
    print("layout preflight: PASS (props clear of head and caption band)")

    html = f'''<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  html,body {{ width:{W}px; height:{H}px; overflow:hidden; background:{BG};
    font-family:"Montserrat","DejaVu Sans",sans-serif; }}
  .clip {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; overflow:hidden; }}
  .capclip {{ display:flex; flex-wrap:wrap; align-items:flex-end; align-content:flex-end; justify-content:center;
    left:120px; right:auto; width:840px; padding:0 0 330px; white-space:normal; }}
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
  .thick {{ stroke-width:12; }}
  .thin {{ stroke-width:12; }}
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


if __name__ == "__main__":
    sys.exit(main())
