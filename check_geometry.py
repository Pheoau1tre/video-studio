#!/usr/bin/env python3
"""check_geometry.py — geometry gates read from the built composition.

Parses hf/<name>/index.html and checks the real animated geometry:
  - Frame edges: no rig limb leaves 1080x1920 (static + tween targets)
  - Safe zones: no limb in bottom 250px or outside 120px side margins
  - Caption clearance: no limb overlaps caption band (y 1480-1650); feet end 40px above it
  - Hip joint: each hip point lies inside the torso capsule bottom
  - Knee bow: standing knee lateral offset <= 25% of leg length

Props inside `<g id="prop_*">` are checked against caption band + side margins only.

usage: check_geometry.py hf/<name>/index.html [--margin 4]
"""
import re
import sys


def main():
    html = open(sys.argv[1]).read()
    margin = int(sys.argv[sys.argv.index("--margin") + 1]) if "--margin" in sys.argv else 4

    W, H = 1080, 1920
    m = re.search(r'data-width="(\d+)" data-height="(\d+)"', html)
    if m:
        W, H = int(m.group(1)), int(m.group(2))

    CAPTION_TOP, CAPTION_BOT = 1480, 1650
    BOTTOM_ZONE = H - 250          # 1670
    SIDE_MARGIN = 120
    FEET_CLEARANCE = 40

    fails = []
    points = []  # (label, x, y, kind)

    def add(label, x, y, kind="static"):
        points.append((label, float(x), float(y), kind))

    # ---- Static rig geometry from <g id="fig"> block ----
    fig_block = re.search(r'<g id="fig">(.*?)</g>', html, re.DOTALL)
    fig_html = fig_block.group(1) if fig_block else html

    for tag in re.findall(r'<line id="([^"]+)"[^>]*>', fig_html):
        lid = tag
        full = re.search(rf'<line id="{lid}"[^>]*>', fig_html).group(0)
        vals = {}
        for a in ("x1", "y1", "x2", "y2"):
            v = re.search(rf'{a}="(-?[0-9.]+)"', full)
            vals[a] = float(v.group(1)) if v else 0.0
        add(f"{lid}:x1", vals["x1"], vals["y1"], "static")
        add(f"{lid}:x2", vals["x2"], vals["y2"], "static")

    for tag in re.findall(r'<circle id="([^"]+)"[^>]*>', fig_html):
        cid = tag
        full = re.search(rf'<circle id="{cid}"[^>]*>', fig_html).group(0)
        cx = re.search(r'cx="(-?[0-9.]+)"', full)
        cy = re.search(r'cy="(-?[0-9.]+)"', full)
        if cx and cy:
            add(f"{cid}:cx", float(cx.group(1)), float(cy.group(1)), "static")

    # ---- Tween targets from GSAP attr:{x1..y2} blocks ----
    # Pattern: tl.to("#uarmL", {attr:{x1:.., y1:.., x2:.., y2:..}, duration:.., ...})
    tw = []
    for rid in ("uarmL", "farmL", "uarmR", "farmR", "ulegL", "flegL", "ulegR", "flegR"):
        pattern = '#' + re.escape(rid) + '",\\s*\\{attr:\\{([^}]+)\\},'
        for m in re.finditer(pattern, html):
            tw.append((rid, m.group(1)))
    for lid, attrs in tw:
        pairs = dict(re.findall(r'(x1|y1|x2|y2|cx|cy):\s*([0-9.]+)', attrs))
        if "x2" in pairs and "y2" in pairs:
            add(f"tween:{lid}:x2y2", float(pairs["x2"]), float(pairs["y2"]), "tween")
        if "cx" in pairs and "cy" in pairs:
            add(f"tween:{lid}:cxcy", float(pairs["cx"]), float(pairs["cy"]), "tween")

    # ---- Props: check caption band + side margins (apply translate offset) ----
    for ptag in re.finditer(
        r'<g id="prop_([^"]+)"[^>]*transform="translate\(([0-9.]+),([0-9.]+)\)"', html
    ):
        pname, tx, ty = ptag.group(1), float(ptag.group(2)), float(ptag.group(3))
        # Prop groups have no nested <g>; find the first closing </g>
        end = html.find("</g>", ptag.end())
        if end < 0:
            continue
        pgroup = html[ptag.end():end]
        for etag in re.finditer(r'<(circle|rect|line)[^>]*>', pgroup):
            efull = etag.group(0)
            x_attr = re.search(r'(?:cx|x1|x)="(-?[0-9.]+)"', efull)
            y_attr = re.search(r'(?:cy|y1|y)="(-?[0-9.]+)"', efull)
            if x_attr and y_attr:
                add(f"prop:{pname}", float(x_attr.group(1)) + tx, float(y_attr.group(1)) + ty, "static")

    # ---- Frame edges ----
    for label, x, y, kind in points:
        if not (margin <= x <= W - margin and margin <= y <= H - margin):
            fails.append(f"FRAME EDGE: {label} ({kind}) at ({x:.0f},{y:.0f}) outside {W}x{H}")

    # ---- Safe zones ----
    for label, x, y, kind in points:
        if y > BOTTOM_ZONE:
            fails.append(f"SAFE ZONE: {label} ({kind}) at y={y:.0f} in bottom 250px (>1670)")
        if x < SIDE_MARGIN or x > W - SIDE_MARGIN:
            fails.append(f"SAFE ZONE: {label} ({kind}) at x={x:.0f} outside 120px side margins")

    # ---- Caption clearance ----
    for label, x, y, kind in points:
        if CAPTION_TOP <= y <= CAPTION_BOT:
            fails.append(f"CAPTION OVERLAP: {label} ({kind}) at ({x:.0f},{y:.0f}) inside caption band 1480-1650")

    # Feet must end 40px above caption top (y <= 1440)
    foot_points = [(x, y) for l, x, y, k in points if "fleg" in l and ":x2" in l]
    if foot_points:
        max_foot_y = max(y for _, y in foot_points)
        if max_foot_y > CAPTION_TOP - FEET_CLEARANCE:
            fails.append(f"FEET CLEARANCE: lowest foot at y={max_foot_y:.0f}, must be <= {CAPTION_TOP - FEET_CLEARANCE}")

    # ---- Hip joint inside torso capsule bottom ----
    hip_points = [(x, y) for l, x, y, k in points if "uleg" in l and ":x1" in l]
    for x, y in hip_points:
        if abs(x - 540) > 14 or y < 1100 or y > 1130:
            fails.append(f"HIP JOINT: hip at ({x:.0f},{y:.0f}) not inside torso capsule bottom (x~540, y~1120)")

    # ---- Knee bow: standing knee lateral offset <= 25% of leg length (~65px) ----
    knee_points = [(x, y) for l, x, y, k in points if ("uleg" in l and ":x2" in l) or "fleg" in l and ":x1" in l]
    seen = set()
    for x, y in knee_points:
        key = (round(x), round(y))
        if key in seen:
            continue
        seen.add(key)
        lateral = abs(x - 540)
        if lateral > 65:
            fails.append(f"KNEE BOW: knee at ({x:.0f},{y:.0f}) lateral offset {lateral:.0f}px > 65px (25% of leg length)")

    if fails:
        for f in fails[:15]:
            print("FAIL:", f)
        return 1
    n_static = len([p for p in points if p[3] == "static"])
    n_tween = len([p for p in points if p[3] == "tween"])
    print(f"PASS: geometry ({n_static} static + {n_tween} tween points checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
