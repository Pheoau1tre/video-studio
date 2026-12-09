#!/usr/bin/env python3
"""make_flow_overlay.py — 2D labels and step caption for the vertical flow.

Reads proj.json written by blender_flow.py (projected node centers per frame)
and draws: a chip above each visible node, the active one filled yellow, and the
step caption at the top. Keeps text out of the 3D scene, so arrows and boxes can
never cross a glyph.
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
NAMES = ["DEVICE", "RESOLVER", "ROOT", "TLD SERVERS", "AUTHORITATIVE"]


def main():
    proj_path, outdir = sys.argv[1], sys.argv[2]
    data = json.load(open(proj_path))
    W, H = data["width"], data["height"]
    frames = data["frames_data"]
    unit = min(W, H)
    label_font = ImageFont.truetype(FONT_PATH, max(18, round(unit * 0.028)))
    step_font = ImageFont.truetype(FONT_PATH, max(22, round(unit * 0.032)))
    margin = 120 if W < H else 96
    pad = round(unit * 0.012)
    os.makedirs(outdir, exist_ok=True)

    def chip(d, text, cx, bottom, active):
        bottom = min(bottom, int(H * 0.86))
        w = int(d.textlength(text, font=label_font)) + pad * 2
        h = round(unit * 0.052)
        x = min(max(margin, cx - w / 2), W - margin - w)
        y = bottom - h
        if active:
            d.rounded_rectangle([x, y, x + w, y + h], radius=8,
                                fill=(255, 198, 46, 255), outline=(255, 224, 130, 255), width=2)
            col = (14, 16, 20, 255)
        else:
            d.rounded_rectangle([x, y, x + w, y + h], radius=8,
                                fill=(8, 12, 20, 215), outline=(120, 132, 150, 255), width=2)
            col = (222, 228, 236, 255)
        d.text((x + pad, y + round(h * 0.17)), text, font=label_font, fill=col)

    for i, fr in enumerate(frames):
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for n, (cx, cy, tx, ty) in enumerate(fr["nodes"]):
            if not (-0.02 <= cx <= 1.02 and 0.02 <= ty <= 0.98):
                continue
            chip(d, NAMES[n], cx * W, ty * H - round(unit * 0.012), n == fr["active"])
        band = round(unit * 0.105)
        for k in range(band):
            a = int(150 * (1 - k / band))
            d.line([(0, k), (W, k)], fill=(6, 9, 16, a))
        step = fr["step"]
        tw = d.textlength(step, font=step_font)
        if tw > W - 2 * margin:
            scale = (W - 2 * margin) / tw
            f2 = ImageFont.truetype(FONT_PATH, max(16, int(step_font.size * scale)))
            tw = W - 2 * margin
        else:
            f2 = step_font
        d.text(((W - tw) / 2, round(unit * 0.115)), step, font=f2,
               fill=(255, 198, 46, 255), stroke_width=2, stroke_fill=(6, 9, 16, 255))
        img.save(os.path.join(outdir, f"frame_{i:04d}.png"))
    print(f"flow overlay: {outdir} ({len(frames)} frames, {W}x{H})")


if __name__ == "__main__":
    main()
