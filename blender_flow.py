"""blender_flow.py — Vidova-style 3D flow diagram v2.

Flat extruded arrows (not cones), labels above nodes, sequential step highlight,
big title and step caption. No travelling ball.

blender -b --python blender_flow.py -- <outdir> <frames> <fps> [res_pct] [samples]
"""
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index("--") + 1:]
outdir, frames, fps = argv[0], int(argv[1]), int(argv[2])
res_pct = int(argv[3]) if len(argv) > 3 else 100
samples = int(argv[4]) if len(argv) > 4 else 6
portrait = (argv[5] if len(argv) > 5 else "16:9") in ("9:16", "v", "vertical", "portrait")
os.makedirs(outdir, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = samples
scene.render.resolution_x = 1080 if portrait else 1920
scene.render.resolution_y = 1920 if portrait else 1080
scene.render.resolution_percentage = res_pct
scene.render.fps = fps
scene.render.image_settings.file_format = "PNG"
try:
    scene.view_settings.view_transform = "Standard"
except Exception:
    pass

world = bpy.data.worlds.new("W")
scene.world = world
world.use_nodes = True
nt = world.node_tree
for n in list(nt.nodes):
    nt.nodes.remove(n)
out = nt.nodes.new("ShaderNodeOutputWorld")
bg = nt.nodes.new("ShaderNodeBackground")
ramp = nt.nodes.new("ShaderNodeValToRGB")
grad = nt.nodes.new("ShaderNodeTexGradient")
coord = nt.nodes.new("ShaderNodeTexCoord")
grad.gradient_type = "LINEAR"
ramp.color_ramp.elements[0].color = (0.07, 0.10, 0.20, 1)
ramp.color_ramp.elements[1].color = (0.02, 0.03, 0.06, 1)
nt.links.new(coord.outputs["Window"], grad.inputs["Vector"])
nt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def mat(name, color, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = 0.85
    b.inputs["Metallic"].default_value = 0.0
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


POS = ([(0.0, 4.0 - 2.0 * i) for i in range(5)] if portrait
       else [(-5.6 + 2.8 * i, 0.0) for i in range(5)])
xs = [p[0] for p in POS]
zs = [p[1] for p in POS]
names = ["DEVICE", "RESOLVER", "ROOT", "TLD SERVERS", "AUTHORITATIVE"]
steps = ["1  YOUR DEVICE ASKS", "2  RESOLVER ASKS ROOT", "3  ROOT POINTS TO TLD",
         "4  TLD POINTS TO SITE", "5  IP RETURNED, PAGE LOADS"]

white_mats, accent_mats = [], []
for i, ((x, nz), label) in enumerate(zip(POS, names)):
    m = mat(f"node{i}", (0.95, 0.95, 0.93))
    white_mats.append(m)
    a = mat(f"node{i}_on", (1.0, 0.78, 0.18), emit=1.2)
    accent_mats.append(a)

    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, nz))
    node = bpy.context.object
    node.name = f"NODE_{i}"
    node.scale = (2.4, 0.65, 0.95) if portrait else (1.55, 0.65, 0.85)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bev = node.modifiers.new("bev", "BEVEL")
    bev.width = 0.05
    bev.segments = 2
    node.data.materials.append(m)

    curve = bpy.data.curves.new(type="FONT", name=f"T{i}")
    curve.body = label
    curve.size = 0.20 if portrait else 0.30
    curve.align_x = "CENTER"
    tob = bpy.data.objects.new(f"TEXT_{i}", curve)
    tob.location = (x, -0.42, nz + 0.62) if portrait else (x, -0.35, 0.85)
    tob.data.materials.append(mat(f"txt{i}", (0.95, 0.95, 0.93)))
    scene.collection.objects.link(tob)


# ambient dust: guarantees pixel change even between beats
import random as _r
_r.seed(11)
dust_mat = mat("dust", (0.75, 0.82, 0.95), emit=0.9)
dust = []
for _i in range(36):
    _x = _r.uniform(-9, 9)
    _y = _r.uniform(-3.5, 0.5)
    _z = _r.uniform(-2.5, 4.5)
    _rad = _r.uniform(0.010, 0.028)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=_rad, location=(_x, _y, _z))
    _o = bpy.context.object
    _o.name = f"DUST_{_i}"
    _o.data.materials.append(dust_mat)
    dust.append((_o, _x, _z, _r.uniform(0.3, 1.1), _r.uniform(0, 6.28)))

