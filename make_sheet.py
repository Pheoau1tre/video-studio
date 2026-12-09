#!/usr/bin/env python3
"""make_sheet.py — contact sheet with the Instagram safe area drawn on it.

usage: make_sheet.py <video> <out.jpg> [cols] [rows]
Extracts evenly spaced frames, lays them out, and draws the safe area used by
reels (top 180 px, bottom 420 px, 60 px sides, scaled to the sheet).
"""
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

SAFE = (60, 180, 60, 420)  # left, top, right, bottom at 1080x1920


def main():
    video, out = sys.argv[1], sys.argv[2]
    cols = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    rows = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    count = cols * rows
    dur = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", video]).decode().strip())
    tmp = tempfile.mkdtemp(prefix="sheet-")
    thumbs = []
    for i in range(count):
        t = dur * (i + 0.5) / count
        p = os.path.join(tmp, f"f{i}.png")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", video,
                        "-frames:v", "1", p], check=True)
        thumbs.append((t, Image.open(p).convert("RGB")))
    tw, th = thumbs[0][1].size
    scale = 380 / tw
    tw, th = int(tw * scale), int(th * scale)
    sheet = Image.new("RGB", (cols * tw, rows * th), (10, 12, 18))
    for i, (t, im) in enumerate(thumbs):
        im = im.resize((tw, th))
        d = ImageDraw.Draw(im)
        d.rectangle([SAFE[0] * scale, SAFE[1] * scale,
                     tw - SAFE[2] * scale, th - SAFE[3] * scale],
                    outline=(255, 198, 46), width=2)
        x, y = (i % cols) * tw, (i // cols) * th
        sheet.paste(im, (x, y))
    sheet.save(out, quality=92)
    print(f"sheet: {out} ({count} frames, safe area drawn)")


if __name__ == "__main__":
    sys.exit(main())
