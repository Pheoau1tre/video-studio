"""blender_turbo.py — turbocharger cutaway: turbine, shaft, compressor, wastegate.

Same contract as blender_engine.py:
  blender -b --python blender_turbo.py -- <outdir> <frames> <fps> [res_pct] [samples] [aspect]

Writes frames + proj.json (label projections, focused part per frame, resolution).
"""
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index("--") + 1:]
outdir, frames, fps = argv[0], int(argv[1]), int(argv[2])
res_pct = int(argv[3]) if len(argv) > 3 else 100
samples = int(argv[4]) if len(argv) > 4 else 6
aspect = argv[5] if len(argv) > 5 else "16:9"
portrait = aspect in ("9:16", "v", "vertical", "portrait")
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
ramp.color_ramp.elements[0].color = (0.06, 0.09, 0.17, 1)
ramp.color_ramp.elements[1].color = (0.01, 0.02, 0.05, 1)
nt.links.new(coord.outputs["Window"], grad.inputs["Vector"])
nt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def mat(name, color, metallic=0.8, rough=0.35, emit=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND"
    return m


def finish(obj, material, bevel=0.008):
    obj.data.materials.append(material)
    b = obj.modifiers.new("bev", "BEVEL")
    b.width = bevel
    b.segments = 2
    return obj


WHITE = mat("white", (0.94, 0.94, 0.92), metallic=0.55, rough=0.32)
DARK = mat("dark", (0.16, 0.18, 0.22), metallic=0.7, rough=0.45)
YELLOW = mat("yellow", (1.0, 0.78, 0.18), metallic=0.4, rough=0.3, emit=0.5)
HOT = mat("hot", (1.0, 0.42, 0.12), metallic=0.4, rough=0.4, emit=0.9)
COLD = mat("cold", (0.35, 0.72, 1.0), metallic=0.4, rough=0.35, emit=0.5)

# --- parts -------------------------------------------------------------------
parts = []


def cyl(name, loc, radius, depth, material, axis="X", verts=48):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, vertices=verts, location=loc)
    o = bpy.context.object
    o.name = name
    if axis == "X":
        o.rotation_euler = (0, math.radians(90), 0)
    elif axis == "Y":
        o.rotation_euler = (math.radians(90), 0, 0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    finish(o, material)
    parts.append(o)
    return o


def torus(name, loc, major, minor, material, axis="X"):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                     major_segments=40, minor_segments=14, location=loc)
    o = bpy.context.object
    o.name = name
    if axis == "X":
        o.rotation_euler = (0, math.radians(90), 0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    finish(o, material, 0.004)
    parts.append(o)
    return o


# housings
turbine = torus("TURBINE_HOUSING", (-1.55, 0, 0), 0.92, 0.34, WHITE)
comp = torus("COMPRESSOR_HOUSING", (1.55, 0, 0), 0.92, 0.34, WHITE)
centre = cyl("CENTRE_HOUSING", (0, 0, 0), 0.52, 1.55, DARK)
inlet_t = cyl("TURBINE_INLET", (-1.55, 0.95, 0.15), 0.24, 0.9, DARK, axis="Y")
outlet_t = cyl("TURBINE_OUTLET", (-1.55, 0, -0.95), 0.30, 0.7, HOT, axis="Z")
inlet_c = cyl("COMPRESSOR_INLET", (1.55, -0.95, 0.0), 0.26, 0.9, COLD, axis="Y")
outlet_c = cyl("COMPRESSOR_OUTLET", (1.55, 0, 0.95), 0.24, 0.8, COLD, axis="Z")
shaft = cyl("SHAFT", (0, 0, 0), 0.10, 2.65, YELLOW, axis="X", verts=32)

# wheel pivots so the blades spin as one unit
def wheel(name, x, material, radius=0.55):
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x, 0, 0))
    pivot = bpy.context.object
    pivot.name = name
    parts.append(pivot)
    hub = cyl(f"{name}_HUB", (x, 0, 0), 0.18, 0.24, DARK, axis="X", verts=24)
    hub.parent = pivot
    hub.location = (0, 0, 0)
    for i in range(9):
        a = i * (2 * math.pi / 9)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, 0))
        bl = bpy.context.object
        bl.name = f"{name}_BLADE_{i}"
        bl.scale = (0.055, radius, 0.11)
        bl.rotation_euler = (a, 0, math.radians(28))
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        finish(bl, material, 0.004)
        bl.parent = pivot
        bl.location = (0, 0, 0)
    return pivot