# flat extruded arrows between nodes
def arrow(start_x, end_x, y, z, mat_obj, vertical=False):
    length = 0.70
    verts = [
        (0, 0, -0.07), (length * 0.72, 0, -0.07), (length * 0.72, 0, 0.07), (0, 0, 0.07),
        (length * 0.72, 0, -0.22), (length, 0, 0), (length * 0.72, 0, 0.22),
    ]
    faces = [(0, 1, 2, 3), (4, 5, 6)]
    mesh = bpy.data.meshes.new("arrow")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = bpy.data.objects.new("ARROW", mesh)
    ob.location = (0.0, y, z) if vertical else (start_x + 0.95, y, z)
    if vertical:
        ob.rotation_euler = (0, math.radians(90), 0)
    ob.data.materials.append(mat_obj)
    sol = ob.modifiers.new("sol", "SOLIDIFY")
    sol.thickness = 0.10
    scene.collection.objects.link(ob)
    return ob


arrow_mats = [mat(f"arr{i}", (1.0, 0.78, 0.18), emit=0.35) for i in range(len(xs) - 1)]
if portrait:
    arrows = []
    for i in range(len(xs) - 1):
        a = arrow(0, 0, -0.55, zs[i] - 0.48, arrow_mats[i], vertical=True)
        a.scale = (1.45, 1.0, 1.0)  # stretch the shaft to span the tighter gap
        arrows.append(a)
else:
    arrows = [arrow(xs[i], xs[i + 1], -0.55, -0.25, arrow_mats[i]) for i in range(len(xs) - 1)]

bpy.ops.mesh.primitive_uv_sphere_add(radius=0.10, location=(0.0 if portrait else xs[0] + 1.2, -0.55, -0.15))
bead = bpy.context.object
bead.name = "BEAD"
bead.data.materials.append(mat("bead", (1.0, 0.9, 0.45), emit=4.0))

# title + step caption
def text_obj(body, size, loc, material, name):
    c = bpy.data.curves.new(type="FONT", name=name)
    c.body = body
    c.size = size
    c.align_x = "CENTER"
    ob = bpy.data.objects.new(name, c)
    ob.location = loc
    ob.data.materials.append(material)
    scene.collection.objects.link(ob)
    return ob


step = text_obj(steps[0], 0.26 if portrait else 0.34,
                (0, -0.8, zs[-1] - 1.6) if portrait else (0, -0.8, -2.35),
                mat("step", (1.0, 0.78, 0.18), emit=1.2), "STEP")

key = bpy.data.lights.new("Key", type="AREA")
key.energy = 1400
key.size = 14
key_obj = bpy.data.objects.new("Key", key)
scene.collection.objects.link(key_obj)
key_obj.location = (3, -9, 10)
key_obj.rotation_euler = (math.radians(38), 0, math.radians(15))

fill = bpy.data.lights.new("Fill", type="AREA")
fill.energy = 500
fill.size = 16
fill_obj = bpy.data.objects.new("Fill", fill)
scene.collection.objects.link(fill_obj)
fill_obj.location = (-7, -7, 5)
fill_obj.rotation_euler = (math.radians(60), 0, math.radians(-35))

cam_data = bpy.data.cameras.new("Cam")
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam_data.lens = 42
cam.location = (0, -17.5, 5.0)
from mathutils import Vector as _V
cam.rotation_euler = ((_V((0, 0, 0.0)) - cam.location).to_track_quat("-Z", "Y").to_euler())

texts = [bpy.data.objects[f"TEXT_{i}"] for i in range(len(xs))]
if portrait:
    for _t in texts + [step]:
        _t.scale = (0, 0, 0)
proj_frames = []

