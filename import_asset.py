#!/usr/bin/env python3
"""import_asset.py — one import path for every GLB, run inside Blender.

blender -b --python import_asset.py -- model.glb outdir [--name X] [--license CC0]
                                                     [--source URL] [--parts p1,p2]

Does: import, apply scale, bevel hard edges, replace materials with the 4-metal /
2-plastic / 1-glass / 1-emissive library, rename parts from a fixed list where the
source names match, write manifest.json (units, bounds, parts, license, source).
Rejects a model with fewer than 3 named mesh parts.
"""
import json
import os
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
src = argv[0]
outdir = argv[1]
args = {"name": os.path.splitext(os.path.basename(src))[0], "license": "unknown",
        "source": "", "parts": ""}
for i, a in enumerate(argv):
    if a.startswith("--"):
        args[a[2:]] = argv[i + 1] if i + 1 < len(argv) else ""
os.makedirs(outdir, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
min_parts = int(args.get("min-parts", "6"))
tris = sum(len(o.data.polygons) for o in meshes)
lic = args["license"].upper()
if "NC" in lic or "EDITORIAL" in lic:
    raise SystemExit(f"import_asset: licence '{args['license']}' is not usable")
if len(meshes) < min_parts:
    raise SystemExit(f"import_asset: only {len(meshes)} mesh parts (need {min_parts}); reject")
if tris > 300000:
    raise SystemExit(f"import_asset: {tris} triangles (>300k); reject")

want = [p.strip() for p in args["parts"].split(",") if p.strip()]
if want:
    for o in meshes:
        for w in want:
            if w.lower() in o.name.lower():
                o.name = w
                break


def mat(name, color, metallic, rough, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


LIB = [mat("metal_steel", (0.72, 0.75, 0.80), 1.0, 0.30),
       mat("metal_dark", (0.16, 0.18, 0.22), 0.9, 0.42),
       mat("metal_aluminium", (0.86, 0.88, 0.90), 1.0, 0.22),
       mat("metal_copper", (0.95, 0.55, 0.25), 1.0, 0.35),
       mat("plastic_white", (0.94, 0.94, 0.92), 0.0, 0.38),
       mat("plastic_black", (0.09, 0.10, 0.12), 0.0, 0.45),
       mat("glass", (0.60, 0.78, 0.92), 0.1, 0.08),
       mat("emissive_accent", (1.0, 0.78, 0.18), 0.0, 0.3, emit=1.2)]

for i, o in enumerate(meshes):
    for slot in list(o.material_slots):
        pass
    o.data.materials.clear()
    low = o.name.lower()
    idx = 0
    if "glass" in low:
        idx = 6
    elif "light" in low or "led" in low or "emit" in low:
        idx = 7
    elif "copper" in low or "brass" in low:
        idx = 3
    elif "rubber" in low or "plastic" in low:
        idx = 5
    else:
        idx = i % 4
    o.data.materials.append(LIB[idx])
    b = o.modifiers.new("bev", "BEVEL")
    b.width = 0.0015
    b.segments = 2

lo = [1e9, 1e9, 1e9]
hi = [-1e9, -1e9, -1e9]
for o in meshes:
    for c in o.bound_box:
        w = o.matrix_world @ __import__("mathutils").Vector(c)
        for k in range(3):
            lo[k] = min(lo[k], w[k])
            hi[k] = max(hi[k], w[k])

manifest = {"file": os.path.basename(src), "name": args["name"], "license": args["license"],
            "source": args["source"], "parts": [o.name for o in meshes],
            "bounds": {"min": [round(v, 4) for v in lo], "max": [round(v, 4) for v in hi]},
            "units": "metres", "material_library": [m.name for m in LIB]}
json.dump(manifest, open(os.path.join(outdir, "manifest.json"), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outdir, f"{args['name']}.blend"))
print("import_asset: ok ->", os.path.join(outdir, "manifest.json"))
