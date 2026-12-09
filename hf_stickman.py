#!/usr/bin/env python3
"""hf_stickman.py — chalkboard stickman explainer (B1-style scene quality).

What this fixes versus the first version:
  * layered scene: wall, window, clock, desk, chair, rug, dust, floor shadow
  * character stands on the floor with a contact shadow; desk scenes are seated
  * eyes, brows and mouth change per pose; hands touch props
  * single-line captions (3-word cues), semantic order
  * per-beat camera push and parallax; clock hands and dust keep the frame alive

usage: hf_stickman.py <out-name> [voice]
"""
import json
import os
import shutil
import subprocess
import sys

STUDIO = os.path.expanduser("~/video-studio")
OUT = f"{STUDIO}/out"
BUILD = f"{STUDIO}/build"
W, H = 1080, 1920
SCAFFOLD = "/tmp/opencode/hf-demo"
SFX = f"{STUDIO}/assets/sfx"

try:
    _STYLE = json.load(open(f"{STUDIO}/style.json"))
except Exception:
    _STYLE = {}
PAL = _STYLE.get("palette", {})
STICK = _STYLE.get("styles", {}).get("chalk", {})
GROUND = STICK.get("ground", "#1B2620")
INK = STICK.get("ink", "#F3EFE4")
ACCENT = STICK.get("accent", "#F2C14E")

# (pose, seated, prop, text)
LINES = [
    ("sit_desk", True, "laptop", "You sit down to work, and instantly want to do anything else."),
    ("shrug_sit", True, "", "That is not laziness. Your brain is avoiding a bad feeling."),
    ("think", False, "clock", "The task feels big, vague, or boring, so it reads as a threat."),
    ("phone", False, "phone", "Your brain answers with a tiny escape: check the phone."),
    ("fall", False, "phone", "The escape gives relief now, and it costs you later."),
    ("walk", False, "", "Repeat it a few times, and the habit gets stronger."),
    ("point", False, "", "The fix is not more willpower. It is a smaller first step."),
    ("write", True, "laptop", "Open the file. Write one bad sentence."),
    ("celebrate_sit", True, "check", "Make the start so easy that refusing it feels silly."),
    ("sit_desk", True, "laptop", "Five minutes in, the brain stops resisting."),
    ("point_up", False, "bulb", "Motivation does not come before action. It arrives after."),
    ("wave", False, "", "So stop waiting to feel ready. Start badly, right now."),
    ("idle", False, "", "You do not need to finish the whole thing today."),
    ("point_up", False, "bulb", "You only need to start it once, badly."),
    ("think", False, "", "Two minutes of bad work beats another day of planning."),
    ("point", False, "", "Close the tab, open the file, and go."),
    ("wave", False, "", "Follow for one idea a day."),
]

# limb endpoints: (dx, dy). seat=True means hips at SEAT_HIP.
POSES = {
    "idle":         {"seat": False, "armL": (-40, 210), "armR": (40, 210), "legL": (-52, 300), "legR": (52, 300)},
    "sit_desk":     {"seat": True,  "armL": (-95, 150), "armR": (110, 140), "legL": (-60, 210), "legR": (60, 210)},
    "shrug_sit":    {"seat": True,  "armL": (-150, 60), "armR": (150, 60),  "legL": (-60, 210), "legR": (60, 210)},
    "think":        {"seat": False, "armL": (-40, 210), "armR": (18, -34),  "legL": (-52, 300), "legR": (52, 300)},
    "phone":        {"seat": False, "armL": (-40, 210), "armR": (58, 30),   "legL": (-52, 300), "legR": (52, 300)},
    "fall":         {"seat": False, "armL": (-100, -120), "armR": (100, -120), "legL": (-34, 300), "legR": (70, 285)},
    "walk":         {"seat": False, "armL": (-66, 200), "armR": (66, 200),  "legL": (-84, 292), "legR": (88, 288)},
    "point":        {"seat": False, "armL": (-40, 210), "armR": (182, 50),  "legL": (-52, 300), "legR": (52, 300)},
    "write":        {"seat": True,  "armL": (-95, 150), "armR": (120, 170), "legL": (-60, 210), "legR": (60, 210)},
    "celebrate_sit": {"seat": True, "armL": (-140, -110), "armR": (140, -110), "legL": (-60, 210), "legR": (60, 210)},
    "point_up":     {"seat": False, "armL": (-40, 210), "armR": (66, -190), "legL": (-52, 300), "legR": (52, 300)},
    "wave":         {"seat": False, "armL": (-40, 210), "armR": (154, -70), "legL": (-52, 300), "legR": (52, 300)},
}
SHOULDER = (540, 742)
STAND_HIP = (540, 962)
SEAT_HIP = (540, 1002)
FLOOR = 1262