wheel_t = wheel("WHEEL_T", -1.45, YELLOW)
wheel_c = wheel("WHEEL_C", 1.45, COLD)

def cutaway(obj, loc, size):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    cut = bpy.context.object
    cut.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.objects.active = obj
    m = obj.modifiers.new("cut", "BOOLEAN")
    m.operation = "DIFFERENCE"
    m.object = cut
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cut, do_unlink=True)


cutaway(turbine, (-1.55, -0.75, 0.0), (1.35, 1.6, 1.35))
cutaway(comp, (1.55, -0.75, 0.0), (1.35, 1.6, 1.35))

if os.environ.get("DUMP"):
    for o in bpy.data.objects:
        if "BLADE" in o.name:
            print("DUMP", o.name,
                  tuple(round(v, 2) for v in o.matrix_world.translation),
                  tuple(round(v, 2) for v in o.dimensions))
    import sys as _s
    _s.exit(0)

# wastegate
wg = cyl("WASTEGATE", (-1.15, 0.78, 0.62), 0.17, 0.55, DARK, axis="Y")

# ground ring + dust, same motion insurance as the other templates
bpy.ops.mesh.primitive_torus_add(major_radius=2.9, minor_radius=0.02,
                                 major_segments=64, minor_segments=8, location=(0, 0, -1.55))
ring = bpy.context.object
ring.name = "ACCENT_RING"
finish(ring, mat("ring", (1.0, 0.78, 0.18), emit=1.6), 0.002)

random.seed(7)
dust_mat = mat("dust", (0.75, 0.82, 0.95), emit=0.9)
dust = []
for i in range(32):
    x = random.uniform(-8, 8)
    y = random.uniform(-3.5, 0.5)
    z = random.uniform(-2.5, 4.5)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=random.uniform(0.01, 0.025), location=(x, y, z))
    o = bpy.context.object
    o.name = f"DUST_{i}"
    o.data.materials.append(dust_mat)
    dust.append((o, x, z, random.uniform(0.3, 1.1), random.uniform(0, 6.28)))

# --- lights, camera ----------------------------------------------------------
key = bpy.data.lights.new("Key", type="AREA")
key.energy = 1300
key.size = 8
ko = bpy.data.objects.new("Key", key)
scene.collection.objects.link(ko)
ko.location = (5, -7, 8)
ko.rotation_euler = (math.radians(42), 0, math.radians(38))

rim = bpy.data.lights.new("Rim", type="AREA")
rim.energy = 800
rim.size = 7
ro = bpy.data.objects.new("Rim", rim)
scene.collection.objects.link(ro)
ro.location = (-6, 5, 4)
ro.rotation_euler = (math.radians(68), 0, math.radians(-125))

fill = bpy.data.lights.new("Fill", type="AREA")
fill.energy = 320
fill.size = 9
fo = bpy.data.objects.new("Fill", fill)
scene.collection.objects.link(fo)
fo.location = (0, -9, 1)
fo.rotation_euler = (math.radians(86), 0, 0)

cam_data = bpy.data.cameras.new("Cam")
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam_data.lens = 50
center = Vector((0, 0, 0.05))

LABELS = {
    "TURBINE HOUSING": (turbine, "left", 0.40),
    "TURBINE WHEEL": (wheel_t, "left", 0.60),
    "SHAFT": (shaft, "right", 0.50),
    "COMPRESSOR": (comp, "right", 0.36),
    "COMPRESSOR WHEEL": (wheel_c, "right", 0.64),
    "WASTEGATE": (wg, "left", 0.22),
}
FOCUS_NAME = {"WHEEL_T": "TURBINE WHEEL", "WHEEL_C": "COMPRESSOR WHEEL", "SHAFT": "SHAFT"}

