#!/usr/bin/env python3
"""check_audio.py — loudness and peak gate (STYLE.md).

usage: check_audio.py <video> [--lo -17] [--hi -15]
"""
import re
import subprocess
import sys


def main():
    video = sys.argv[1]
    lo = float(sys.argv[sys.argv.index("--lo") + 1]) if "--lo" in sys.argv else -17.0
    hi = float(sys.argv[sys.argv.index("--hi") + 1]) if "--hi" in sys.argv else -15.0
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", video,
                          "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    integrated = re.findall(r"I:\s+(-?\d+\.\d+) LUFS", out)
    peak = re.findall(r"Peak:\s+(-?\d+\.\d+) dBFS", out)
    if not integrated:
        print("FAIL: could not measure loudness")
        return 1
    i = float(integrated[-1])
    p = float(peak[-1]) if peak else 0.0
    print(f"{video}: integrated {i} LUFS, true peak {p} dBFS (target {lo}..{hi})")
    if not (lo <= i <= hi):
        print("FAIL: loudness outside target")
        return 1
    if p > -1.0:
        print("FAIL: true peak above -1 dBTP")
        return 1
    print("PASS: audio master")
    return 0


if __name__ == "__main__":
    sys.exit(main())
