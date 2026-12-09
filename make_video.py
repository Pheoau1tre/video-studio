#!/usr/bin/env python3
"""make_video.py — prompt to vertical short, fully local.

Pipeline: local LLM writes the scene script -> Flux renders one still per scene
-> Kokoro speaks each line -> ffmpeg animates stills, burns captions, muxes audio.

No paid services. Needs: llama-swap on :8080 (script), ~/.local/bin/flux-gen,
kokoro-onnx in ./venv, ffmpeg.
"""
import argparse
import hashlib
import json
import os
import shutil
import re
import subprocess
import sys
import time
import unicodedata
import urllib.request

HOME = os.path.expanduser("~")
STUDIO = f"{HOME}/video-studio"
BUILD = f"{STUDIO}/build"
OUT = f"{STUDIO}/out"
FLUX = f"{HOME}/.local/bin/flux-gen"
LLM_URL = "http://127.0.0.1:8080/v1/chat/completions"
UNLOAD_URL = "http://127.0.0.1:8080/api/models/unload"
MODEL = "qwen4-35b-a3b"
SCRIPT_MODELS = ["deepseek-v4-pro-9b", "qwen4-35b-a3b"]
FPS = 30
W, H = 1080, 1920
GAP = 0.35  # tight cut, retention pacing
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SDCLI = f"{HOME}/opt/sdcpp/sd-cli"
WAN = {
    "diffusion": f"{STUDIO}/models/wan/wan2.1_t2v_1.3B_fp16.safetensors",
    "t5": f"{STUDIO}/models/wan/umt5-xxl-encoder-Q5_K_M.gguf",
    "vae": f"{STUDIO}/models/wan/wan_2.1_vae.safetensors",
}


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def normalize_scenes(obj, n):
    """Force exactly n scenes: split the longest narration, or trim extras."""
    sc = obj.get("scenes") or []
    guard = 0
    while len(sc) < n and guard < 20:
        guard += 1
        idx = max(range(len(sc)), key=lambda i: len(str(sc[i].get("narration", "")).split()))
        words = str(sc[idx].get("narration", "")).split()
        if len(words) < 2:
            break
        mid = len(words) // 2
        a = dict(sc[idx]); b = dict(sc[idx])
        a["narration"] = " ".join(words[:mid])
        b["narration"] = " ".join(words[mid:])
        sc[idx:idx + 1] = [a, b]
    for s in sc:
        s.setdefault("render", "photoreal")
        s.setdefault("onscreen", " ".join(str(s.get("narration", "")).split()[:4]))
    obj["scenes"] = sc[:n]
    return obj


