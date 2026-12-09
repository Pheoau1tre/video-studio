#!/usr/bin/env python3
"""post_look.py — tier look from look_light.json / look_dark.json.

Light: contrast + 3% grain, no vignette/bloom.
Dark: LUT + bloom 15% + grain 4% + light vignette.

usage: post_look.py <in.mp4> [out.mp4] [--look light|dark]
"""
import json
import os
import subprocess
import sys

STUDIO = os.path.expanduser("~/video-studio")


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else \
        src.replace(".mp4", "-graded.mp4")
    look = "light"
    if "--look" in sys.argv:
        look = sys.argv[sys.argv.index("--look") + 1]
    cfg = json.load(open(f"{STUDIO}/look_{look}.json"))

    parts = []
    if cfg.get("lut"):
        parts.append(f"lut3d='{STUDIO}/{cfg['lut']}'")
    parts.append(f"eq=contrast={cfg['contrast']}:brightness={cfg['brightness']}")
    base = ",".join(parts)
    tail = f"noise=alls={cfg['grain']}:allf=t"
    if cfg["vignette"]:
        tail += f",vignette={cfg['vignette']}"
    if cfg["bloom"] > 0:
        filters = (f"[0:v]{base},split[base][bright];"
                   f"[bright]gblur=sigma=18,eq=brightness=0.05[glow];"
                   f"[base][glow]blend=all_mode=screen:all_opacity={cfg['bloom']}[mix];"
                   f"[mix]{tail},format=yuv420p[v]")
    else:
        filters = f"[0:v]{base},{tail},format=yuv420p[v]"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-filter_complex", filters,
                    "-map", "[v]", "-map", "0:a?",
                    "-c:v", "libx264", "-crf", "16", "-preset", "slow",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    "-c:a", "copy", dst], check=True)
    print(f"graded ({look}): {dst}")


if __name__ == "__main__":
    sys.exit(main())
