"""debugutil.py — failure artifacts for regression replays."""
import datetime
import os
import subprocess

STUDIO = os.path.expanduser("~/video-studio")


def capture(video, gate, summary):
    stamp = datetime.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    out = f"{STUDIO}/runs/{stamp}-{gate}/debug"
    os.makedirs(out, exist_ok=True)
    open(f"{out}/summary.txt", "w").write(summary + "\n")
    for i, t in enumerate((1.0, 3.0, 6.0, 9.0, 12.0)):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", video,
                        "-frames:v", "1", f"{out}/frame_{i}_{t}s.png"])
    print("debug artifacts:", out)
    return out