# exploded view: housings split along the shaft, wheels follow
EXPLODE = {"TURBINE_HOUSING": (-1.0, 0, 0), "COMPRESSOR_HOUSING": (1.0, 0, 0),
           "WHEEL_T": (-0.55, 0, 0), "WHEEL_C": (0.55, 0, 0),
           "TURBINE_INLET": (-0.7, 0.6, 0), "TURBINE_OUTLET": (-0.7, 0, -0.6),
           "COMPRESSOR_INLET": (0.7, -0.6, 0), "COMPRESSOR_OUTLET": (0.7, 0, 0.6),
           "WASTEGATE": (-0.3, 0.5, 0.3)}


def explode_dir(name):
    base = name.split("_BLADE_")[0] if "_BLADE_" in name else name
    for k in ("WHEEL_T_HUB", "WHEEL_C_HUB"):
        if name.startswith(k):
            base = k.replace("_HUB", "")
    return Vector(EXPLODE.get(base, (0, 0, 0)))


home = {o.name: o.location.copy() for o in parts}

# fit the assembled model, then the exploded one
half_w, half_h = 0.0, 0.0
for o in parts:
    if o.type != "MESH":
        continue
    off = explode_dir(o.name)
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        half_w = max(half_w, abs(w.x - center.x) + abs(off.x))
        half_h = max(half_h, abs(w.z - center.z) + abs(off.z))
half_w += 0.8
half_h += 0.8
fov_h = 2 * math.atan((cam_data.sensor_width / 2) / cam_data.lens)
fov_v = 2 * math.atan((cam_data.sensor_width * (scene.render.resolution_y / scene.render.resolution_x) / 2) / cam_data.lens)
cam_dist = max(half_h / math.tan(fov_v / 2), half_w / math.tan(fov_h / 2)) * 1.35
cam_dist0 = cam_dist * 1.06

FOCUS = [
    (0.00, None, 0.0, 1.00, None),
    (0.09, None, 0.0, 1.00, None),
    (0.17, "WHEEL_T", 0.90, 0.66, -78.0),
    (0.26, "WHEEL_T", 0.95, 0.58, -86.0),
    (0.33, "SHAFT", 0.70, 0.66, 12.0),
    (0.42, "WHEEL_C", 0.90, 0.66, 96.0),
    (0.50, "WHEEL_C", 0.95, 0.58, 104.0),
    (0.56, None, 0.0, 1.00, None),
    (0.60, None, 0.0, 1.00, None),
]


def _base_angle(tt):
    return 28.0 + tt * 22.0


def focus_at(t):
    if t >= FOCUS[-1][0]:
        return center, 0.0, 1.0, None, _base_angle(t)
    for i in range(len(FOCUS) - 1):
        t0, o0, b0, z0, a0 = FOCUS[i]
        t1, o1, b1, z1, a1 = FOCUS[i + 1]
        if t0 <= t <= t1:
            u = (t - t0) / max(1e-6, t1 - t0)
            u = u * u * (3 - 2 * u)
            name = o1 if o1 else o0
            pt = bpy.data.objects[name].matrix_world.translation.copy() if name else center
            aa0 = _base_angle(t0) if a0 is None else a0
            aa1 = _base_angle(t1) if a1 is None else a1
            return (pt, b0 + (b1 - b0) * u, z0 + (z1 - z0) * u, name,
                    aa0 + (aa1 - aa0) * u)
    return center, 0.0, 1.0, None, _base_angle(t)


# exhaust and charge beads
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.09, location=(-2.4, 0.9, 0.2))
gas = bpy.context.object
gas.name = "GAS_BEAD"
gas.data.materials.append(mat("gas", (1.0, 0.45, 0.15), emit=5.0))
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.09, location=(2.4, -0.9, 0.0))
charge = bpy.context.object
charge.name = "CHARGE_BEAD"
charge.data.materials.append(mat("charge", (0.4, 0.8, 1.0), emit=5.0))

explode_start, explode_end = int(frames * 0.60), int(frames * 0.86)
proj_frames = []
SKIP = os.environ.get("SKIP_RENDER") == "1"
STEP = int(os.environ.get("ANIMATIC", "0") or 0)

