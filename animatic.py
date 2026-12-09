#!/usr/bin/env python3
"""animatic.py — cheap draft pass before a full 3D render.

Renders every 6th frame at 25% resolution with 1 sample, runs the scene preflight,
and builds a short MP4 so framing, labels and poses can be judged in ~1 minute
instead of ~19.

usage: animatic.py engine|turbo|flow [frames]
"""
import json
import os
import subprocess
import sys

STUDIO = os.path.expanduser("~/video-studio")
BUILD = f"{STUDIO}/build"
OUT = f"{STUDIO}/out"
SCRIPTS = {"engine": "blender_engine.py", "turbo": "blender_turbo.py", "flow": "blender_flow.py"}
FRAMES = {"engine": 510, "turbo": 510, "flow": 480}


def main():
    topic = sys.argv[1]
    frames = int(sys.argv[2]) if len(sys.argv) > 2 else FRAMES[topic]
    outdir = f"{BUILD}/animatic_{topic}"
    os.system(f"rm -rf '{outdir}' && mkdir -p '{outdir}'")
    env = dict(os.environ, ANIMATIC="6")
    subprocess.run(["blender", "-b", "--python", f"{STUDIO}/{SCRIPTS[topic]}", "--",
                    outdir, str(frames), "30", "25", "1", "9:16"],
                   cwd=STUDIO, env=env, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pngs = sorted(f for f in os.listdir(outdir) if f.endswith(".png"))
    if not pngs:
        raise SystemExit("animatic: no frames")
    lst = f"{outdir}/list.txt"
    with open(lst, "w") as fh:
        for p in pngs:
            fh.write(f"file '{outdir}/{p}'\nduration 0.25\n")
    mp4 = f"{OUT}/animatic-{topic}.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-vf", "fps=4,format=yuv420p", "-c:v", "libx264", "-crf", "24", mp4],
                   check=True)
    proj = f"{outdir}/proj.json"
    if os.path.exists(proj) and topic != "flow":
        r = subprocess.run([sys.executable, f"{STUDIO}/check_scene.py", proj, "9:16"],
                           cwd=STUDIO, capture_output=True, text=True)
        print((r.stdout or "").strip())
        if r.returncode != 0:
            print("animatic: scene preflight FAILED — fix before the full render")
    print(f"animatic: {mp4} ({len(pngs)} frames, {len(pngs)*0.25:.0f}s)")


if __name__ == "__main__":
    sys.exit(main())