for f in range(1, frames + 1):
    t = (f - 1) / max(1, frames - 1)
    idx = min(len(xs) - 1, int(t * len(xs)))
    if step.data.body != steps[idx]:
        step.data.body = steps[idx]

    for i, node_mat in enumerate(white_mats):
        node = bpy.data.objects[f"NODE_{i}"]
        node.data.materials[0] = accent_mats[i] if i == idx else node_mat
    for i, am in enumerate(arrow_mats):
        strength = 2.2 if i < idx else (1.2 if i == idx - 1 else 0.25)
        am.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = strength

    for i in range(len(xs)):
        node = bpy.data.objects[f"NODE_{i}"]
        node.location.z = zs[i] + 0.035 * math.sin(t * math.pi * 4 + i)
    for i, am in enumerate(arrow_mats):
        base = 2.2 if i < idx else (1.2 if i == idx - 1 else 0.35)
        am.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = \
            max(0.8, base + 0.4 * math.sin(t * math.pi * 6 + i))
    if portrait:
        p = t * len(xs)
        i = min(len(xs) - 1, int(p))
        if i >= len(xs) - 1:
            bead.scale = (0, 0, 0)
        else:
            frac = p - i
            bead.location = (0.0, -0.70, zs[i] + (zs[i + 1] - zs[i]) * frac)
            vis = 0.0 if (frac < 0.16 or frac > 0.84) else 1.0
            bead.scale = (vis, vis, vis)
    elif idx > 0:
        i = min(idx, len(xs) - 2)
        phase = (t * 5.0) % 1.0
        bead.location = (xs[i] + 0.95 + phase * 0.70, -0.62, -0.10)
        bead.scale = (1, 1, 1)
    else:
        bead.scale = (0, 0, 0)

    bg.inputs[1].default_value = 1.0 + 0.14 * math.sin(t * math.pi * 6.0)
    scene.view_settings.exposure = 0.10 * math.sin(t * math.pi * 4.0)
    seg = min(len(xs) - 1, idx)
    seg_t = (t * len(xs)) % 1.0
    drift = 0.20 * math.sin(t * math.pi * 2) if portrait else 0.25 * math.sin(t * math.pi * 2)
    if portrait:
        cam.location = (1.1 + drift, -10.9 - 0.9 * seg_t, zs[seg] + 1.5)
    else:
        cam.location = (xs[seg] * 0.55 + drift,
                        -18.6 + 1.1 * seg_t + (0.6 if seg % 2 else 0.0),
                        5.2)
    for _o, _x, _z, _sp, _ph in dust:
        _o.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.4 + 1.0 * math.sin(t * math.pi * 5 + _ph)
    aim_pt = _V((0.0, 0.0, zs[seg] - 0.22)) if portrait else _V((0, 0, 0.0))
    cam.rotation_euler = ((aim_pt - cam.location).to_track_quat("-Z", "Y").to_euler())
    for tob in texts + [step]:
        tob.rotation_euler = cam.rotation_euler
    if portrait:
        fp = {"nodes": [], "active": idx, "step": steps[idx]}
        for i in range(len(xs)):
            co = world_to_camera_view(scene, cam, _V((xs[i], 0.0, zs[i])))
            co2 = world_to_camera_view(scene, cam, _V((xs[i], 0.0, zs[i] + 0.55)))
            fp["nodes"].append([round(co.x, 5), round(1 - co.y, 5),
                                round(co2.x, 5), round(1 - co2.y, 5)])
        proj_frames.append(fp)
    if portrait:
        up = cam.rotation_euler.to_matrix() @ _V((0, 1, 0))
        step.location = aim_pt + up * (-2.95) + _V((0, -1.05, 0))


    for _o, _x, _z, _sp, _ph in dust:
        _o.location = (_x + 0.25 * math.sin(t * 6.28 * _sp + _ph),
                       _o.location.y,
                       _z + 0.35 * math.sin(t * 3.14 * _sp + _ph))
    scene.frame_set(f)
    STEP = int(os.environ.get("ANIMATIC", "0") or 0)
    if STEP and (f - 1) % STEP:
        continue
    scene.render.filepath = os.path.join(outdir, f"frame_{f - 1:04d}.png")
    bpy.ops.render.render(write_still=True)

if portrait:
    json.dump({"frames": frames, "fps": fps, "width": scene.render.resolution_x,
               "height": scene.render.resolution_y, "frames_data": proj_frames},
              open(os.path.join(outdir, "proj.json"), "w"))
print(f"rendered {frames} frames to {outdir}")
