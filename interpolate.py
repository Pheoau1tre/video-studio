#!/usr/bin/env python3
"""interpolate.py — 12 fps render to 30 fps.

Prefers RIFE (rife-ncnn-vulkan) when installed; otherwise falls back to ffmpeg
minterpolate. Interpolate raw 3D frames before overlay/captions so thin text is
never smeared.

usage: interpolate.py in.mp4 out.mp4 [--to 30]
"""
import os
import shutil
import subprocess
import sys


def main():
    src, dst = sys.argv[1], sys.argv[2]
    to = 30
    if "--to" in sys.argv:
        to = int(sys.argv[sys.argv.index("--to") + 1])
    rife = shutil.which("rife-ncnn-vulkan")
    if rife:
        tmp_out = dst.replace(".mp4", "-rife.mp4")
        subprocess.run([rife, "-i", src, "-o", tmp_out, "-n", str(to)], check=True)
        shutil.move(tmp_out, dst)
        print(f"interpolate: RIFE -> {dst} ({to} fps)")
        return
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src,
                    "-vf", f"minterpolate=fps={to}:mi_mode=mci:mc_mode=aobmc:vsbmc=1",
                    "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", dst], check=True)
    print(f"interpolate: ffmpeg minterpolate -> {dst} ({to} fps)")
    print("note: install rife-ncnn-vulkan for better thin-line results")


if __name__ == "__main__":
    sys.exit(main())
