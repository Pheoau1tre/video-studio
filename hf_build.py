#!/usr/bin/env python3
"""hf_build.py — turn build/plan.json + assets into a HyperFrames project and render it."""
import json
import os
import shutil
import subprocess
import sys

STUDIO = os.path.expanduser("~/video-studio")
BUILD = f"{STUDIO}/build"
OUT = f"{STUDIO}/out"
DEMO = "/tmp/opencode/hf-demo"


def esc(t):
    return (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "hf-video"
    plan = json.load(open(f"{BUILD}/plan.json"))
    scenes, durs, words = plan["scenes"], plan["durations"], plan.get("words") or []
    total = sum(durs)

    proj = f"{STUDIO}/hf/{name}"
    assets = f"{proj}/assets"
    if os.path.isdir(proj):
        shutil.rmtree(proj)
    os.makedirs(assets, exist_ok=True)
    for f in ("package.json", "hyperframes.json", "meta.json"):
        if os.path.exists(f"{DEMO}/{f}"):
            shutil.copy(f"{DEMO}/{f}", f"{proj}/{f}")

    # media
    for i in range(len(scenes)):
        src = f"{BUILD}/scene{i}.png"
        if os.path.exists(src):
            shutil.copy(src, f"{assets}/scene{i}.png")
    for f in ("voice.wav", "music.wav"):
        if os.path.exists(f"{BUILD}/{f}"):
            shutil.copy(f"{BUILD}/{f}", f"{assets}/{f}")

    # scenes: contiguous clips, image motion + per-word caption highlight
    scene_html, tl, acc = [], [], 0.0
    gid = 0
    for i, (sc, d) in enumerate(zip(scenes, durs)):
        start = round(acc, 3)
        end = round(acc + d, 3)
        acc = end
        scene_words = [w for w in words if start - 0.05 <= w[1] < end + 0.05]

        groups, cur = [], []
        for w in scene_words:
            if cur and (w[1] - cur[-1][2] > 0.28 or len(cur) >= 3):
                groups.append(cur)
                cur = []
            cur.append(w)
        if cur:
            groups.append(cur)

        caps = []
        for gi, g in enumerate(groups):
            spans = []
            for (tok, ws, we) in g:
                sid = f"w{gid}"
                spans.append(f'<span class="w" id="{sid}">{esc(tok)}</span>')
                tl.append(f'  tl.set("#{sid}", {{ color: "#ffd400", scale: 1.06 }}, {max(0.0, ws - 0.02):.2f});')
                tl.append(f'  tl.set("#{sid}", {{ color: "#ffffff", scale: 1 }}, {max(0.01, we):.2f});')
                gid += 1
            g_start = max(0.0, g[0][1] - 0.05)
            g_end = (groups[gi + 1][0][1] - 0.02) if gi + 1 < len(groups) else min(end, g[-1][2] + 0.35)
            div_id = f"cap{i}_{gi}"
            caps.append(f'    <div class="cap" id="{div_id}" style="opacity:0">{" ".join(spans)}</div>')
            tl.append(f'  tl.set("#{div_id}", {{ autoAlpha: 1 }}, {g_start:.2f});')
            tl.append(f'  tl.set("#{div_id}", {{ autoAlpha: 0 }}, {max(g_start + 0.1, g_end):.2f});')

        if not caps:
            div_id = f"cap{i}_0"
            caps.append(f'    <div class="cap" id="{div_id}">{esc((sc.get("onscreen") or "")[:40])}</div>')

        scene_html.append(f'''  <div id="s{i}" class="clip" data-start="{start}" data-duration="{round(d,3)}" data-track-index="0">
    <img class="bg" src="assets/scene{i}.png" alt="" />
{chr(10).join(caps)}
  </div>''')
        tl.append(f'  tl.fromTo("#s{i} .bg", {{ scale: 1.0 }}, {{ scale: 1.06, duration: {round(d,3)}, ease: "none" }}, {start});')

    audio = ""
    if os.path.exists(f"{assets}/voice.wav"):
        audio += f'  <audio id="voice" class="clip" data-start="0" data-duration="{round(total,3)}" data-track-index="1" data-volume="1" src="assets/voice.wav"></audio>\n'
    if os.path.exists(f"{assets}/music.wav"):
        audio += f'  <audio id="music" class="clip" data-start="0" data-duration="{round(total,3)}" data-track-index="2" data-volume="0.22" data-fade-in="0.8" data-fade-out="1.2" src="assets/music.wav"></audio>\n'

    html = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
  :root {{ --ground:#07090c; --ink:#fff; --accent:#ffd400; --font:"Montserrat", sans-serif; }}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  html, body {{ width:1080px; height:1920px; overflow:hidden; background:var(--ground); font-family:var(--font); }}
  .clip {{ position:absolute; left:0; top:0; width:1080px; height:1920px; overflow:hidden; }}
  .bg {{ position:absolute; left:0; top:0; width:1080px; height:1920px; object-fit:cover; transform-origin:center; }}
  .cap {{ position:absolute; left:60px; right:60px; bottom:300px; text-align:center; font-weight:900;
          font-size:64px; line-height:1.15; letter-spacing:-0.01em; color:var(--ink);
          text-shadow:0 4px 0 rgba(0,0,0,.55), 0 0 24px rgba(0,0,0,.65); }}
  .w {{ display:inline-block; margin:0 6px; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{round(total,3)}" data-width="1080" data-height="1920">
{chr(10).join(scene_html)}
{audio}</div>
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

    print(f"project: {proj} ({len(scenes)} scenes, {total:.1f}s, {gid} caption words)")
    r = subprocess.run(["npx", "hyperframes", "check", "--json"], cwd=proj, capture_output=True, text=True)
    print("check:", r.stdout[-1200:] or r.stderr[-600:])
    if r.returncode != 0:
        print("check failed; not rendering", file=sys.stderr)
        return 1

    r = subprocess.run(["npx", "hyperframes", "render"], cwd=proj, capture_output=True, text=True)
    print((r.stdout or "")[-500:], (r.stderr or "")[-300:])
    if r.returncode != 0:
        return 1
    renders = sorted((os.path.join(proj, "renders", f) for f in os.listdir(f"{proj}/renders")), key=os.path.getmtime)
    if renders:
        dst = f"{OUT}/{name}.mp4"
        shutil.copy(renders[-1], dst)
        print(f"rendered: {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
