#!/usr/bin/env python3
"""hf_reel.py — dialogue reel rendered by HyperFrames with real kinetic motion.

Takes a script JSON (title/lines) from make_reel, synthesises two voices, builds an
HTML composition where every line is animated (word waterfall entry, chip pop, accent
bar wipe, matched X seam between lines, drifting background shapes) and renders MP4.
"""
import json
import os
import shutil
import subprocess
import sys
import textwrap

STUDIO = os.path.expanduser("~/video-studio")
BUILD = f"{STUDIO}/build"
OUT = f"{STUDIO}/out"
W, H = 1080, 1920
SCAFFOLD = "/tmp/opencode/hf-demo"


def tts(text, path, voice, speed=1.12):
    import soundfile as sf
    sys.path.insert(0, STUDIO)
    from kokoro_onnx import Kokoro

    k = Kokoro(f"{STUDIO}/models/kokoro-v1.0.onnx", f"{STUDIO}/models/voices-v1.0.bin")
    samples, sr = k.create(text, voice=voice, speed=speed, lang="en-us")
    sf.write(path, samples, sr)
    return len(samples) / sr


def main():
    src = sys.argv[1]
    name = sys.argv[2] if len(sys.argv) > 2 else "hf-reel"
    script = json.load(open(src))
    lines = script["lines"]

    proj = f"{STUDIO}/hf/{name}"
    assets = f"{proj}/assets"
    shutil.rmtree(proj, ignore_errors=True)
    os.makedirs(assets, exist_ok=True)
    for f in ("package.json", "hyperframes.json", "meta.json"):
        if os.path.exists(f"{SCAFFOLD}/{f}"):
            shutil.copy(f"{SCAFFOLD}/{f}", f"{proj}/{f}")

    clips, tl, audios = [], [], []
    t = 0.0
    for i, line in enumerate(lines):
        voice = "af_heart" if line["speaker"] == "A" else "am_michael"
        wav = f"{assets}/v{i}.wav"
        d = tts(line["text"], wav, voice)
        dur = round(d + 0.18, 3)
        start = round(t, 3)
        t += dur

        words = "".join(f'<span class="w">{w}</span>' for w in line["text"].upper().split())
        label = "YOU" if line["speaker"] == "A" else "EXPERT"
        chip_cls = "chip a" if line["speaker"] == "A" else "chip b"

        clips.append(f'''  <div id="s{i}" class="clip" data-start="{start}" data-duration="{dur}" data-track-index="0">
    <div class="inner">
      <div class="shape s1"></div><div class="shape s2"></div>
      <div class="sweep"></div>
      <div class="{chip_cls}">{label}</div>
      <div class="copy">{words}</div>
      <div class="bar"></div>
    </div>
  </div>''')
        audios.append(f'  <audio id="a{i}" class="clip" data-start="{start}" data-duration="{dur}" data-track-index="1" data-volume="1" src="assets/v{i}.wav"></audio>')

        tl.append(f'  tl.fromTo("#s{i} .inner", {{xPercent: 9}}, {{xPercent: 0, duration: 0.22, ease: "power3.out"}}, {start});')
        tl.append(f'  tl.fromTo("#s{i} .w", {{yPercent: 120, opacity: 0}}, {{yPercent: 0, opacity: 1, duration: 0.34, stagger: 0.045, ease: "power3.out"}}, {start + 0.04});')
        tl.append(f'  tl.fromTo("#s{i} .chip", {{scale: 0.6, opacity: 0}}, {{scale: 1, opacity: 1, duration: 0.24, ease: "back.out(2.2)"}}, {start});')
        tl.append(f'  tl.fromTo("#s{i} .bar", {{scaleX: 0}}, {{scaleX: 1, duration: 0.3, ease: "power3.out"}}, {start + 0.10});')
        tl.append(f'  tl.to("#s{i} .inner", {{xPercent: -9, opacity: 0, duration: 0.16, ease: "power2.in"}}, {start + dur - 0.17});')
        # ambient background drift (per-scene, causal to the cut)
        tl.append(f'  tl.fromTo("#s{i} .s1", {{xPercent: -6, yPercent: 4}}, {{xPercent: 6, yPercent: -4, duration: {dur}, ease: "none"}}, {start});')
        tl.append(f'  tl.fromTo("#s{i} .s2", {{xPercent: 5, yPercent: -3}}, {{xPercent: -5, yPercent: 3, duration: {dur}, ease: "none"}}, {start});')
        tl.append(f'  tl.fromTo("#s{i} .sweep", {{xPercent: -35, yPercent: 10}}, {{xPercent: 55, yPercent: -12, duration: {dur}, ease: "none"}}, {start});')
        tl.append(f'  tl.fromTo("#s{i} .inner", {{scale: 1.0}}, {{scale: 1.03, duration: {dur}, ease: "none"}}, {start});')

    total = round(t, 3)
    html = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
  :root {{ --ground:#F2F1ED; --ink:#0E1014; --accent:#F08214; }}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  html,body {{ width:{W}px; height:{H}px; overflow:hidden; background:var(--ground);
    font-family:"Montserrat", "DejaVu Sans", sans-serif; }}
  .clip {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; overflow:hidden; }}
  .inner {{ position:absolute; inset:0; }}
  .shape {{ position:absolute; border-radius:50%; opacity:0.5; }}
  .s1 {{ width:760px; height:760px; left:-260px; top:-220px; background:#E9E6DE; }}
  .s2 {{ width:520px; height:520px; right:-180px; bottom:180px; background:#F6E9D8; }}
  .sweep {{ position:absolute; width:1500px; height:1500px; border-radius:50%;
    background:radial-gradient(circle, rgba(240,130,20,0.16), rgba(240,130,20,0) 62%);
    left:-700px; top:200px; }}
  .chip {{ position:absolute; left:80px; top:140px; padding:14px 30px; border-radius:34px;
    font-size:32px; font-weight:800; letter-spacing:0.06em; }}
  .chip.a {{ background:var(--ink); color:var(--ground); }}
  .chip.b {{ background:var(--accent); color:var(--ink); }}
  .copy {{ position:absolute; left:80px; right:80px; top:640px; font-size:86px; line-height:1.12;
    font-weight:800; color:var(--ink); letter-spacing:-0.01em; }}
  .w {{ display:inline-block; margin-right:16px; }}
  .bar {{ position:absolute; left:80px; top:1500px; width:220px; height:14px;
    background:var(--accent); transform-origin:left center; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="{W}" data-height="{H}">
{chr(10).join(clips)}
{chr(10).join(audios)}</div>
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
    print(f"project {proj} ({len(lines)} lines, {total:.1f}s)")

    r = subprocess.run(["npx", "hyperframes", "check", "--json"], cwd=proj, capture_output=True, text=True)
    if r.returncode != 0:
        print((r.stdout or r.stderr)[-1500:])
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
