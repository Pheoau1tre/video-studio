#!/usr/bin/env python3
"""hf_reel_ig.py — dialogue reel: scene beats, alternating seams, chunk captions, SFX.

Fixes over v1:
  * A scene is a beat, not a speaker turn: consecutive lines share one scene.
  * Transition ledger: no two consecutive seams use the same technique.
  * Captions are 3-5 word chunks that enter and leave on their own beat.
  * Every visible object event carries a sound (pop, click, check, whoosh).
"""
import json
import os
import shutil
import subprocess
import sys

STUDIO = os.path.expanduser("~/video-studio")
try:
    _STYLE = json.load(open(f"{STUDIO}/style.json"))
except Exception:
    _STYLE = {"palette": {}, "fonts": {}}
PAL = _STYLE.get("palette", {})
OUT = f"{STUDIO}/out"
W, H = 1080, 1920
SCAFFOLD = "/tmp/opencode/hf-demo"
SFX = f"{STUDIO}/assets/sfx"

# scene templates cycle per beat; index -> (markup, light?)
CHIP = '''
      <div class="chip">
        <div class="pin p1"></div><div class="pin p2"></div><div class="pin p3"></div>
        <div class="pin p4"></div><div class="pin p5"></div><div class="pin p6"></div>
        <div class="pin p7"></div><div class="pin p8"></div><div class="pin p9"></div>
        <div class="pin p10"></div><div class="pin p11"></div><div class="pin p12"></div>
        <div class="ring r1"></div><div class="ring r2"></div><div class="ring r3"></div>
        <div class="core"></div>
        <div class="tag">LOCAL MODEL</div>
      </div>'''

GRID = '''
      <div class="tiles">
        <div class="tile">RESEARCH</div><div class="tile">CODE</div><div class="tile">BROWSER</div>
        <div class="tile">DESIGN</div><div class="tile">LEAD</div><div class="tile">DATA</div>
        <div class="tile">WRITER</div><div class="tile">QA</div><div class="tile">DEPLOY</div>
      </div>'''

UI = '''
      <div class="win">
        <div class="dots"><i></i><i></i><i></i></div>
        <div class="prompt">What can I do for you?</div>
        <div class="sub">Ask your local agent anything…</div>
        <div class="chips">
          <span>GENERAL</span><span>APPS</span><span>SLIDES</span><span>RESEARCH</span><span class="hot">LOCAL MODELS</span>
        </div>
        <div class="cursor"></div>
        <div class="badge">&#10003;</div>
      </div>'''

SCENES = [(CHIP, False), (GRID, False), (UI, True), (CHIP, False), (GRID, False), (UI, True)]
# seam techniques, cycled by ledger so neighbours always differ
SEAMS = ["blur", "slide", "invert", "zoom"]
SEAM_KEYS = {
    "blur": ('{filter:"blur(18px)", scale:1.15}', '{filter:"blur(0px)", scale:1}',
             '{filter:"blur(16px)", scale:0.92}'),
    "slide": ('{xPercent:100}', '{xPercent:0}', '{xPercent:-100}'),
    "invert": ('{opacity:0, filter:"brightness(2.2)"}', '{opacity:1, filter:"brightness(1)"}',
               '{opacity:0, filter:"brightness(0.35)"}'),
    "zoom": ('{scale:0.55, opacity:0}', '{scale:1, opacity:1}', '{scale:1.55, opacity:0}'),
}


def tts(text, path, voice, speed=1.12):
    import soundfile as sf
    sys.path.insert(0, STUDIO)
    from kokoro_onnx import Kokoro
    k = Kokoro(f"{STUDIO}/models/kokoro-v1.0.onnx", f"{STUDIO}/models/voices-v1.0.bin")
    s, sr = k.create(text, voice=voice, speed=speed, lang="en-us")
    sf.write(path, s, sr)
    return len(s) / sr


def word_times(text, start, dur):
    words = text.split()
    total = sum(len(w) + 1 for w in words) or 1
    out, acc = [], 0.0
    for w in words:
        s = start + dur * acc / total
        acc += len(w) + 1
        out.append((w, s, start + dur * acc / total))
    return out


def chunks(times, size=4):
    return [times[i:i + size] for i in range(0, len(times), size)]


