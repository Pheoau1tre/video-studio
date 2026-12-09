#!/usr/bin/env python3
"""make_overlay.py — per-frame 2D annotation overlay from Blender camera projections.

Draws dark chips with labels and leader lines + arrowheads that point at the
projected part position for every frame, so annotations always track the model.
Supports 16:9 and 9:16 by reading width/height from proj.json. During a camera
close-up it annotates the focused part only; during the explode it annotates all.
"""
import json
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

import json as _json
try:
    _STYLE = _json.load(open(os.path.expanduser("~/video-studio/style.json")))
except Exception:
    _STYLE = {}
FONT_PATH = _STYLE.get("fonts", {}).get("file_bold",
                                        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
ACCENT = tuple(_STYLE.get("palette", {}).get("gold_rgb", [255, 198, 46]))

# label -> (side, fixed y as fraction of height)
LABELS = {
    "FLYWHEEL": ("left", 0.48),
    "PISTONS x4": ("left", 0.28),
    "CYLINDER BLOCK": ("right", 0.18),
    "CRANKSHAFT": ("right", 0.59),
    "HEAD + VALVE COVER": ("right", 0.08),
}
MARGIN_FRAC = 0.111
PAD_FRAC = 0.012


def main():
    proj_path = sys.argv[1]
    outdir = sys.argv[2]
    data = json.load(open(proj_path))
    frames = data["frames"]
    proj = data["proj"]
    W = data.get("width", 1920)
    H = data.get("height", 1080)
    unit = min(W, H)
    font = ImageFont.truetype(FONT_PATH, max(20, round(unit * 0.030)))
    margin = round(unit * MARGIN_FRAC)
    pad = round(unit * PAD_FRAC)
    os.makedirs(outdir, exist_ok=True)
    start = int(frames * 0.6)
    fade = 12
    if data.get("labels"):
        LABELS.clear()
        for name, side, yfrac in data["labels"]:
            LABELS[name] = (side, yfrac)

    def chip(d, text, side, y, alpha):
        w = int(d.textlength(text, font=font)) + pad * 2
        h = round(unit * 0.055)
        x = margin if side == "left" else W - margin - w
        d.rounded_rectangle([x, y, x + w, y + h], radius=8,
                            fill=(8, 12, 20, int(205 * alpha)),
                            outline=(*ACCENT, int(230 * alpha)), width=2)
        d.text((x + pad, y + round(h * 0.17)), text, font=font,
               fill=(255, 255, 255, int(255 * alpha)))
        cx = x + w if side == "left" else x
        return (cx, y + h // 2)

    def arrow(d, startp, endp, alpha):
        col = (*ACCENT, int(240 * alpha))
        d.line([startp, endp], fill=col, width=max(3, round(unit * 0.0037)))
        ang = math.atan2(endp[1] - startp[1], endp[0] - startp[0])
        size = round(unit * 0.015)
        p2 = (endp[0] - size * math.cos(ang - 0.4), endp[1] - size * math.sin(ang - 0.4))
        p3 = (endp[0] - size * math.cos(ang + 0.4), endp[1] - size * math.sin(ang + 0.4))
        d.polygon([tuple(endp), p2, p3], fill=col)
        r = max(4, round(unit * 0.0046))
        d.ellipse([endp[0] - r, endp[1] - r, endp[0] + r, endp[1] + r], fill=col)

    for i in range(frames):
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        frame = proj[i]
        focus = frame.get("_focus") or ""
        if i >= start:
            alpha = min(1.0, (i - start) / fade)
            wanted = list(LABELS.items())
        elif focus:
            alpha = min(1.0, float(frame.get("_fw", 0)))
            if focus not in LABELS:
                img.save(os.path.join(outdir, f"frame_{i:04d}.png"))
                continue
            wanted = [(focus, LABELS[focus])]
        else:
            img.save(os.path.join(outdir, f"frame_{i:04d}.png"))
            continue

        d = ImageDraw.Draw(img)
        for name, (side, yfrac) in wanted:
            pt = frame.get(name)
            if not pt:
                continue
            tx, ty = pt[0] * W, pt[1] * H
            if not (0 <= tx <= W and 0 <= ty <= H):
                continue
            if len(wanted) == 1:
                side = "right" if tx < W * 0.5 else "left"
            anchor = chip(d, name, side, round(yfrac * H), alpha)
            arrow(d, anchor, (tx, ty), alpha)
        img.save(os.path.join(outdir, f"frame_{i:04d}.png"))

    print(f"overlay written: {outdir} ({frames} frames, {W}x{H}, start {start})")


if __name__ == "__main__":
    main()
