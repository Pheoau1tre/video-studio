#!/usr/bin/env python3
"""gen_music.py — local background music with MusicGen small (no cloud)."""
import argparse
import os
import sys

MODEL_DIR = os.path.expanduser("~/video-studio/models/musicgen")
SR = 32000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt")
    ap.add_argument("duration", type=float)
    ap.add_argument("out")
    ap.add_argument("--guidance", type=float, default=3.0)
    args = ap.parse_args()

    import numpy as np
    import scipy.io.wavfile as wav
    import torch
    from transformers import AutoProcessor, MusicgenForConditionalGeneration

    if not torch.cuda.is_available():
        raise SystemExit("CUDA not available")

    model = MusicgenForConditionalGeneration.from_pretrained(
        MODEL_DIR, local_files_only=True, torch_dtype=torch.float16
    ).to("cuda")
    processor = AutoProcessor.from_pretrained(MODEL_DIR, local_files_only=True)

    tokens = min(1500, max(64, int(args.duration * 50)))
    inputs = processor(text=[args.prompt], padding=True, return_tensors="pt").to("cuda")
    with torch.no_grad():
        audio = model.generate(
            **inputs,
            max_new_tokens=tokens,
            do_sample=True,
            guidance_scale=args.guidance,
        )
    data = audio[0, 0].float().cpu().numpy()
    data = np.clip(data, -1.0, 1.0)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    wav.write(args.out, SR, (data * 32767).astype(np.int16))
    print(f"music: {args.out} {len(data)/SR:.1f}s {sys.argv[3]}")


if __name__ == "__main__":
    main()
