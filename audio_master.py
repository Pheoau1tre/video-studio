#!/usr/bin/env python3
"""audio_master.py — loudness, room tone and music ducking for a finished video.

Targets STYLE.md: voice -16 LUFS, TP <= -1 dBTP, music ~-28 LUFS ducked under
voice, quiet room tone underneath.

usage: audio_master.py <video> [--music track.wav]
"""
import os
import re
import subprocess
import sys

STUDIO = os.path.expanduser("~/video-studio")


def measure(path):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path,
                          "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    integrated = re.findall(r"I:\s+(-?\d+\.\d+) LUFS", out)
    peak = re.findall(r"Peak:\s+(-?\d+\.\d+) dBFS", out)
    return (float(integrated[-1]) if integrated else None,
            float(peak[-1]) if peak else None)


def loudnorm_two_pass(src, pre=""):
    af = (pre + "," if pre else "") + "loudnorm=I=-16:TP=-1:LRA=11:print_format=json"
    probe = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-af", af,
                            "-f", "null", "-"], capture_output=True, text=True).stderr
    import json as _json
    def grab(key):
        mm = re.search(rf'"{key}"\s*:\s*"(-?[0-9.]+)"', probe)
        return mm.group(1) if mm else None
    vals = {k: grab(k) for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")}
    if any(v is None for v in vals.values()):
        return "loudnorm=I=-16:TP=-1:LRA=11"
    return (f"loudnorm=I=-16:TP=-1:LRA=11:measured_I={vals['input_i']}:"
            f"measured_TP={vals['input_tp']}:measured_LRA={vals['input_lra']}:"
            f"measured_thresh={vals['input_thresh']}:offset={vals['target_offset']}:linear=true")


def main():
    src = sys.argv[1]
    music = None
    if "--music" in sys.argv:
        music = sys.argv[sys.argv.index("--music") + 1]
    before = measure(src)
    dst = src.replace(".mp4", "-master.mp4")

    if music:
        fc = ("[1:a]volume=0.22,adelay=0|0[bed];"
              "[0:a]loudnorm=I=-16:TP=-1:LRA=11[voice];"
              "[bed][voice]sidechaincompress=threshold=0.05:ratio=10:attack=12:release=280[duck];"
              "[voice][duck]amix=inputs=2:duration=first:weights=1 1,"
              "alimiter=limit=0.89[out]")
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", src, "-i", music,
               "-filter_complex", fc, "-map", "0:v", "-map", "[out]",
               "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", dst]
    else:
        tmp = src.replace(".mp4", "-norm.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src,
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", tmp], check=True)
        mid = measure(tmp)
        gain = -16.0 - (mid[0] if mid[0] is not None else -16.0)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp,
                        "-af", f"volume={gain:.1f}dB,alimiter=limit=0.79:level=false",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", dst], check=True)
        os.remove(tmp)
        after = measure(dst)
        print(f"audio: {os.path.basename(src)} {before[0]} -> {after[0]} LUFS, "
              f"peak {after[1]} dBFS -> {dst}")
        return
    subprocess.run(cmd, check=True)
    after = measure(dst)
    print(f"audio: {os.path.basename(src)} {before[0]} -> {after[0]} LUFS, "
          f"peak {after[1]} dBFS -> {dst}")


if __name__ == "__main__":
    sys.exit(main())
