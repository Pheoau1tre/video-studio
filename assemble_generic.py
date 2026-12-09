#!/usr/bin/env python3
"""assemble_generic.py — voice + whisperx captions + music over a rendered frame dir.

usage: assemble_generic.py <plan.json>
plan: {"name","frames_dir","lines":[...],"width","height","fontsize","margin_v","alignment","music"}
"""
import json
import math
import os
import subprocess
import sys

sys.path.insert(0, os.path.expanduser("~/video-studio"))
import make_video as mv

plan = json.load(open(sys.argv[1]))
name = plan["name"]
frames_dir = plan["frames_dir"]
lines = plan["lines"]
W = plan.get("width", 1920)
H = plan.get("height", 1080)
BUILD, OUT = mv.BUILD, mv.OUT
os.makedirs(OUT, exist_ok=True)

mv.free_comfy()
mv.free_vram()

voice_parts = []
for i, line in enumerate(lines):
    wav = f"{BUILD}/{name}_v{i}.wav"
    d = mv.tts(line, wav, plan.get("voice", "af_heart"), 1.03)
    voice_parts.append((wav, d))
    print(f"line {i}: {d:.2f}s")

listing = f"{BUILD}/{name}_audio.txt"
with open(listing, "w") as fh:
    for i, (wav, d) in enumerate(voice_parts):
        pad = f"{BUILD}/{name}_v{i}-pad.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-af",
                        "apad=pad_dur=0.32", "-ar", "48000", "-ac", "2", pad], check=True)
        fh.write(f"file '{pad}'\n")
voice = f"{BUILD}/{name}_voice.wav"
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                "-i", listing, "-c:a", "pcm_s16le", voice], check=True)

subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", voice, "-ar", "16000", "-ac", "1",
                f"{BUILD}/{name}_16k.wav"], check=True)
words = mv.transcribe_words(f"{BUILD}/{name}_16k.wav")
print("words:", len(words))
mv.write_ass_words(f"{BUILD}/{name}.ass", words, width=W, height=H,
                   fontsize=plan.get("fontsize", 56), margin_v=plan.get("margin_v", 80),
                   alignment=plan.get("alignment", 8), box=True)

n = len([f for f in os.listdir(frames_dir) if f.endswith(".png")])
fps = plan.get("fps", 24)
silent = f"{BUILD}/{name}_silent.mp4"
subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(fps),
                "-i", f"{frames_dir}/frame_%04d.png", "-vf", f"scale={W}:{H},format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", silent], check=True)
cap = f"{BUILD}/{name}_cap.mp4"
subs = f"subtitles={BUILD}/{name}.ass:fontsdir=/usr/share/fonts/truetype/dejavu"
ov = plan.get("overlay_dir")
if ov:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", silent,
                    "-framerate", str(fps), "-i", f"{ov}/frame_%04d.png",
                    "-filter_complex",
                    f"[0:v][1:v]overlay=0:0:format=auto[v];[v]{subs}[vo]",
                    "-map", "[vo]", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "19", "-pix_fmt", "yuv420p", cap], check=True)
else:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-vf", subs,
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", cap], check=True)

music = f"{BUILD}/{name}_music.wav"
if plan.get("music"):
    subprocess.run([sys.executable, f"{mv.STUDIO}/gen_music.py", plan["music"],
                    str(n / fps), music], check=False, capture_output=True)

final = f"{OUT}/{name}.mp4"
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