def main():
    src, name = sys.argv[1], sys.argv[2]
    script = json.load(open(src))
    lines = [l for l in script["lines"]
             if l.get("text") and l.get("speaker") in ("A", "B")]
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

    # ---- voice, first, so every picture sits on a word ---------------------
    t, meta = 0.0, []
    for i, line in enumerate(lines):
        d = tts(line["text"], f"{assets}/v{i}.wav",
                "af_heart" if line["speaker"] == "A" else "am_michael")
        dur = round(d + 0.24, 3)
        meta.append({"line": line, "start": round(t, 3), "dur": dur})
        t += dur
    t += 1.1
    total = round(t, 3)

    # ---- group lines into scene beats (2 lines per beat) -------------------
    beats = [[m] for m in meta]  # one line per shot keeps cuts inside 2-4 s
    scene_clips, cap_clips, audio_clips, tl = [], [], [], []
    cap_items = []
    prev_seam = None
    for b, beat in enumerate(beats):
        markup, light = SCENES[b % len(SCENES)]
        s_start = beat[0]["start"]
        end_ref = total if b == len(beats) - 1 else beat[-1]["start"] + beat[-1]["dur"]
        s_dur = round(end_ref - s_start, 3)
        s_id = f"sc{b}"
        lcls = " light" if light else ""
        dark = "" if light else " dark"

        # seam ledger: a fixed cycle guarantees no two consecutive seams match
        key = SEAMS[b % len(SEAMS)]
        prev_seam = key
        f_in, f_on, f_out = SEAM_KEYS[key]

        scene_clips.append(f'''  <div id="{s_id}" class="clip" data-start="{s_start}" data-duration="{s_dur}" data-track-index="0">
    <div class="inner{lcls}">
      <div class="bg"></div>
      <div class="grid"></div>
      <div class="stars"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
      <div class="sweep"></div>
      <div class="horizon"></div>
      <div class="flash"></div>
{markup}
    </div>
  </div>''')

        if b > 0:
            tl.append(f'  tl.fromTo("#{s_id} .inner", {f_in}, {{...{f_on}, duration:0.42, ease:"expo.out"}}, {s_start});')
        else:
            tl.append(f'  tl.fromTo("#{s_id} .inner", {{scale:1.04}}, {{scale:1, duration:0.6, ease:"power2.out"}}, 0);')
        tl.append(f'  tl.to("#{s_id} .inner", {{...{f_out}, duration:0.26, ease:"power2.in"}}, {s_start + s_dur - 0.27});')
        tl.append(f'  tl.fromTo("#{s_id} .grid", {{backgroundPositionY:"0px"}}, {{backgroundPositionY:"-260px", duration:{s_dur}, ease:"none"}}, {s_start});')
        tl.append(f'  tl.fromTo("#{s_id} .bg", {{scale:1.02, xPercent:-1.5}}, {{scale:1.16, xPercent:1.5, duration:{s_dur}, ease:"none"}}, {s_start});')
        tl.append(f'  tl.fromTo("#{s_id} .sweep", {{xPercent:-45, yPercent:8}}, {{xPercent:60, yPercent:-10, duration:{s_dur}, ease:"none"}}, {s_start});')
        tl.append(f'  tl.fromTo("#{s_id} .flash", {{opacity:0}}, {{opacity:0.14, duration:{s_dur/4:.3f}, repeat:3, yoyo:true, ease:"sine.inOut"}}, {s_start});')
        tl.append(f'  tl.fromTo("#{s_id} .stars i", {{opacity:0.15}}, {{opacity:0.9, duration:0.9, repeat:3, yoyo:true, stagger:0.08, ease:"sine.inOut"}}, {s_start});')

        # scripted object beats, each with a sound
        if b % len(SCENES) in (0, 3):   # chip scene
            tl.append(f'  tl.fromTo("#{s_id} .chip .pin", {{scale:0, opacity:0}}, {{scale:1, opacity:1, duration:0.22, stagger:0.02, ease:"back.out(3)"}}, {s_start + 0.10});')
            for r in (1, 2, 3):
                tl.append(f'  tl.fromTo("#{s_id} .r{r}", {{scale:0.55, opacity:0.9}}, {{scale:1.9, opacity:0, duration:1.1, repeat:2, ease:"power1.out"}}, {s_start + 0.2 + r * 0.25});')
            tl.append(f'  tl.fromTo("#{s_id} .tag", {{scale:0.5, opacity:0}}, {{scale:1, opacity:1, duration:0.3, ease:"back.out(2.4)"}}, {s_start + 0.5});')
            sfx = [(0.02, "whoosh", 0.5), (0.10, "pop", 0.5), (0.50, "click", 0.35)]
        elif b % len(SCENES) in (1, 4):  # grid scene
            tl.append(f'  tl.fromTo("#{s_id} .tile", {{scale:0.78, opacity:0}}, {{scale:1, opacity:1, duration:0.26, stagger:0.045, ease:"power2.out"}}, {s_start + 0.08});')
            sfx = [(0.02, "whoosh", 0.5), (0.10, "pop", 0.5), (0.45, "click", 0.35)]
        else:                            # ui scene
            tl.append(f'  tl.fromTo("#{s_id} .win", {{y:60, opacity:0}}, {{y:0, opacity:1, duration:0.4, ease:"power3.out"}}, {s_start + 0.05});')
            tl.append(f'  tl.fromTo("#{s_id} .chips span", {{y:20, opacity:0}}, {{y:0, opacity:1, duration:0.22, stagger:0.05, ease:"power2.out"}}, {s_start + 0.3});')
            tl.append(f'  tl.fromTo("#{s_id} .cursor", {{x:-110, y:80}}, {{x:40, y:-30, duration:0.9, ease:"power2.inOut"}}, {s_start + 0.5});')
            tl.append(f'  tl.fromTo("#{s_id} .badge", {{scale:0, opacity:0}}, {{scale:1, opacity:1, duration:0.3, ease:"back.out(2.6)"}}, {s_start + 0.9});')
            sfx = [(0.02, "whoosh", 0.5), (0.10, "pop", 0.5), (0.55, "click", 0.3), (0.92, "check", 0.55)]
        for n, (dt, sname, vol) in enumerate(sfx):
            audio_clips.append(f'  <audio id="sfx{b}_{n}" class="clip" data-start="{round(s_start+dt,3)}" data-duration="0.6" data-track-index="3" data-volume="{vol}" src="assets/sfx/{sname}.wav"></audio>')

        # ---- chunk captions, one clip per 4-word group --------------------
        for j, line in enumerate(beat):
            li = next(k for k, m in enumerate(meta) if m is line)
            audio_clips.append(f'  <audio id="a{li}" class="clip" data-start="{line["start"]}" data-duration="{line["dur"]}" data-track-index="2" data-volume="1" src="assets/v{li}.wav"></audio>')
            wt = word_times(line["line"]["text"], line["start"], line["dur"])
            grps = chunks(wt, 4)
            for k, grp in enumerate(grps):
                c_start = round(grp[0][1], 3)
                c_end = round(grp[-1][2] + 0.10, 3)
                cid = f"c{li}_{k}"
                spans = "".join(f'<span class="cw">{w}</span>' for w, _, _ in grp)
                cap_items.append([c_start, c_end, cid, spans, dark,
                                  b == 0 and li == 0 and k == 0])

    # clamp every caption chunk against the next chunk's start, across lines and scenes
    cap_items.sort(key=lambda x: x[0])
    for a, bb in zip(cap_items, cap_items[1:]):
        a[1] = min(a[1], round(bb[0] - 0.03, 3))
    if cap_items:
        cap_items[-1][1] = max(cap_items[-1][1], cap_items[-1][0] + 0.9)
    for c_start, c_end, cid, spans, dark, first in cap_items:
        c_dur = max(0.22, round(c_end - c_start, 3))
        cap_clips.append(f'''  <div id="{cid}" class="clip capclip" data-start="{c_start}" data-duration="{c_dur}" data-track-index="1">
    <div class="cap{dark}">{spans}</div>
  </div>''')
        tl.append(f'  tl.fromTo("#{cid} .cap", {{scale:1, yPercent:0}}, {{scale:1.05, yPercent:-1.6, duration:{c_dur}, ease:"none"}}, {c_start});')
        if first:
            tl.append(f'  tl.fromTo("#{cid} .cw", {{y:10, opacity:0.35}}, {{y:0, opacity:1, duration:0.2, stagger:0.03, ease:"power3.out"}}, 0);')
        else:
            tl.append(f'  tl.fromTo("#{cid} .cw", {{y:34, opacity:0, scale:0.9}}, {{y:0, opacity:1, scale:1, duration:0.24, stagger:0.045, ease:"power3.out"}}, {c_start + 0.01});')
        tl.append(f'  tl.to("#{cid} .cw", {{y:-26, opacity:0, duration:0.13, stagger:0.02, ease:"power2.in"}}, {max(c_start + 0.06, round(c_start + c_dur - 0.14, 3))});')

    html = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
  :root {{ --bg:{PAL.get("navy", "#050a14")}; --ink:#ffffff;
    --blue:{PAL.get("blue", "#3ba7ff")}; --gold:{PAL.get("gold", "#f2c14e")};
    --cream:{PAL.get("cream", "#efe6d6")}; --accent:{PAL.get("accent", "#F08214")}; }}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  html,body {{ width:{W}px; height:{H}px; overflow:hidden; background:var(--bg);
    font-family:"Montserrat","DejaVu Sans",sans-serif; }}
  .clip {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; overflow:hidden; }}
  .capclip {{ pointer-events:none; }}
  .inner {{ position:absolute; inset:0; overflow:hidden; }}
  .inner.light .cap {{ color:#121a26; }}
  .bg {{ position:absolute; inset:0; background:radial-gradient(120% 80% at 50% 0%, #0b1930 0%, #050a14 62%);
    transform-origin:50% 40%; }}
  .light .bg {{ background:radial-gradient(120% 80% at 50% 0%, #fdf6ea 0%, #efe6d6 70%); }}
  .grid {{ position:absolute; inset:-45% -45% 0 -45%; transform:perspective(760px) rotateX(64deg);
    transform-origin:50% 100%;
    background-image:linear-gradient(rgba(80,160,255,.38) 1px, transparent 1px),
                     linear-gradient(90deg, rgba(80,160,255,.38) 1px, transparent 1px);
    background-size:120px 120px; background-position:0 0; }}
  .light .grid {{ background-image:linear-gradient(rgba(20,30,50,.28) 1px, transparent 1px),
                     linear-gradient(90deg, rgba(20,30,50,.28) 1px, transparent 1px); }}
  .horizon {{ position:absolute; left:0; right:0; top:56%; height:220px;
    background:linear-gradient(180deg, rgba(59,167,255,0.20), rgba(59,167,255,0)); filter:blur(6px); }}
  .sweep {{ position:absolute; width:1600px; height:1600px; border-radius:50%;
    background:radial-gradient(circle, rgba(59,167,255,0.26), rgba(59,167,255,0) 60%);
    left:-800px; top:100px; }}
  .flash {{ position:absolute; inset:0; background:#ffffff; opacity:0; }}
  .stars i {{ position:absolute; width:4px; height:4px; border-radius:50%; background:#cfe3ff; opacity:.7; }}
  .stars i:nth-child(1) {{ left:8%; top:12%; }} .stars i:nth-child(2) {{ left:24%; top:7%; }}
  .stars i:nth-child(3) {{ left:45%; top:16%; }} .stars i:nth-child(4) {{ left:67%; top:9%; }}
  .stars i:nth-child(5) {{ left:84%; top:19%; }} .stars i:nth-child(6) {{ left:16%; top:31%; }}
  .stars i:nth-child(7) {{ left:58%; top:26%; }} .stars i:nth-child(8) {{ left:91%; top:38%; }}
  .chip {{ position:absolute; left:50%; top:54%; width:360px; height:360px; margin:-180px 0 0 -180px;
    border-radius:44px; background:linear-gradient(150deg,#123055,#0a1626);
    box-shadow:0 0 90px rgba(59,167,255,.35), inset 0 0 40px rgba(59,167,255,.25); }}
  .core {{ position:absolute; inset:52px; border-radius:30px;
    background:
      radial-gradient(circle at 20% 20%, #7fd0ff 0 3px, transparent 4px),
      radial-gradient(circle at 55% 35%, #7fd0ff 0 3px, transparent 4px),
      radial-gradient(circle at 78% 22%, #7fd0ff 0 3px, transparent 4px),
      radial-gradient(circle at 30% 62%, #7fd0ff 0 3px, transparent 4px),
      radial-gradient(circle at 66% 72%, #7fd0ff 0 3px, transparent 4px),
      radial-gradient(circle at 45% 88%, #7fd0ff 0 3px, transparent 4px),
      #061223; }}
  .pin {{ position:absolute; width:26px; height:12px; border-radius:4px; background:var(--gold);
    box-shadow:0 0 12px rgba(242,193,78,.6); }}
  .p1 {{ left:-14px; top:70px; }} .p2 {{ left:-14px; top:170px; }} .p3 {{ left:-14px; top:270px; }}
  .p4 {{ right:-14px; top:70px; }} .p5 {{ right:-14px; top:170px; }} .p6 {{ right:-14px; top:270px; }}
  .p7 {{ top:-14px; left:70px; width:12px; height:26px; }} .p8 {{ top:-14px; left:170px; width:12px; height:26px; }} .p9 {{ top:-14px; left:270px; width:12px; height:26px; }}
  .p10 {{ bottom:-14px; left:70px; width:12px; height:26px; }} .p11 {{ bottom:-14px; left:170px; width:12px; height:26px; }} .p12 {{ bottom:-14px; left:270px; width:12px; height:26px; }}
  .ring {{ position:absolute; inset:0; border-radius:50%; border:3px solid rgba(59,167,255,.65); }}
  .tag {{ position:absolute; left:50%; bottom:-104px; transform:translateX(-50%);
    background:#ffffff; color:#0a1626; font-weight:800; font-size:28px; padding:10px 26px; border-radius:22px; }}
  .tiles {{ position:absolute; left:110px; right:110px; top:46%; display:grid;
    grid-template-columns:repeat(3,1fr); gap:26px; }}
  .tile {{ height:170px; border-radius:26px; background:linear-gradient(160deg,#122a4a,#091322);
    border:1px solid rgba(80,160,255,.35); color:#dceaff; font-weight:800; font-size:28px;
    display:flex; align-items:center; justify-content:center; letter-spacing:.04em; }}
  .win {{ position:absolute; left:110px; right:110px; top:42%; background:#ffffff; border-radius:34px;
    padding:40px; box-shadow:0 30px 80px rgba(0,0,0,.35); }}
  .dots i {{ display:inline-block; width:14px; height:14px; border-radius:50%; margin-right:8px; background:#d8d2c4; }}
  .prompt {{ margin-top:26px; font-size:44px; font-weight:800; color:#17202e; }}
  .sub {{ margin-top:12px; font-size:26px; color:#6b7688; }}
  .chips {{ margin-top:30px; display:flex; flex-wrap:wrap; gap:12px; }}
  .chips span {{ background:#f1ede4; color:#3a4252; border-radius:18px; padding:10px 18px; font-size:22px; font-weight:700; }}
  .chips .hot {{ background:#101827; color:#ffd76a; }}
  .cursor {{ position:absolute; width:22px; height:22px; background:#101827; border-radius:50%;
    right:90px; bottom:70px; box-shadow:0 0 0 8px rgba(16,24,39,.15); }}
  .badge {{ position:absolute; right:-16px; top:-24px; width:82px; height:82px; border-radius:50%;
    background:#128a45; color:#ffffff; font-size:44px; font-weight:800; display:flex;
    align-items:center; justify-content:center; box-shadow:0 0 30px rgba(37,192,101,.55); }}
  .cap {{ position:absolute; left:70px; right:70px; top:118px; text-align:center; color:#121a26;
    font-size:72px; line-height:1.14; font-weight:800; letter-spacing:-0.01em; }}
  .cap.dark {{ color:#ffffff; }}
  .cap .cw {{ display:inline-block; margin:0 7px; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="{W}" data-height="{H}">
{chr(10).join(scene_clips)}
{chr(10).join(cap_clips)}
{chr(10).join(audio_clips)}</div>
<script>
  const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tl)}
  window.__timelines["main"] = tl;
  tl.seek(0);
</script>
</body>
</html>
'''
    open(f"{proj}/index.html", "w").write(html)
    print(f"project {proj} ({len(lines)} lines, {len(beats)} scenes, {total:.1f}s)")

    r = subprocess.run(["npx", "hyperframes", "check", "--json"], cwd=proj, capture_output=True, text=True)
    if r.returncode != 0:
        print((r.stdout or r.stderr)[-1800:])
        return 1
    r = subprocess.run(["npx", "hyperframes", "render"], cwd=proj, capture_output=True, text=True)
    print((r.stdout or "")[-300:])
    if r.returncode != 0:
        return 1
    renders = sorted(os.listdir(f"{proj}/renders"), key=lambda f: os.path.getmtime(f"{proj}/renders/{f}"))
    dst = f"{OUT}/{name}.mp4"
    shutil.copy(f"{proj}/renders/{renders[-1]}", dst)
    print("rendered:", dst, round(os.path.getsize(dst) / 1e6, 1), "MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