EXPR = {
    "idle":         ("M516 654 q24 14 48 0", 0, 0),
    "sit_desk":     ("M518 656 q22 8 44 0", 0, 0),
    "shrug_sit":    ("M516 660 q24 -16 48 0", -8, 0),
    "think":        ("M520 660 q20 6 40 -2", 6, 0),
    "phone":        ("M518 656 q22 10 44 0", 0, 6),
    "fall":         ("M514 664 q26 -20 52 0", -12, 0),
    "walk":         ("M518 656 q22 8 44 0", 0, 0),
    "point":        ("M516 654 q24 14 48 0", 0, 0),
    "write":        ("M518 660 q22 4 44 0", 10, 0),
    "celebrate_sit": ("M510 646 q30 26 60 0", -14, 0),
    "point_up":     ("M516 650 q24 18 48 0", 0, 0),
    "wave":         ("M512 652 q28 20 56 0", 0, 0),
}

PROP_SVG = {
    "phone":   '<rect x="-26" y="-46" width="52" height="92" rx="8"/>',
    "clock":   '<circle cx="0" cy="0" r="42"/><line x1="0" y1="0" x2="0" y2="-28"/><line x1="0" y1="0" x2="20" y2="10"/>',
    "laptop":  '<rect x="-120" y="-6" width="240" height="14" rx="4"/><rect x="-104" y="-92" width="208" height="86" rx="6"/>',
    "check":   '<circle cx="0" cy="0" r="40"/><path d="M-16 2 L-4 14 L18 -14" fill="none"/>',
    "bulb":    '<circle cx="0" cy="-34" r="35"/><rect x="-12" y="2" width="24" height="22" rx="4"/>',
}

