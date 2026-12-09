#!/usr/bin/env python3
"""make_reel.py — two-voice dialogue reel: white cards, hard cuts, fast speech.

Prompt -> dialogue script -> two Kokoro voices -> one card per line -> ffmpeg cut.
No GPU render needed; cards are drawn with PIL, so a reel takes ~1 minute.
"""
import json
import os
import re
import subprocess
import sys
import textwrap
import urllib.request

from PIL import Image, ImageDraw, ImageFont

STUDIO = os.path.expanduser("~/video-studio")
BUILD = f"{STUDIO}/build"
OUT = f"{STUDIO}/out"
W, H = 1080, 1920
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
BG = (242, 241, 237)
INK = (14, 16, 20)
ACCENT = (240, 130, 20)
MODEL = "deepseek-v4-pro-9b"


def llm(prompt, turns):
    sysmsg = (
        "You write 9:16 dialogue explainers for Reels. Two speakers: A is curious, B is expert. "
        "Shape: hook, question-answer exchanges, one twist, payoff, CTA. "
        f"Exactly {turns} lines, alternating A/B, each 8-16 spoken words, no greetings. "
        'Return ONLY JSON: {"title": str, "lines": [{"speaker": "A"|"B", "text": str}], "cta": str}'
    )
    text = ""
    for model in (MODEL, "qwen4-35b-a3b"):
        body = {"model": model,
                "messages": [{"role": "system", "content": sysmsg},
                             {"role": "user", "content": prompt}],
                "temperature": 0.7, "max_tokens": 1200,
                "chat_template_kwargs": {"enable_thinking": False}}
        req = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions",
                                     data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                msg = json.load(r)["choices"][0]["message"]
                text = (msg.get("content") or "").strip()
        except Exception:
            text = ""
        if text:
            break
    if not text:
        raise SystemExit("reel: model returned empty content")
    from json_repair import repair_json
    for cand in ([m.group(0)] if (m := re.search(r"\{.*\}", text, re.S)) else []) + [text]:
        try:
            return json.loads(cand)
        except Exception:
            try:
                fixed = repair_json(cand)
                if isinstance(fixed, dict):
                    return fixed
                return json.loads(fixed)
            except Exception:
                continue
    raise SystemExit("reel: LLM returned unusable JSON: " + text[:300])


def card(text, speaker, path):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    big = ImageFont.truetype(FONT, 88)
    small = ImageFont.truetype(FONT, 34)

    label = "YOU" if speaker == "A" else "EXPERT"
    chip_w = int(d.textlength(label, font=small)) + 40
    d.rounded_rectangle([80, 120, 80 + chip_w, 180], radius=30,
                        fill=INK if speaker == "A" else ACCENT)
    d.text((100, 132), label, font=small,
           fill=BG if speaker == "A" else INK)

    wrapped = textwrap.fill(text.upper(), width=14)
    d.multiline_text((80, 700), wrapped, font=big, fill=INK, spacing=30)

    d.rectangle([80, 1560, 240, 1576], fill=ACCENT)
    img.save(path)


def tts(text, path, voice, speed=1.12):
    sys.path.insert(0, STUDIO)
    import soundfile as sf
    from kokoro_onnx import Kokoro

    global K
    try:
        K
    except NameError:
        K = Kokoro(f"{STUDIO}/models/kokoro-v1.0.onnx", f"{STUDIO}/models/voices-v1.0.bin")
    samples, sr = K.create(text, voice=voice, speed=speed, lang="en-us")
    sf.write(path, samples, sr)
    return len(samples) / sr


def main():
    prompt = sys.argv[1]
    turns = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    script = llm(prompt, turns)
    slug = re.sub(r"[^a-z0-9]+", "-", prompt.lower())[:36].strip("-")
    os.makedirs(BUILD, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)

    video_parts, audio_parts, audio_list = [], [], f"{BUILD}/{slug}_audio.txt"
    open(audio_list, "w").close()
    for i, line in enumerate(script["lines"]):
        if i >= turns:
            break
        wav = f"{BUILD}/{slug}_{i}.wav"
        d = tts(line["text"], wav, "af_heart" if line["speaker"] == "A" else "am_michael")
        png = f"{BUILD}/{slug}_{i}.png"
        card(line["text"], line["speaker"], png)
        dur = d + 0.10
        clip = f"{BUILD}/{slug}_{i}.mp4"
        frames = max(2, int(dur * 30))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", png, "-t", f"{dur:.3f}",
                        "-vf",
                        f"scale={round(W*1.1)}:{round(H*1.1)},"
                        f"zoompan=z='1+on*0.0012':d=1:"
                        f"x='iw/2-(iw/zoom/2)+sin(on/12)*4':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps=30,"
                        f"trim=duration={dur:.3f},"
                        f"fade=t=in:st=0:d=0.10,fade=t=out:st={max(0, dur-0.08):.3f}:d=0.08,"
                        "format=yuv420p",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", clip], check=True)
        video_parts.append(clip)
        with open(audio_list, "a") as fh:
            fh.write(f"file '{wav}'\n")

    vlist = f"{BUILD}/{slug}_video.txt"
    open(vlist, "w").write("".join(f"file '{p}'\n" for p in video_parts))
    silent = f"{BUILD}/{slug}_silent.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", vlist, "-c", "copy", silent], check=True)
    voice = f"{BUILD}/{slug}_voice.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", audio_list, "-c:a", "pcm_s16le", voice], check=True)
    final = f"{OUT}/reel-{slug}.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", voice,
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                    "-shortest", "-movflags", "+faststart", final], check=True)
    json.dump({"prompt": prompt, **script}, open(f"{OUT}/reel-{slug}.json", "w"), indent=1)
    print("done:", final, round(os.path.getsize(final) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
