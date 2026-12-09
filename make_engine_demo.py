#!/usr/bin/env python3
"""make_engine_demo.py — voice + captions + music over the Blender engine render."""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.expanduser("~/video-studio"))
import make_video as mv

STUDIO = mv.STUDIO
BUILD = mv.BUILD
OUT = mv.OUT
FRAMES = os.environ.get("ENGINE_FRAMES", f"{BUILD}/engine_frames")
OVERLAY = os.environ.get("ENGINE_OVERLAY", f"{BUILD}/engine_overlay")
NAME = os.environ.get("ENGINE_NAME", "demo3d-engine")

LINES = [
    "Every time you turn the key, tiny explosions begin.",
    "A piston pulls in air and fuel, and the spark plug fires.",
    "That explosion drives the piston down the cylinder.",
    "The connecting rod turns that push into rotation.",
    "The flywheel smooths every kick into a steady spin.",
    "That spin reaches the wheels, and the car moves.",
]

mv.free_comfy()
mv.free_vram()
os.makedirs(OUT, exist_ok=True)
voice_parts = []
dur_total = 0.0
for i, line in enumerate(LINES):
    wav = f"{BUILD}/eng_voice{i}.wav"
    d = mv.tts(line, wav, "af_heart", 1.03)
    dur_total += d
    voice_parts.append((wav, d))
    print(f"line {i}: {d:.2f}s {line}")

# pad each line and concat
listing = f"{BUILD}/eng_audio.txt"
with open(listing, "w") as fh:
    for i, (wav, d) in enumerate(voice_parts):
        pad = f"{BUILD}/eng_voice{i}-pad.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-af",
                        "apad=pad_dur=0.35", "-ar", "48000", "-ac", "2", pad], check=True)
        fh.write(f"file '{pad}'\n")
voice = f"{BUILD}/eng_voice.wav"
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                "-i", listing, "-c:a", "pcm_s16le", voice], check=True)

# captions
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", voice, "-ar", "16000", "-ac", "1",
                f"{BUILD}/eng_voice16k.wav"], check=True)
words = mv.transcribe_words(f"{BUILD}/eng_voice16k.wav")
print("words:", len(words))
import json as _json
_meta = _json.load(open(f"{FRAMES}/proj.json"))
W, H = _meta.get("width", 1920), _meta.get("height", 1080)
FPS = _meta.get("fps", 30)
_portrait = H > W
mv.write_ass_words(f"{BUILD}/eng_subs.ass", words, width=W, height=H,
                   fontsize=58 if _portrait else 56,
                   margin_v=340 if _portrait else 80,
                   alignment=2 if _portrait else 8, box=True)

# video: frames -> 1080x1920 with burned captions
silent = f"{BUILD}/eng_silent.mp4"
subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", f"{FRAMES}/frame_%04d.png",
                "-vf", f"scale={W}:{H},format=yuv420p", "-c:v", "libx264",
                "-preset", "veryfast", "-crf", "19", silent], check=True)
overlay_dir = OVERLAY
cap = f"{BUILD}/eng_cap.mp4"
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", silent,
                "-framerate", str(FPS), "-i", f"{overlay_dir}/frame_%04d.png",
                "-filter_complex",
                f"[0:v][1:v]overlay=0:0:format=auto[v];[v]subtitles={BUILD}/eng_subs.ass"
                ":fontsdir=/usr/share/fonts/truetype/dejavu[vo]",
                "-map", "[vo]", "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "19", "-pix_fmt", "yuv420p", cap], check=True)

# music bed
music = f"{BUILD}/eng_music.wav"
try:
    subprocess.run([sys.executable, f"{STUDIO}/gen_music.py",
                    "tense minimal cinematic tech bed, low pulse, no melody", "10", music],
                   check=True, capture_output=True)
except Exception as exc:
    print("music skipped:", exc)

final = f"{OUT}/{NAME}.mp4"
if os.path.exists(music) and os.path.getsize(music) > 1000:
    fc = ("[2:a]volume=0.16[m];[m][1:a]sidechaincompress=threshold=0.04:ratio=8"
          ":attack=15:release=300[duck];[1:a][duck]amix=inputs=2:duration=first:weights=1 1[a]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", cap, "-i", voice, "-i", music,
                    "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", final], check=True)
else:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", cap, "-i", voice,
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", final], check=True)

print("done:", final, round(os.path.getsize(final) / 1e6, 1), "MB")