SEAMS = ["blur", "slide", "invert", "zoom"]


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


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "stickman-procrastination"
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
    for i, (pose, seated, prop, text) in enumerate(LINES):
        wav = f"{assets}/v{i}.wav"
        d = mv.tts(text, wav, voice, 0.98)
        dur = round(d + 0.26, 3)
        meta.append({"pose": pose, "seated": seated, "prop": prop, "text": text,
                     "start": round(t, 3), "dur": dur})
        t += dur
    total = round(t + 3.0, 3)

    beats = [[m] for m in meta]  # one shot per line: 2-4 s cuts
    bg_clips, cap_clips, audio_clips, tl = [], [], [], []

    for b, beat in enumerate(beats):
        s_start = beat[0]["start"]
        end_ref = total if b == len(beats) - 1 else beat[-1]["start"] + beat[-1]["dur"]
        s_dur = round(end_ref - s_start, 3)
        key = SEAMS[b % len(SEAMS)]
        cid = f"bg{b}"
        bg_clips.append(f'''  <div id="{cid}" class="clip" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
    <div class="inner">{scene_svg(b)}</div>
  </div>''')
        if key == "slide":
            tl.append(f'  tl.fromTo("#{cid} .inner", {{xPercent:100}}, {{xPercent:0, duration:0.4, ease:"expo.out"}}, {s_start});')
        elif key == "blur":
            tl.append(f'  tl.fromTo("#{cid} .inner", {{filter:"blur(20px)", scale:1.12}}, {{filter:"blur(0px)", scale:1, duration:0.42, ease:"expo.out"}}, {s_start});')
        elif key == "invert":
            tl.append(f'  tl.fromTo("#{cid} .inner", {{opacity:0, filter:"brightness(2.2)"}}, {{opacity:1, filter:"brightness(1)", duration:0.42, ease:"expo.out"}}, {s_start});')
        else:
            tl.append(f'  tl.fromTo("#{cid} .inner", {{scale:0.6, opacity:0}}, {{scale:1, opacity:1, duration:0.42, ease:"expo.out"}}, {s_start});')
        tl.append(f'  tl.fromTo("#{cid} .dust", {{xPercent:-6, yPercent:-4}}, {{xPercent:6, yPercent:5, duration:{s_dur}, ease:"none"}}, {s_start});')
        tl.append(f'  tl.to("#{cid} .hand", {{rotation:360, duration:12, repeat:-1, ease:"none", svgOrigin:"250 330"}}, {s_start});')
        tl.append(f'  tl.to("#{cid} .dust circle", {{y:"+=22", x:"+=10", duration:1.6, yoyo:true, repeat:-1, stagger:0.22, ease:"sine.inOut"}}, {s_start});')
        tl.append(f'  tl.fromTo("#{cid} .inner", {{scale:1.0}}, {{scale:1.06, duration:{s_dur}, ease:"none"}}, {s_start});')
        tl.append(f'  tl.fromTo("#{cid} .moon", {{opacity:0.6}}, {{opacity:1, duration:2.2, yoyo:true, repeat:-1, ease:"sine.inOut"}}, {s_start});')

    # world: floor shadow, rig, front desk layer
    rig_clip = f'''  <div id="rig" class="clip" data-start="0" data-duration="{total}" data-track-index="1">
    <svg class="stage" viewBox="0 0 1080 1920" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <filter id="chalk" x="-6%" y="-6%" width="112%" height="112%">
          <feTurbulence type="fractalNoise" baseFrequency="0.034" numOctaves="2" seed="7" result="n"/>
          <feDisplacementMap in="SourceGraphic" in2="n" scale="5.5"/>
        </filter>
        <filter id="soft"><feGaussianBlur stdDeviation="9"/></filter>
      </defs>
      <g id="world">
        <ellipse id="shadow" cx="540" cy="{FLOOR + 6}" rx="120" ry="16" fill="rgba(0,0,0,0.35)" filter="url(#soft)"/>
        <g id="rigwrap" filter="url(#chalk)">
          <line id="legL" class="limb" x1="540" y1="962" x2="488" y2="1262"/>
          <line id="legR" class="limb" x1="540" y1="962" x2="592" y2="1262"/>
          <line id="torso" class="limb" x1="540" y1="712" x2="540" y2="962"/>
          <line id="armL" class="limb" x1="540" y1="742" x2="500" y2="952"/>
          <line id="armR" class="limb" x1="540" y1="742" x2="580" y2="952"/>
          <circle id="head" class="head" cx="540" cy="644" r="64"/>
          <g id="face" filter="url(#chalk)">
            <ellipse cx="520" cy="632" rx="5.5" ry="10" fill="var(--ink)"/>
            <ellipse cx="560" cy="632" rx="5.5" ry="10" fill="var(--ink)"/>
            <line id="browL" x1="505" y1="610" x2="532" y2="612" class="brow"/>
            <line id="browR" x1="548" y1="612" x2="575" y2="610" class="brow"/>
            <path id="mouth" d="M516 654 q24 14 48 0" class="mouth"/>
            <path d="M528 574 q12 -18 26 0" class="hair"/>
            <path d="M556 572 q12 -16 24 2" class="hair"/>
          </g>
        </g>
        <g id="front" filter="url(#chalk)">
          <rect id="desk" class="prop" x="150" y="1120" width="780" height="22" rx="8"/>
          <rect id="apron" x="150" y="1142" width="780" height="58" fill="rgba(20,28,24,0.92)" stroke="{INK}" stroke-width="3"/>
          <rect id="desklegL" class="prop" x="210" y="1142" width="18" height="180"/>
          <rect id="desklegR" class="prop" x="852" y="1142" width="18" height="180"/>
          <rect id="laptopbase" class="prop" x="380" y="1108" width="220" height="14" rx="4"/>
          <rect id="laptopscreen" class="prop" x="392" y="1000" width="196" height="108" rx="6"/>
        </g>
        {''.join(f'<g id="prop_{p}" class="prop">{svg}</g>' for p, svg in PROP_SVG.items())}
      </g>
    </svg>
  </div>'''
    for p in PROP_SVG:
        tl.append(f'  tl.set("#prop_{p}", {{opacity:0}}, 0);')

    # camera push per beat + dust breathing on the world
    tl.append(f'  tl.fromTo("#world", {{scale:1.0}}, {{scale:1.10, duration:{total}, ease:"none"}}, 0);')
    tl.append(f'  tl.fromTo("#rigwrap", {{rotation:-0.9, y:3}}, {{rotation:0.9, y:-3, duration:1.4, yoyo:true, repeat:-1, ease:"sine.inOut"}}, 0);')
    tl.append(f'  tl.to("#face ellipse", {{scaleY:0.15, duration:0.07, yoyo:true, repeat:-1, repeatDelay:3.1, transformOrigin:"50% 50%"}}, 1.2);')

    cap_items = []
    for i, line in enumerate(meta):
        st, dur, pose = line["start"], line["dur"], line["pose"]
        P = POSES[pose]
        seat = P["seat"]
        hip = SEAT_HIP if seat else STAND_HIP
        tl.append(f'  tl.to("#world", {{y:{8 if seat else 0}, duration:0.35, ease:"power2.out"}}, {st});')
        for j, (dx, dy) in (("armL", P["armL"]), ("armR", P["armR"]),
                            ("legL", P["legL"]), ("legR", P["legR"])):
            jx, jy = SHOULDER if j.startswith("arm") else hip
            tl.append(f'  tl.to("#{j}", {{attr:{{x1:{jx}, y1:{jy}, x2:{jx + dx}, y2:{jy + dy}}}, duration:0.34, ease:"back.out(1.4)"}}, {st});')
        mouth, bl, br = EXPR[pose]
        tl.append(f'  tl.to("#mouth", {{attr:{{d:"{mouth}"}}, duration:0.2}}, {st});')
        tl.append(f'  tl.to("#browL", {{rotation:{bl}, svgOrigin:"520 610", duration:0.2}}, {st});')
        tl.append(f'  tl.to("#browR", {{rotation:{br}, svgOrigin:"560 610", duration:0.2}}, {st});')
        tl.append(f'  tl.to("#shadow", {{attr:{{rx:{130 if not seat else 150}, ry:{18 if not seat else 14}}}, duration:0.3}}, {st});')
        # desk scene furniture
        show_desk = seat
        tl.append(f'  tl.to("#desk, #apron, #desklegL, #desklegR, #laptopbase, #laptopscreen", {{opacity:{1 if show_desk else 0}, duration:0.25}}, {st});')
        if pose == "walk":
            for j, dx, dy in (("armL", -80, 190), ("armR", 80, 190)):
                jx, jy = SHOULDER
                tl.append(f'  tl.to("#{j}", {{attr:{{x2:{jx+dx}, y2:{jy+dy}}}, duration:0.4, yoyo:true, repeat:2, ease:"sine.inOut"}}, {st + 0.42});')
        if line["prop"]:
            pr = line["prop"]
            hx, hy = SHOULDER[0] + P["armR"][0], SHOULDER[1] + P["armR"][1]
            pos = {"phone": (hx + 4, hy - 30), "check": (hx, hy - 8), "bulb": (hx, hy - 74),
                   "clock": (760, 330), "laptop": (490, 1040)}.get(pr, (760, 700))
            tl.append(f'  tl.set("#prop_{pr}", {{opacity:1, x:{pos[0]}, y:{pos[1]}}}, {st + 0.34});')
            tl.append(f'  tl.fromTo("#prop_{pr}", {{scale:0.5}}, {{scale:1, duration:0.24, ease:"back.out(2)"}}, {st + 0.34});')
            if pr != "laptop":
                tl.append(f'  tl.to("#prop_{pr}", {{opacity:0, duration:0.18}}, {st + dur - 0.22});')
            audio_clips.append(f'  <audio id="sfx{i}" class="clip" data-start="{round(st+0.34,3)}" data-duration="0.5" data-track-index="4" data-volume="0.35" src="assets/sfx/{"check" if pr=="check" else "click"}.wav"></audio>')
        audio_clips.append(f'  <audio id="a{i}" class="clip" data-start="{st}" data-duration="{dur}" data-track-index="3" data-volume="1" src="assets/v{i}.wav"></audio>')

        wt = word_times(line["text"], st, dur)
        for k, grp in enumerate(chunks(wt, 3)):
            c_start = round(grp[0][1], 3)
            c_end = round(grp[-1][2] + 0.1, 3)
            cid = f"c{i}_{k}"
            spans = "".join(f'<span class="cw">{w}</span>' for w, _, _ in grp)
            cap_items.append([c_start, c_end, cid, spans])

    end_start = round(total - 2.8, 3)
    cap_clips.append(f'''  <div id="endcard" class="clip endcard" data-start="{end_start}" data-duration="2.8" data-track-index="5">
    <div class="endinner"><span class="dotmark"></span><span class="endline">ONE IDEA A DAY</span></div>
    <div class="rule"></div>
    <div class="cardglow"></div>
  </div>''')
    tl.append(f'  tl.fromTo("#endcard", {{opacity:0}}, {{opacity:1, duration:0.4, ease:"power2.out"}}, {end_start});')
    tl.append(f'  tl.fromTo("#endcard .dotmark", {{scale:0, rotation:-90}}, {{scale:1, rotation:0, duration:0.5, ease:"back.out(2.2)"}}, {end_start + 0.15});')
    tl.append(f'  tl.to("#endcard .dotmark", {{scale:1.18, duration:0.75, yoyo:true, repeat:-1, ease:"sine.inOut"}}, {end_start + 0.7});')
    tl.append(f'  tl.fromTo("#endcard .rule", {{scaleX:0}}, {{scaleX:1, duration:0.7, ease:"power2.out"}}, {end_start + 0.45});')
    tl.append(f'  tl.to("#endcard .endinner", {{y:-12, duration:1.1, yoyo:true, repeat:-1, ease:"sine.inOut"}}, {end_start + 0.6});')
    tl.append(f'  tl.to("#rig", {{opacity:0, duration:0.35}}, {end_start});')
    tl.append(f'  tl.fromTo("#endcard .cardglow", {{xPercent:-55, yPercent:6}}, {{xPercent:45, yPercent:-6, duration:2.8, ease:"none"}}, {end_start});')
    tl.append(f'  tl.to("#endcard .endinner", {{y:-26, duration:1.1, yoyo:true, repeat:-1, ease:"sine.inOut"}}, {end_start + 0.6});')

    cap_items.sort(key=lambda x: x[0])
    for a, b in zip(cap_items, cap_items[1:]):
        a[1] = min(a[1], round(b[0] - 0.03, 3))
    if cap_items:
        cap_items[-1][1] = min(cap_items[-1][1], round(end_start - 0.06, 3))
    for c_start, c_end, cid, spans in cap_items:
        c_dur = max(0.22, round(c_end - c_start, 3))
        cap_clips.append(f'''  <div id="{cid}" class="clip capclip" data-start="{c_start}" data-duration="{c_dur}" data-track-index="2">{spans}</div>''')
        tl.append(f'  tl.fromTo("#{cid}", {{scale:1}}, {{scale:1.03, duration:{c_dur}, ease:"none"}}, {c_start});')
        tl.append(f'  tl.fromTo("#{cid} .cw", {{y:22, opacity:0}}, {{y:0, opacity:1, duration:0.14, stagger:0.02, ease:"power2.out"}}, {c_start + 0.01});')
        tl.append(f'  tl.to("#{cid} .cw", {{y:-18, opacity:0, duration:0.12, stagger:0.015}}, {max(c_start + 0.05, round(c_start + c_dur - 0.12, 3))});')

    html = f'''<!doctype html>
<html lang="en"><head><meta charset="UTF-8" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
  :root {{ --ground:{GROUND}; --ink:{INK}; --accent:{ACCENT}; }}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  html,body {{ width:{W}px; height:{H}px; overflow:hidden; background:var(--ground);
    font-family:"Montserrat","DejaVu Sans",sans-serif; }}
  .clip {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; overflow:hidden; }}
  .capclip {{ display:flex; align-items:flex-end; justify-content:center;
    padding:0 48px 330px; white-space:nowrap; }}
  .inner {{ position:absolute; inset:0; overflow:hidden;
    background:
      radial-gradient(90% 60% at 30% 20%, rgba(255,255,255,0.05), transparent 60%),
      repeating-linear-gradient(115deg, rgba(255,255,255,0.012) 0 2px, transparent 2px 7px),
      radial-gradient(120% 90% at 50% 10%, #26332B 0%, var(--ground) 70%); }}
  .wallgrid {{ stroke:rgba(243,239,228,0.10); stroke-width:1; }}
  .sketch {{ stroke:var(--ink); fill:none; stroke-width:6; stroke-linecap:round; stroke-linejoin:round; }}
  .faint {{ stroke:rgba(243,239,228,0.34); fill:none; stroke-width:4; }}
  .prop {{ stroke:var(--ink); fill:none; stroke-width:8; stroke-linecap:round; stroke-linejoin:round; }}
  .stage {{ position:absolute; inset:0; width:{W}px; height:{H}px; }}
  #world {{ transform-origin:540px 1100px; }}
  .head {{ fill:none; stroke:var(--ink); stroke-width:9; }}
  .limb {{ stroke:var(--ink); stroke-width:9; stroke-linecap:round; fill:none; }}
  .brow {{ stroke:var(--ink); stroke-width:7; stroke-linecap:round; }}
  .mouth {{ stroke:var(--ink); stroke-width:6; fill:none; stroke-linecap:round; }}
  .hair {{ stroke:var(--ink); stroke-width:6; fill:none; stroke-linecap:round; }}
  .endcard {{ background:rgba(16,24,19,0.82); display:flex; align-items:center; justify-content:center; }}
  .endinner {{ display:flex; align-items:center; gap:26px; }}
  .dotmark {{ width:34px; height:34px; border-radius:50%; background:var(--accent);
    box-shadow:0 0 28px rgba(242,193,78,0.7); }}
  .endline {{ color:var(--ink); font-size:52px; font-weight:800; letter-spacing:0.12em; }}
  .cardglow {{ position:absolute; width:900px; height:900px; border-radius:50%;
    left:90px; top:520px; background:radial-gradient(circle, rgba(242,193,78,0.22), rgba(242,193,78,0) 60%); }}
  .rule {{ position:absolute; left:50%; width:420px; margin-left:-210px; top:60%; height:4px;
    background:var(--accent); transform-origin:left center; }}
  .cw {{ display:inline-block; margin:0 6px; color:var(--ink); font-size:56px;
    line-height:1.1; font-weight:700; background:rgba(10,16,13,0.55);
    padding:2px 12px; border-radius:6px; }}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="{W}" data-height="{H}">
{chr(10).join(bg_clips)}
{rig_clip}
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
    print(f"project {proj} ({len(LINES)} lines, {total:.1f}s)")

    r = subprocess.run(["npx", "hyperframes", "check", "--json"], cwd=proj, capture_output=True, text=True)
    if r.returncode != 0:
        print((r.stdout or r.stderr)[-1500:])
        return 1
    r = subprocess.run(["npx", "hyperframes", "render"], cwd=proj, capture_output=True, text=True)
    print((r.stdout or "")[-160:])
    if r.returncode != 0:
        return 1
    renders = sorted(os.listdir(f"{proj}/renders"), key=lambda f: os.path.getmtime(f"{proj}/renders/{f}"))
    dst = f"{OUT}/{name}.mp4"
    shutil.copy(f"{proj}/renders/{renders[-1]}", dst)
    print("rendered:", dst, round(os.path.getsize(dst) / 1e6, 1), "MB")
    return 0


def scene_svg(b):
    """Layered chalkboard room: wall grid, window with moon, clock, shelf."""
    return f'''
      <svg class="stage" viewBox="0 0 1080 1920" xmlns="http://www.w3.org/2000/svg">
        <defs><filter id="chalkS" x="-3%" y="-3%" width="106%" height="106%">
          <feTurbulence type="fractalNoise" baseFrequency="0.05" numOctaves="2" seed="11" result="n"/>
          <feDisplacementMap in="SourceGraphic" in2="n" scale="2.2"/>
        </filter></defs>
        <g filter="url(#chalkS)">
        <g class="wallgrid">
          {''.join(f'<line x1="{x}" y1="120" x2="{x}" y2="1080"/>' for x in range(60, 1080, 120))}
          {''.join(f'<line x1="60" y1="{y}" x2="1020" y2="{y}"/>' for y in range(120, 1080, 120))}
        </g>
        <rect class="window" x="790" y="240" width="190" height="250" rx="10" fill="none" stroke="{INK}" stroke-width="8"/>
        <line x1="885" y1="240" x2="885" y2="490" stroke="{INK}" stroke-width="6"/>
        <line x1="790" y1="365" x2="980" y2="365" stroke="{INK}" stroke-width="6"/>
        <circle class="moon" cx="930" cy="300" r="26" fill="{ACCENT}" opacity="0.9"/>
        <circle class="moon" cx="838" cy="430" r="6" fill="{INK}" opacity="0.5"/>
        <circle class="clockface" cx="250" cy="330" r="62" fill="none" stroke="{INK}" stroke-width="8"/>
        <line class="hand" x1="250" y1="330" x2="250" y2="292" stroke="{INK}" stroke-width="6"/>
        <line class="hand" x1="250" y1="330" x2="280" y2="348" stroke="{INK}" stroke-width="5"/>
        <line x1="120" y1="1080" x2="1020" y2="1080" stroke="{INK}" stroke-width="9"/>
        <ellipse cx="540" cy="1128" rx="330" ry="34" fill="none" stroke="rgba(243,239,228,0.18)" stroke-width="5"/>
        <g class="dust">
          <circle cx="180" cy="520" r="4" fill="{INK}" opacity="0.35"/>
          <circle cx="680" cy="430" r="3" fill="{INK}" opacity="0.28"/>
          <circle cx="420" cy="300" r="5" fill="{INK}" opacity="0.22"/>
          <circle cx="860" cy="700" r="4" fill="{INK}" opacity="0.3"/>
          <circle cx="300" cy="760" r="3" fill="{INK}" opacity="0.26"/>
          <circle cx="600" cy="840" r="4" fill="{INK}" opacity="0.2"/>
        </g>
        </g>
      </svg>'''


if __name__ == "__main__":
    sys.exit(main())