def ensure_llm():
    """Restart llama-swap if it is wedged (it wedges after repeated unload/start)."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:8080/v1/models", timeout=6) as r:
            json.load(r)
        return
    except Exception:
        pass
    try:
        subprocess.run(["systemctl", "--user", "restart", "llama-swap"], timeout=30)
        time.sleep(7)
    except Exception as exc:
        print(f"warn: llama-swap restart failed ({exc})", file=sys.stderr)


def llm_script(prompt, scenes, style="auto"):
    system = (
        "You write retention-optimised short vertical videos (TikTok/Reels/Shorts). "
        f"Style brief: {STYLE_BRIEF.get(style, STYLE_BRIEF['auto'])} "
        "Reply with ONE JSON object and nothing else. "
        'Shape: {"title": str, "description": str, "hashtags": [str], "music": str, '
        '"hook_type": str, "scenes": [{"narration": str, "visual": str, "onscreen": str, '
        '"beat": "hook"|"context"|"twist"|"payoff"|"cta"}]}. '
        f"Exactly {scenes} scenes. "
        "HOOK RULES: scene 1 is the hook. narration there is at most 8 words, no greeting, no "
        "intro, no 'in this video'. Use one of: curiosity gap, contrarian claim, concrete number, "
        "confession, or mid-story line. It must create a question the viewer needs closed. "
        "PACING: every scene 5-10 spoken words (about 2 seconds). No scene over 12 words. "
        "Each scene advances or breaks expectation; no filler and no summary sentences. "
        "The last scene is a payoff or a one-line CTA, not a recap. "
        "onscreen: 2-5 word caption in capitals, different from the narration. "
        'Each scene has "render": one of "photoreal", "cartoon2d", "cartoon3d", "chart". '
        "visual: an image prompt matching that render, no text and no letters in the image. "
        'For "chart" scenes, include "chart": {"kind": "bar"|"line", "title": str, '
        '"labels": [str], "values": [number]}. '
        "music: a short description of a background bed, or empty string if informational."
    )
    body = {
        "model": SCRIPT_MODELS[0],
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        "temperature": 0.7,
        "max_tokens": 1200,
    }
    ensure_llm()
    system_retry = system + " The previous reply could not be parsed. Return strictly valid JSON, no markdown."
    messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    obj = None
    for attempt in range(4):
        body["messages"] = messages
        body["temperature"] = 0.6 if attempt == 0 else 0.2
        req = urllib.request.Request(
            LLM_URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.load(r)
        except urllib.error.HTTPError:
            free_comfy()
            free_vram()
            if attempt == 0:
                time.sleep(4)
                continue
            if attempt == 1:
                body["model"] = SCRIPT_MODELS[1]
                ensure_llm()
                continue
            raise
        text = data["choices"][0]["message"]["content"]
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            messages = messages[:1] + [{"role": "user", "content": prompt + "\nReturn only the JSON object."}]
            continue
        raw = match.group(0)
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            try:
                from json_repair import repair_json
                obj = json.loads(repair_json(raw))
            except Exception:
                obj = None
        if obj and obj.get("scenes"):
            sc_list = obj["scenes"]
            shape_ok = len(sc_list) == scenes
            words_bad = []
            for idx, s in enumerate(sc_list):
                n = len(str(s.get("narration", "")).split())
                limit = 9 if idx == 0 else 12
                if n < 4 or n > limit:
                    words_bad.append((idx + 1, n))
            if (not shape_ok or words_bad) and attempt < 3:
                fix = f"You returned {len(sc_list)} scenes; return exactly {scenes}. "
                if words_bad:
                    fix += ("These scenes break the word budget (min 4, hook max 9, others max 12): "
                            + ", ".join(f"scene {i}={n} words" for i, n in words_bad) + ". Rewrite them.")
                messages = messages[:1] + [{"role": "user", "content": prompt},
                                           {"role": "assistant", "content": text[:2500]},
                                           {"role": "user", "content": fix + " Return only valid JSON."}]
                obj = None
                continue
            break
        messages = messages[:1] + [{"role": "user", "content": prompt},
                                   {"role": "assistant", "content": text[:2000]},
                                   {"role": "user", "content": "That was invalid JSON. Return only valid JSON, no prose."}]
    if not obj or not obj.get("scenes"):
        raise SystemExit("LLM returned unusable JSON after retry")
    if isinstance(obj, list):
        obj = {"scenes": obj}
    obj = normalize_scenes(obj, scenes)
    return obj


def unload_llm():
    try:
        req = urllib.request.Request(
            UNLOAD_URL, data=json.dumps({"model": MODEL}).encode(),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as exc:
        print(f"warn: could not unload {MODEL}: {exc}", file=sys.stderr)


_TTS_CACHE = os.path.join(os.path.expanduser("~/video-studio/build"), "tts_cache")


def tts(text, path, voice, speed):
    key = hashlib.sha1(f"{voice}|{speed}|{text}".encode()).hexdigest()[:20]
    cached = os.path.join(_TTS_CACHE, f"{key}.wav")
    if os.path.exists(cached) and os.path.getsize(cached) > 1000:
        shutil.copy(cached, path)
        import soundfile as sf
        return sf.info(path).duration
    sys.path.insert(0, STUDIO)
    import soundfile as sf
    from kokoro_onnx import Kokoro

    k = _kokoro()
    samples, sr = k.create(text, voice=voice, speed=speed, lang="en-us")
    os.makedirs(_TTS_CACHE, exist_ok=True)
    sf.write(cached, samples, sr)
    sf.write(path, samples, sr)
    return len(samples) / sr


_KOKORO = None


def _kokoro():
    global _KOKORO
    if _KOKORO is None:
        from kokoro_onnx import Kokoro

        _KOKORO = Kokoro(f"{STUDIO}/models/kokoro-v1.0.onnx", f"{STUDIO}/models/voices-v1.0.bin")
    return _KOKORO


def clean(text):
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^A-Za-z0-9 .,'!?&%-]", " ", text)
    return re.sub(r"\s+", " ", text).strip().upper()


def wrap(text, width=22):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return "\n".join(lines[:3])


_WX = {}


def transcribe_words(audio):
    """WhisperX forced alignment when available, faster-whisper otherwise."""
    try:
        import whisperx
        data_wx = whisperx.load_audio(audio)
        if "model" not in _WX:
            _WX["model"] = whisperx.load_model("base.en", device="cuda", compute_type="float16")
            _WX["align_model"], _WX["meta"] = whisperx.load_align_model(language_code="en", device="cuda")
        result = _WX["model"].transcribe(data_wx, batch_size=8)
        result = whisperx.align(result["segments"], _WX["align_model"], _WX["meta"],
                                data_wx, device="cuda")
        words = []
        for seg in result["segments"]:
            for w in seg.get("words", []):
                if w.get("start") is None:
                    continue
                token = clean(w["word"])
                if token:
                    words.append((token, float(w["start"]), float(w["end"])))
        if len(words) >= 3:
            print(f"      whisperx alignment: {len(words)} words", flush=True)
            return words
    except Exception as exc:
        print(f"warn: whisperx unavailable ({exc}); falling back", file=sys.stderr)
    return _transcribe_faster_whisper(audio)


def _transcribe_faster_whisper(audio):
    from faster_whisper import WhisperModel
    import numpy as np
    import soundfile as sf
    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    data, sr = sf.read(audio, dtype="float32")
    if data.ndim > 1:
        data = data.mean(axis=1)
    if sr != 16000:
        raise ValueError(f"expected 16k audio, got {sr}")
    segments, _ = model.transcribe(np.ascontiguousarray(data), word_timestamps=True, vad_filter=True)
    words = []
    for seg in segments:
        for w in seg.words or []:
            token = clean(w.word)
            if token:
                words.append((token, w.start, w.end))
    return words


def write_ass_words(path, words, accent="&H0000D7FF", width=None, height=None, fontsize=62, margin_v=430, alignment=2, box=False):
    border = 3 if box else 1
    outline = 14 if box else 5
    back = "&H99000000" if box else "&H80000000"
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width or W}
PlayResY: {height or H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,DejaVu Sans,{fontsize},&H00FFFFFF,{accent},&H00000000,{back},-1,0,0,0,100,100,1,0,{border},{outline},2,{alignment},90,90,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    groups, cur = [], []
    for w in words:
        if cur and (w[1] - cur[-1][2] > 0.30 or len(cur) >= 3 or len(" ".join(x[0] for x in cur + [w])) > 16):
            groups.append(cur); cur = []
        cur.append(w)
    if cur:
        groups.append(cur)

    lines = [head]
    for idx, g in enumerate(groups):
        start = g[0][1]
        if idx + 1 < len(groups):
            end = min(groups[idx + 1][0][1], g[-1][2] + 1.5)
        else:
            end = g[-1][2] + 0.6
        parts = []
        for i, (token, ws, we) in enumerate(g):
            dur = max(1, int(round((we - ws) * 100)))
            parts.append(f"{{\\kf{dur}}}{token}")
        text = " ".join(parts)
        lines.append(f"Dialogue: 0,{fmt(start)},{fmt(end)},Caption,,0,0,0,,{{\\fad(80,80)}}{text}\n")
    with open(path, "w") as fh:
        fh.write("".join(lines))


def write_ass(path, captions, durs):
    border = 3 if box else 1
    outline = 14 if box else 5
    back = "&H99000000" if box else "&H80000000"
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width or W}
PlayResY: {height or H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,DejaVu Sans,62,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,70,70,300,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    t = 0.0
    lines = [head]
    for cap, d in zip(captions, durs):
        start, end = t, t + d
        lines.append(f"Dialogue: 0,{fmt(start)},{fmt(end)},Caption,,0,0,0,,{{\\fad(180,180)}}{cap}\n")
        t = end
    with open(path, "w") as fh:
        fh.write("".join(lines))


def fmt(seconds):
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


STYLE_SUFFIX = {
    "photoreal": "photorealistic, cinematic lighting, 35mm, natural detail",
    "cartoon2d": "flat vector 2D cartoon illustration, THICK black outlines, flat solid colours, no gradients, no text",
    "cartoon3d": "stylised 3D cartoon render, Pixar-like character design, soft studio lighting, no text",
}
STYLE_PREFIX = {
    "photoreal": "",
    "cartoon2d": "2D cartoon illustration:",
    "cartoon3d": "3D cartoon render:",
}
PHOTO_TERMS = re.compile(r"photorealistic|photoreal|cinematic|35mm|photograph|photographic|realistic|hyperreal", re.I)

STYLE_BRIEF = {
    "photoreal": "cinematic documentary. Concrete, sensory, no hype.",
    "cartoon2d": "playful flat 2D cartoon. Simple words, visual gags, warm tone.",
    "cartoon3d": "3D cartoon story. Character-driven, gentle humour, clear beats.",
    "explainer": "numbers-driven explainer. One claim per scene, concrete values.",
    "wan": "moody cinematic b-roll. Few words, atmosphere over explanation.",
    "auto": "energetic short-form explainer with a curiosity hook.",
}


def render_chart(spec, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels = [str(x)[:18] for x in spec.get("labels", [])][:8]
    values = [float(x) for x in spec.get("values", [])][:8]
    if not labels or not values:
        raise ValueError("chart spec needs labels and values")
    fig, ax = plt.subplots(figsize=(10.8, 19.2), dpi=100)
    fig.subplots_adjust(left=0.20, right=0.88, top=0.86, bottom=0.17)
    top = max(values) * 1.18 if values else 1
    ax.set_ylim(0, top)
    fig.patch.set_facecolor("#0b0f14")
    ax.set_facecolor("#0b0f14")
    if spec.get("kind") == "line":
        ax.plot(labels, values, color="#4cc9f0", linewidth=6, marker="o", markersize=12)
        ax.fill_between(range(len(values)), values, color="#4cc9f0", alpha=0.15)
        for x, v in enumerate(values):
            ax.annotate(f"{v:g}", (x, v), textcoords="offset points", xytext=(0, 22),
                        ha="center", color="white", fontsize=26, fontweight="bold")
    else:
        bars = ax.bar(labels, values, color="#4cc9f0", width=0.6)
        for b, v in zip(bars, values):
            ax.text(b.get_x() + b.get_width() / 2, v, f"{v:g}", ha="center", va="bottom",
                    color="white", fontsize=30, fontweight="bold")
    ax.set_title(spec.get("title", ""), color="white", fontsize=38, fontweight="bold", pad=28)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(colors="white", labelsize=28)
    ax.grid(axis="y", color="#233042", linewidth=1.5)
    plt.tight_layout()
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)


COMFY_URL = "http://127.0.0.1:8188"


def free_comfy():
    try:
        req = urllib.request.Request(COMFY_URL + "/free",
            data=json.dumps({"unload_models": True, "free_memory": True}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, timeout=15).read()
    except Exception:
        pass


def free_vram():
    for m in ("qwen4-35b-a3b", "nemotron-3.5-bolt", "deepseek-v4-pro-9b"):
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:8080/api/models/unload",
                data=json.dumps({"model": m}).encode(), method="POST",
                headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10).read()
        except Exception:
            pass


def comfy_wan(prompt, dur, out):
    """Wan 1.3B text-to-video through the local ComfyUI API."""
    frames = min(81, max(17, int(round((dur * 16) / 4)) * 4 + 1))
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.1_t2v_1.3B_fp16.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoaderGGUF", "inputs": {"clip_name": "umt5-xxl-encoder-Q5_K_M.gguf", "type": "wan"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["2", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": "blurry, low quality, watermark, text", "clip": ["2", 0]}},
        "6": {"class_type": "EmptyHunyuanLatentVideo", "inputs": {"width": 480, "height": 832, "length": frames, "batch_size": 1}},
        "7": {"class_type": "ModelSamplingSD3", "inputs": {"shift": 8.0, "model": ["1", 0]}},
        "8": {"class_type": "KSampler", "inputs": {"seed": 42, "steps": 20, "cfg": 6.0, "sampler_name": "euler",
                                                   "scheduler": "simple", "denoise": 1.0, "model": ["7", 0],
                                                   "positive": ["4", 0], "negative": ["5", 0], "latent_image": ["6", 0]}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
        "10": {"class_type": "SaveWEBM", "inputs": {"images": ["9", 0], "filename_prefix": "wan_vs", "codec": "vp9", "fps": 16, "crf": 30}},
    }
    req = urllib.request.Request(COMFY_URL + "/prompt", data=json.dumps({"prompt": wf, "client_id": "video-studio"}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            pid = json.load(r)["prompt_id"]
    except urllib.error.HTTPError as exc:
        print("comfy /prompt error: " + exc.read().decode()[:600], flush=True)
        raise
    deadline = time.time() + 1500
    name = None
    while time.time() < deadline:
        time.sleep(4)
        try:
            with urllib.request.urlopen(f"{COMFY_URL}/history/{pid}", timeout=15) as r:
                hist = json.load(r)
        except Exception:
            continue
        if pid in hist:
            outs = hist[pid].get("outputs", {})
            for node in outs.values():
                for img in node.get("images", []):
                    if img.get("filename", "").endswith(".webm"):
                        name = img["filename"]
                        break
                if name:
                    break
            if name:
                break
    if not name:
        try:
            with urllib.request.urlopen(f"{COMFY_URL}/history?max_items=20", timeout=20) as r:
                hist = json.load(r)
            outs = hist.get(pid, {}).get("outputs", {})
            for node in outs.values():
                for key in ("images", "gifs"):
                    for img in node.get(key, []) or []:
                        fn = img.get("filename", "")
                        if fn.endswith((".webm", ".mp4")):
                            name = fn
                            break
        except Exception:
            pass
    if not name:
        raise RuntimeError("comfyui: no output produced")
    src = os.path.join(HOME, "opt/ComfyUI/output", name)
    vf = (f"scale={W*1.2}:{H*1.2}:force_original_aspect_ratio=increase,"
          f"crop={W*1.2}:{H*1.2},scale={W}:{H},fps={FPS},"
          f"fade=t=in:st=0:d=0.3,fade=t=out:st={max(0,dur-0.3):.3f}:d=0.3,format=yuv420p")
    run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-i", src,
         "-t", f"{dur:.3f}", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "20", out])
    os.remove(src)
    free_comfy()


def blender_scene(asset, dur, out):
    """Headless Blender orbit around a GLB/Blend asset, encoded to a clip."""
    frames = max(12, int(round(dur * 12)))
    framedir = f"{BUILD}/b3d"
    if os.path.isdir(framedir):
        import shutil as _sh
        _sh.rmtree(framedir)
    run(["blender", "-b", "--python", f"{STUDIO}/render_3d.py", "--",
         asset, framedir, str(frames), f"{dur:.2f}"])
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},format=yuv420p"
    run(["ffmpeg", "-y", "-v", "error", "-framerate", "12", "-i", f"{framedir}/frame_%04d.png",
         "-t", f"{dur:.3f}", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "20", out])


def wan_scene(prompt, dur, out):
    """Generate a short AI-motion clip with Wan 1.3B, portrait, then fit to the frame."""
    free_vram()
    try:
        comfy_wan(prompt, dur, out)
        return
    except Exception as exc:
        print(f"      warn: comfyui path failed ({exc}); sd-cli fallback", flush=True)
    frames = min(81, max(17, int(round((dur * 16) / 4)) * 4 + 1))
    raw = f"{BUILD}/wan-raw.mp4"
    run([SDCLI, "-M", "vid_gen",
         "--diffusion-model", WAN["diffusion"], "--t5xxl", WAN["t5"],
         "--vae", WAN["vae"], "--vae-format", "wan",
         "-p", prompt, "--video-frames", str(frames), "--fps", "16",
         "--width", "480", "--height", "832", "--steps", "20", "--cfg-scale", "6",
         "-o", raw, "--max-vram", "6"])
    vf = (f"scale={W*1.2}:{H*1.2}:force_original_aspect_ratio=increase,"
          f"crop={W*1.2}:{H*1.2},scale={W}:{H},fps={FPS},"
          f"fade=t=in:st=0:d=0.3,fade=t=out:st={max(0,dur-0.3):.3f}:d=0.3,format=yuv420p")
    run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-i", raw,
         "-t", f"{dur:.3f}", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "20", out])


def scene_clip(img, txtfile, dur, out, zoom=True):
    if zoom:
        ow, oh = int(W*1.15), int(H*1.15)
        vf = (
            f"scale={ow}:{oh}:force_original_aspect_ratio=increase,"
            f"crop={ow}:{oh},"
            f"zoompan=z='min(zoom+0.0007,1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={int(dur*FPS)}:s={W}x{H}:fps={FPS},"
            f"fade=t=in:st=0:d=0.3,fade=t=out:st={max(0,dur-0.3):.3f}:d=0.3,"
            f"format=yuv420p"
        )
    else:
        vf = (
            f"scale={W}:{H},fps={FPS},"
            f"fade=t=in:st=0:d=0.3,fade=t=out:st={max(0,dur-0.3):.3f}:d=0.3,"
            f"format=yuv420p"
        )
    run([
        "ffmpeg", "-y", "-loop", "1", "-i", img, "-t", f"{dur:.3f}",
        "-vf", vf, "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "20", "-pix_fmt", "yuv420p", out,
    ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt")
    ap.add_argument("--scenes", type=int, default=5)
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=4242)
    ap.add_argument("--out", default="")
    ap.add_argument("--name", default="")
    ap.add_argument("--no-music", action="store_true")
    ap.add_argument("--allow-wan", action="store_true")
    ap.add_argument("--asset", default="", help="GLB/Blend asset for the 3d renderer")
    ap.add_argument("--style", default="auto", help="auto|photoreal|cartoon2d|cartoon3d|explainer")
    args = ap.parse_args()

    os.makedirs(BUILD, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    tag = args.name or re.sub(r"[^a-z0-9]+", "-", args.prompt.lower())[:40].strip("-")
    final = args.out or f"{OUT}/{tag}.mp4"

    print(f"[1/5] script via {MODEL}", flush=True)
    free_comfy()
    script = llm_script(args.prompt, args.scenes, args.style)
    if args.style == "wan" and args.allow_wan:
        for sc in script["scenes"]:
            sc["render"] = "wan"
    if args.style in ("photoreal", "cartoon2d", "cartoon3d"):
        for sc in script["scenes"]:
            sc["render"] = args.style
    elif args.style == "explainer":
        for sc in script["scenes"]:
            if not (sc.get("chart") or {}).get("values"):
                sc["render"] = "cartoon3d"
    unload_llm()
    scenes = script["scenes"]
    print(f"      {len(scenes)} scenes: {script.get('title','')}", flush=True)

    clips, audios, durs, captions = [], [], [], []
    audio_list = f"{BUILD}/audio.txt"
    with open(audio_list, "w") as al:
        for i, sc in enumerate(scenes):
            render = sc.get("render", "photoreal")
            print(f"[2/5] scene {i+1}/{len(scenes)} [{render}]: {sc.get('visual','')[:55]}", flush=True)
            img = f"{BUILD}/scene{i}.png"
            wan_mode = render == "wan" and args.allow_wan
            chart_ok = False
            if wan_mode:
                print("      wan (this takes a few minutes)", flush=True)
            elif render == "chart":
                try:
                    render_chart(sc.get("chart") or {}, img)
                    chart_ok = True
                except Exception as exc:
                    print(f"      warn: chart fallback ({exc})", flush=True)
            if not chart_ok and not wan_mode:
                style = render if render in STYLE_SUFFIX else "photoreal"
                base = sc.get("visual", "")
                if style != "photoreal":
                    base = PHOTO_TERMS.sub("", base)
                prompt = (STYLE_PREFIX.get(style, "") + " " + base).strip(" ,") + ", " + STYLE_SUFFIX[style]
                run([FLUX, prompt, "--width", "768", "--height", "1344",
                     "--seed", str(args.seed + i), "-o", img, "--max-vram", "6"])

            print(f"[3/5] voice {i+1}/{len(scenes)}", flush=True)
            wav = f"{BUILD}/voice{i}.wav"
            speed = args.speed * (1.06 if i == 0 else 1.0)
            d = tts(sc["narration"], wav, args.voice, speed)
            durs.append(d + GAP)

            captions.append(clean(sc.get("onscreen") or sc["narration"][:40]))
            clip = f"{BUILD}/clip{i}.mp4"
            clip_dur = d + GAP
            if args.style == "3d" and args.asset:
                blender_scene(args.asset, clip_dur, clip)
            elif wan_mode:
                wan_scene(sc.get("visual", ""), clip_dur, clip)
            else:
                scene_clip(img, "", clip_dur, clip, zoom=(render != "chart"))
            clips.append(clip)

            # pad audio to the clip duration so concat stays in sync
            pad = f"{BUILD}/voice{i}-pad.wav"
            run(["ffmpeg", "-y", "-i", wav, "-af",
                 f"apad=pad_dur={GAP:.3f},atrim=0:{clip_dur:.3f}",
                 "-ar", "48000", "-ac", "2", pad])
            audios.append(pad)
            al.write(f"file '{pad}'\n")

    print("[4/5] concat", flush=True)
    vlist = f"{BUILD}/video.txt"
    with open(vlist, "w") as fh:
        for c in clips:
            fh.write(f"file '{c}'\n")
    voice = f"{BUILD}/voice.wav"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", audio_list,
         "-c:a", "pcm_s16le", voice])
    subs = f"{BUILD}/subs.ass"
    voice_pre = f"{BUILD}/voice16k.wav"
    try:
        run(["ffmpeg", "-y", "-v", "error", "-i", f"{BUILD}/voice.wav", "-ar", "16000", "-ac", "1", voice_pre])
        words = transcribe_words(voice_pre)
        if len(words) >= 3:
            write_ass_words(subs, words)
            print(f"      word captions: {len(words)} words", flush=True)
        else:
            write_ass(subs, captions, durs)
    except Exception as exc:
        print(f"warn: word captions failed ({exc}); scene captions", file=sys.stderr)
        write_ass(subs, captions, durs)
    silent = f"{BUILD}/video.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", vlist,
         "-vf", f"subtitles={subs}:fontsdir=/usr/share/fonts/truetype/dejavu",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-pix_fmt", "yuv420p", silent])
    music_path = f"{BUILD}/music.wav"
    music_prompt = (script.get("music") or "").strip()
    if music_prompt and not args.no_music:
        print(f"[music] {music_prompt[:60]}", flush=True)
        try:
            run([sys.executable, f"{STUDIO}/gen_music.py", music_prompt, f"{sum(durs):.1f}", music_path])
        except Exception as exc:
            print(f"warn: music failed ({exc})", file=sys.stderr)

    print("[5/5] mux", flush=True)
    if os.path.exists(music_path) and os.path.getsize(music_path) > 1000:
        fc = ("[2:a]volume=0.22[m];[m][1:a]sidechaincompress=threshold=0.04:ratio=9"
              ":attack=15:release=350[duck];[1:a][duck]amix=inputs=2:duration=first:weights=1 1[a]")
        run(["ffmpeg", "-y", "-i", silent, "-i", voice, "-i", music_path,
             "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-shortest", "-movflags", "+faststart", final])
    else:
        run(["ffmpeg", "-y", "-i", silent, "-i", voice,
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-shortest", "-movflags", "+faststart", final])

    try:
        json.dump({
            "scenes": scenes,
            "durations": durs,
            "captions": captions,
            "words": words if 'words' in locals() else [],
            "music": music_prompt,
            "voice": voice,
            "fps": FPS,
            "width": W,
            "height": H,
        }, open(f"{BUILD}/plan.json", "w"), indent=1)
    except Exception as exc:
        print(f"warn: plan.json not written ({exc})", file=sys.stderr)

    meta = {
        "prompt": args.prompt,
        "music": script.get("music", ""),
        "title": script.get("title", tag),
        "description": script.get("description", ""),
        "hashtags": script.get("hashtags", []),
        "voice": args.voice,
        "duration_s": round(sum(durs), 1),
        "scenes": scenes,
    }
    with open(f"{OUT}/{tag}.json", "w") as fh:
        json.dump(meta, fh, indent=2)
    with open(f"{OUT}/{tag}.txt", "w") as fh:
        fh.write(f"{meta['title']}\n\n{meta['description']}\n\n{' '.join(meta['hashtags'])}\n")

    size = os.path.getsize(final) / 1e6
    print(f"done: {final} ({size:.1f} MB, {sum(durs):.1f}s)", flush=True)


if __name__ == "__main__":
    main()