for f in range(1, frames + 1):
    t = f / frames
    angle = t * 9 * math.pi

    wheel_t.rotation_euler = (angle, 0, 0)
    wheel_c.rotation_euler = (angle, 0, 0)
    bpy.data.objects["ACCENT_RING"].rotation_euler.z = t * math.pi * 2.0

    if f >= explode_start:
        k = min(1.0, (f - explode_start) / max(1, explode_end - explode_start))
        k = k * k * (3 - 2 * k)
        for o in parts:
            base = o.name.split("_BLADE_")[0] if "_BLADE_" in o.name else o.name
            if o.name.startswith("WHEEL_T_HUB"):
                base = "WHEEL_T"
            elif o.name.startswith("WHEEL_C_HUB"):
                base = "WHEEL_C"
            o.location = home[o.name] + explode_dir(base) * k
    else:
        k = 0.0

    dist = cam_dist0 + (cam_dist - cam_dist0) * k
    dist *= 1.0 + 0.035 * math.sin(t * math.pi * 3.0)
    scene.view_settings.exposure = 0.10 * math.sin(t * math.pi * 4.0)
    bg.inputs[1].default_value = 1.0 + 0.14 * math.sin(t * math.pi * 6.0)
    for _o, _x, _z, _sp, _ph in dust:
        _o.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.4 + 1.0 * math.sin(t * math.pi * 5 + _ph)

    aim = center.copy()
    cam_angle = math.radians(_base_angle(t))
    active_focus = None
    if t < explode_start / frames:
        fpt, fblend, fzoom, fname, fangle = focus_at(t)
        aim = aim.lerp(fpt, fblend)
        dist *= 1.0 + (fzoom - 1.0) * fblend
        if fblend > 0.55:
            active_focus = FOCUS_NAME.get(fname)
        aim = aim + Vector((0.14 * math.sin(t * math.pi * 2.2),
                            0.05 * math.sin(t * math.pi * 3.1), 0.0))
        cam_angle = math.radians(fangle)

    cam.location = aim + Vector((dist * math.sin(cam_angle),
                                 -dist * math.cos(cam_angle),
                                 dist * 0.46))
    cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()

    # gas bead: turbine inlet -> wheel, charge bead: compressor inlet -> outlet
    gphase = (t * 5.0) % 1.0
    gas.location = (-2.3 + gphase * 1.1, 0.9 - gphase * 0.45, 0.15 + 0.05 * math.sin(t * 9))
    gas.scale = (0, 0, 0) if t > 0.58 else (1, 1, 1)
    cphase = ((t * 5.0) + 0.5) % 1.0
    charge.location = (2.3 - cphase * 0.9, -0.9 + cphase * 0.5, 0.05)
    charge.scale = (0, 0, 0) if t > 0.58 else (1, 1, 1)

    for _o, _x, _z, _sp, _ph in dust:
        _o.location = (_x + 0.25 * math.sin(t * 6.28 * _sp + _ph),
                       _o.location.y,
                       _z + 0.35 * math.sin(t * 3.14 * _sp + _ph))

    fp = {}
    for lname, (tobj, side, yfrac) in LABELS.items():
        co = world_to_camera_view(scene, cam, tobj.matrix_world.translation)
        fp[lname] = [round(co.x, 5), round(1.0 - co.y, 5)]
    fp["_focus"] = active_focus or ""
    fp["_fw"] = round(fblend if active_focus else 0.0, 3)
    proj_frames.append(fp)

    scene.frame_set(f)
    if not SKIP and (not STEP or (f - 1) % STEP == 0):
        scene.render.filepath = os.path.join(outdir, f"frame_{f - 1:04d}.png")
        bpy.ops.render.render(write_still=True)

json.dump({"frames": frames, "fps": fps,
           "width": scene.render.resolution_x, "height": scene.render.resolution_y,
           "labels": [[k, v[1], v[2]] for k, v in LABELS.items()],
           "proj": proj_frames},
          open(os.path.join(outdir, "proj.json"), "w"))
print(f"rendered {frames} frames to {outdir}")
