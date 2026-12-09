#!/usr/bin/env python3
"""make_review.py — build a frame-review page for a finished video.

Extracts stills at even intervals, writes out/<name>_review/index.html with the
video, a frame strip and the QC numbers passed on the command line.

usage: make_review.py <video> [notes]
"""
import json
import os
import subprocess
import sys

STUDIO = os.path.expanduser("~/video-studio")


def main():
    video = sys.argv[1]
    notes = sys.argv[2] if len(sys.argv) > 2 else ""
    name = os.path.splitext(os.path.basename(video))[0]
    out = f"{STUDIO}/out/{name}_review"
    os.makedirs(out, exist_ok=True)
    dur = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", video]).decode().strip())
    thumbs = []
    for i in range(8):
        t = dur * (i + 0.5) / 8
        p = f"{out}/t{i}.jpg"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", video,
                        "-frames:v", "1", "-vf", "scale=360:-1", p], check=True)
        thumbs.append((i, t, os.path.basename(p)))
    try:
        style = json.load(open(f"{STUDIO}/style.json"))
    except Exception:
        style = {}
    pal = style.get("palette", {})
    rows = "".join(
        f'<figure><img src="{f}" alt="frame at {t:.1f}s"><figcaption>{t:.1f}s</figcaption></figure>'
        for _, t, f in thumbs)
    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{name} review</title>
<style>
 body {{ margin:0; background:{pal.get('navy','#050a14')}; color:#e9eef7;
   font-family:Inter,{style.get('fonts',{}).get('fallback','sans-serif')}; }}
 header {{ padding:18px 24px; border-bottom:1px solid #1c2636; }}
 video {{ width:100%; max-height:70vh; background:#000; display:block; }}
 .frames {{ display:flex; gap:10px; overflow-x:auto; padding:14px 24px;
   border-top:1px solid #1c2636; }}
 figure {{ margin:0; flex:0 0 auto; }}
 img {{ width:180px; border-radius:6px; display:block; }}
 figcaption {{ font-size:12px; color:#93a3bb; padding-top:4px; }}
 .note {{ padding:10px 24px; color:{pal.get('gold','#F2C14E')}; font-size:14px; }}
</style></head>
<body>
<header><strong>{name}</strong> · {dur:.1f}s · <a href="../{os.path.basename(video)}"
 style="color:{pal.get('blue','#3BA7FF')}">open mp4</a></header>
<video src="../{os.path.basename(video)}" controls preload="metadata"></video>
{('<div class="note">' + notes + '</div>') if notes else ''}
<div class="frames">{rows}</div>
</body></html>"""
    open(f"{out}/index.html", "w").write(html)
    print(f"review: {out}/index.html")


if __name__ == "__main__":
    sys.exit(main())
