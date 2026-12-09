"""blender_engine.py — detailed procedural inline-4 engine: turn, run, explode, label.

Blender: blender -b --python blender_engine.py -- <outdir> <frames> <fps> [res_pct] [samples]
"""
import math
import os
import sys

import bpy
import json
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index("--") + 1:]
outdir, frames, fps = argv[0], int(argv[1]), int(argv[2])
res_pct = int(argv[3]) if len(argv) > 3 else 100
samples = int(argv[4]) if len(argv) > 4 else 12
os.makedirs(outdir, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = samples
aspect = argv[5] if len(argv) > 5 else "16:9"
if aspect in ("9:16", "v", "vertical", "portrait"):
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
else:
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
scene.render.resolution_percentage = res_pct
scene.render.fps = fps
scene.render.image_settings.file_format = "PNG"
try:
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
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
ramp.color_ramp.elements[0].position = 0.0
ramp.color_ramp.elements[0].color = (0.07, 0.10, 0.20, 1)
ramp.color_ramp.elements[1].position = 1.0
ramp.color_ramp.elements[1].color = (0.02, 0.03, 0.06, 1)
nt.links.new(coord.outputs["Window"], grad.inputs["Vector"])
nt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
bg.inputs[1].default_value = 1.0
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
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            try:
                m.blend_method = "BLEND"
            except Exception:
                pass
    return m


alu = mat("body", (0.96, 0.96, 0.94), 0.0, 0.9)
steel = mat("steel", (0.72, 0.72, 0.70), 0.0, 0.9)
dark = mat("navy", (0.06, 0.09, 0.18), 0.0, 0.9, alpha=1.0)
copper = mat("accent_yellow", (1.0, 0.72, 0.05), 0.0, 0.6, emit=0.8)
blue = mat("accent_yellow", (1.0, 0.80, 0.22), 0.0, 0.6, emit=2.5)
orange = mat("exhaust_yellow", (1.0, 0.78, 0.20), 0.0, 0.7, emit=0.6)
label_mat = mat("label", (1.0, 0.84, 0.1), 0.0, 1.0, emit=4.0)

root = bpy.data.objects.new("EngineRoot", None)
scene.collection.objects.link(root)

parts = []


def finish(obj, material, bevel=0.01, smooth=False):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.select_set(False)
    obj.data.materials.append(material)
    if bevel:
        mod = obj.modifiers.new("bev", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    if smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = False
    obj.parent = root
    parts.append(obj)
    return obj


def parent_keep(child, parent):
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


def cube(name, loc, scale, material, bevel=0.012):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, material, bevel)


def cyl(name, loc, radius, depth, material, axis="Z", verts=48, bevel=0.004):
    rot = {"Z": (0, 0, 0), "X": (0, math.radians(90), 0), "Y": (math.radians(90), 0, 0)}[axis]
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth,
                                        location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    return finish(o, material, bevel, smooth=True)


# --- block, covers, pan with ribs -------------------------------------------------
block = bpy.data.objects.new("CYLINDER_BLOCK", None)
scene.collection.objects.link(block)
block.parent = root
parts.append(block)

back_panel = cube("BLOCK_BACK", (0, 0.5, 0.1), (2.6, 0.3, 1.15), alu)
parent_keep(back_panel, block)
for sx, nm in ((-1, "BLOCK_LEFT"), (1, "BLOCK_RIGHT")):
    side = cube(nm, (sx * 1.2, -0.1, -0.1), (0.2, 1.2, 1.6), alu)
    parent_keep(side, block)

head = cube("HEAD", (0, 0, 0.78), (2.5, 1.2, 0.3), alu)
cube("VALVE_COVER", (0, 0, 1.02), (2.3, 0.95, 0.22), dark)
cube("OIL_PAN", (0, 0.12, -0.82), (2.1, 0.85, 0.28), dark, bevel=0.02)
cube("TIMING_COVER", (-1.35, 0, 0.25), (0.12, 1.0, 0.95), alu)

for i in range(7):
    y = -0.5 + i * 0.166
    rib = cube(f"RIB_{i}", (1.28, y, -0.62), (0.06, 0.06, 0.42), alu, bevel=0.008)
    parent_keep(rib, block)

# --- bores, pistons, rods ---------------------------------------------------------
xs = (-0.9, -0.3, 0.3, 0.9)
for i, x in enumerate(xs):
    cyl(f"BORE_{i}", (x, 0, 0.5), 0.235, 1.35, dark, bevel=0)
    cyl(f"PISTON_{i}", (x, 0, 0.62), 0.205, 0.42, steel)
    for ring in range(3):
        cyl(f"RING_{i}_{ring}", (x, 0, 0.72 + ring * 0.05), 0.208, 0.012, dark, bevel=0)
    cyl(f"ROD_{i}", (x, 0, 0.02), 0.06, 1.05, steel, bevel=0.002)
    # intake + exhaust runners
    cyl(f"INTAKE_{i}", (x, -0.78, 0.82), 0.09, 0.4, blue, axis="Y")
    cyl(f"EXHAUST_{i}", (x, 0.78, 0.78), 0.095, 0.42, orange, axis="Y")
    plug = cyl(f"PLUG_{i}", (x, 0.0, 1.16), 0.045, 0.22, steel, axis="Z")
    parent_keep(plug, head)

# --- crankshaft, webs, flywheel ---------------------------------------------------
cyl("CRANKSHAFT", (0, 0, -0.55), 0.13, 2.30, copper, axis="X")
for i, x in enumerate(xs):
    cyl(f"CRANKWEB_{i}", (x, 0, -0.55), 0.19, 0.08, copper, axis="X")
cyl("FLYWHEEL", (-1.32, 0, -0.55), 0.54, 0.14, copper, axis="X", verts=64)
cyl("PULLEY", (1.5, 0, -0.55), 0.28, 0.1, steel, axis="X", verts=48)

# bolts around the head and pan
for i in range(10):
    a = 2 * math.pi * i / 10
    x = 1.15 * math.cos(a)
    y = 0.52 * math.sin(a)
    bolt = cyl(f"BOLT_{i}", (x, y, 1.2), 0.035, 0.1, steel, bevel=0.002)
    parent_keep(bolt, head)

# --- platform + accent ring -------------------------------------------------------
bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=4.0, depth=0.18, location=(0, 0, -1.95))
platform = bpy.context.object
platform.name = "PLATFORM"
platform.data.materials.append(mat("platform_navy", (0.10, 0.13, 0.24), 0.0, 0.95))
bpy.ops.mesh.primitive_torus_add(major_radius=3.6, minor_radius=0.035, location=(0, 0, -1.85))
ring = bpy.context.object
ring.name = "ACCENT_RING"
ring.data.materials.append(mat("ring_yellow", (1.0, 0.80, 0.22), 0.0, 0.5, emit=4.0))


# ambient dust: guarantees pixel change even between beats
import random as _r
_r.seed(11)
dust_mat = mat("dust", (0.75, 0.82, 0.95), 0.0, 1.0, emit=0.9)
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

# --- lights, camera ---------------------------------------------------------------
key = bpy.data.lights.new("Key", type="AREA")
key.energy = 1200
key.size = 7
key_obj = bpy.data.objects.new("Key", key)
scene.collection.objects.link(key_obj)
key_obj.location = (5, -6, 7)
key_obj.rotation_euler = (math.radians(42), 0, math.radians(38))

rim = bpy.data.lights.new("Rim", type="AREA")
rim.energy = 700
rim.size = 6
rim_obj = bpy.data.objects.new("Rim", rim)
scene.collection.objects.link(rim_obj)
rim_obj.location = (-6, 5, 4)
rim_obj.rotation_euler = (math.radians(68), 0, math.radians(-125))

fill = bpy.data.lights.new("Fill", type="AREA")
fill.energy = 300
fill.size = 9
fill_obj = bpy.data.objects.new("Fill", fill)
scene.collection.objects.link(fill_obj)
fill_obj.location = (0, -8, 1)
fill_obj.rotation_euler = (math.radians(86), 0, 0)

cam_data = bpy.data.cameras.new("Cam")
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam_data.lens = 52
center = Vector((0, 0, 0.1))

# --- labels -----------------------------------------------------------------------
EXPLODE = {
    "CYLINDER_BLOCK": (0.0, 0.0, 0.0),
    "HEAD": (0.0, 0.0, 1.7),
    "VALVE_COVER": (0.0, 0.0, 1.7),
    "PISTON_": (0.0, 0.0, 1.0),
    "ROD_": (0.0, 0.0, 1.0),
    "CRANKSHAFT": (0.0, 0.0, -0.9),
    "CRANKWEB_": (0.0, 0.0, -0.9),
    "FLYWHEEL": (-0.9, 0.0, -0.6),
}

HIDE_ALWAYS = ("INTAKE_", "EXHAUST_", "PLUG_", "BOLT_", "RIB_", "BORE_", "TIMING_COVER")
HIDE_ON_EXPLODE = ("OIL_PAN", "PULLEY")


def explode_dir(name):
    for key in ("PISTON_", "ROD_", "BORE_", "CRANKWEB_", "INTAKE_", "EXHAUST_",
                "PLUG_", "BOLT_", "RIB_"):
        if name.startswith(key) and key in EXPLODE:
            return Vector(EXPLODE[key])
    return Vector(EXPLODE.get(name, (0.0, 0.0, 0.0)))


labels = [
    ("CYLINDER BLOCK", (3.0, 0.0, 0.2)),
    ("PISTONS x4", (0.0, 0.0, 3.3)),
    ("CRANKSHAFT", (2.0, 0.0, -0.9)),
    ("FLYWHEEL", (-3.6, 0.0, -0.9)),
    ("HEAD + VALVE COVER", (-3.4, 0.0, 2.2)),
]
label_objs = []
label_anchors = {}
LABEL_TARGETS = {
    "CYLINDER BLOCK": bpy.data.objects["BLOCK_BACK"],
    "PISTONS x4": bpy.data.objects["PISTON_0"],
    "CRANKSHAFT": bpy.data.objects["CRANKSHAFT"],
    "FLYWHEEL": bpy.data.objects["FLYWHEEL"],
    "HEAD + VALVE COVER": head,
}
leader_objs = []
arrow_objs = []
line_mat = mat("leader", (0.95, 0.95, 0.9), 0.0, 1.0, emit=2.0)
arrow_mat = mat("arrow", (1.0, 0.78, 0.18), 0.0, 0.7, emit=2.0)
for text, loc in labels:
    curve = bpy.data.curves.new(type="FONT", name=text)
    curve.body = text
    curve.size = 0.2
    curve.align_x = "CENTER"
    ob = bpy.data.objects.new(text, curve)
    ob.location = loc
    ob.data.materials.append(label_mat)
    scene.collection.objects.link(ob)
    label_objs.append(ob)
    label_anchors[ob.name] = Vector(loc)

    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.035, depth=1, location=loc)
    lead = bpy.context.object
    lead.name = f"LEAD_{text}"
    lead.data.materials.append(line_mat)
    leader_objs.append(lead)

    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.07, radius2=0.0, depth=0.20, location=loc)
    arr = bpy.context.object
    arr.name = f"ARROW_{text}"
    arr.data.materials.append(arrow_mat)
    arrow_objs.append(arr)


for o in label_objs + leader_objs + arrow_objs:
    o.scale = (0, 0, 0)

# --- fit the whole scene (assembled + explode extents) ---------------------------
half_h, half_w = 0.0, 0.0
for o in parts:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        off = explode_dir(o.name)
        half_h = max(half_h, abs(w.z - center.z) + abs(off.z))
        half_w = max(half_w, abs(w.x - center.x) + abs(off.x))
half_h += 0.7  # labels above/below
fov_h = 2 * math.atan((cam_data.sensor_width / 2) / cam_data.lens)
fov_v = 2 * math.atan((cam_data.sensor_width * (scene.render.resolution_y / scene.render.resolution_x) / 2) / cam_data.lens)
cam_dist = max(half_h / math.tan(fov_v / 2), half_w / math.tan(fov_h / 2)) * 1.02

# assembled framing (no explode offsets) so the run phase is not tiny
half_h0, half_w0 = 0.0, 0.0
for o in parts:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        half_h0 = max(half_h0, abs(w.z - center.z))
        half_w0 = max(half_w0, abs(w.x - center.x))
cam_dist0 = max(half_h0 / math.tan(fov_v / 2), half_w0 / math.tan(fov_h / 2)) * 1.42

home = {p.name: p.location.copy() for p in parts}

# slider-crank geometry (metres in scene units)
CRANK_Z = -0.55
CRANK_R = 0.26
ROD_L = 1.16

# camera shot list: establish, push into a part, pull out, push into another.
# entries: (time fraction, object name or None, blend 0..1, zoom factor)
FOCUS = [
    # (time, object, aim blend, zoom, camera azimuth in degrees or None = orbit)
    (0.00, None, 0.0, 1.00, None),
    (0.08, None, 0.0, 1.00, None),
    (0.17, "PISTON_2", 0.85, 0.62, 38.0),
    (0.26, "PISTON_2", 0.95, 0.55, 44.0),
    (0.33, "FLYWHEEL", 0.90, 0.68, -72.0),   # swing to the flywheel side
    (0.41, "FLYWHEEL", 0.95, 0.60, -82.0),
    (0.48, "CRANKSHAFT", 0.85, 0.72, 18.0),  # back across the front
    (0.55, None, 0.0, 1.00, None),
    (0.60, None, 0.0, 1.00, None),
]


def _base_angle(tt):
    return 30.0 + tt * 24.0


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

FOCUS_NAME = {"PISTON_2": "PISTONS x4", "FLYWHEEL": "FLYWHEEL",
              "CRANKSHAFT": "CRANKSHAFT"}


explode_start, explode_end = int(frames * 0.6), int(frames * 0.86)
run_start, run_end = int(frames * 0.22), int(frames * 0.6)

for o in parts:
    if o.name.startswith(HIDE_ALWAYS):
        o.scale = (0, 0, 0)

proj_frames = []
_freeze = {}
SKIP = os.environ.get("SKIP_RENDER") == "1"
STEP = int(os.environ.get("ANIMATIC", "0") or 0)

for f in range(1, frames + 1):
    t = f / frames
    phase = max(0.0, min(1.0, (f - run_start) / max(1, run_end - run_start)))
    angle = phase * 6 * math.pi
    root.rotation_euler = (0, 0, math.radians(-18) + t * math.radians(36))
    root.location = (0, 0, 0.02 * math.sin(t * math.pi * 4.0))
    bpy.data.objects["ACCENT_RING"].rotation_euler.z = t * math.pi * 2.0

    for o in parts:
        if o.name.startswith("CRANK") or o.name in ("FLYWHEEL", "PULLEY"):
            o.rotation_euler.y = 0  # placeholder, replaced below
    bpy.data.objects["CRANKSHAFT"].rotation_euler.x = angle
    for i in range(4):
        bpy.data.objects[f"CRANKWEB_{i}"].rotation_euler.x = angle
    bpy.data.objects["FLYWHEEL"].rotation_euler.x = angle
    bpy.data.objects["PULLEY"].rotation_euler.x = angle

    # exact slider-crank: z = z_crank + r cos(a) + sqrt(l^2 - (r sin a)^2)
    frame_pistons, frame_pins = [], []
    for i, x in enumerate(xs):
        a = angle + i * math.pi / 2
        za = CRANK_Z + CRANK_R * math.cos(a) + math.sqrt(
            ROD_L ** 2 - (CRANK_R * math.sin(a)) ** 2)
        pin = Vector((x, CRANK_R * math.sin(a), CRANK_Z + CRANK_R * math.cos(a)))
        pp = Vector((x, 0.0, za))
        p = bpy.data.objects[f"PISTON_{i}"]
        p.location = pp
        rod = bpy.data.objects[f"ROD_{i}"]
        vec = pp - pin
        rod.location = (pin + pp) / 2
        rod.rotation_euler = vec.to_track_quat("Z", "Y").to_euler()
        rod.scale = (1, 1, vec.length / 1.05)
        frame_pistons.append(round(za, 5))
        frame_pins.append([round(pin.y, 5), round(pin.z, 5)])

    if f >= explode_start:
        if f == explode_start:
            _freeze = {o.name: o.rotation_euler.copy() for o in parts if o.name.startswith("ROD_")}
        k = min(1.0, (f - explode_start) / max(1, explode_end - explode_start))
        k = k * k * (3 - 2 * k)
        for o in parts:
            if o.name.startswith(HIDE_ON_EXPLODE):
                o.scale = (0, 0, 0)
                continue
            o.location = home[o.name] + explode_dir(o.name) * k
            if o.name.startswith("ROD_") and _freeze:
                o.rotation_euler = _freeze[o.name]

    if f <= explode_start:
        kk = 0.0
    else:
        kk = min(1.0, (f - explode_start) / max(1, explode_end - explode_start))
    dist = cam_dist0 + (cam_dist - cam_dist0) * kk
    dist *= 1.0 + 0.035 * math.sin(t * math.pi * 3.0)
    scene.view_settings.exposure = 0.10 * math.sin(t * math.pi * 4.0)
    bg.inputs[1].default_value = 1.0 + 0.14 * math.sin(t * math.pi * 6.0)
    for _o, _x, _z, _sp, _ph in dust:
        _o.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.4 + 1.0 * math.sin(t * math.pi * 5 + _ph)
    exploded_center = Vector((0, 0, 0))
    for o in parts:
        exploded_center += home[o.name] + explode_dir(o.name)
    exploded_center /= max(1, len(parts))
    aim = center + (exploded_center - center) * 0.55 * kk
    active_focus = None
    cam_angle = math.radians(30) + t * math.radians(24)
    if t < explode_start / frames:
        fpt, fblend, fzoom, fname, fangle = focus_at(t)
        aim = aim.lerp(fpt, fblend)
        dist *= 1.0 + (fzoom - 1.0) * fblend
        if fblend > 0.55:
            active_focus = FOCUS_NAME.get(fname)
        aim = aim + Vector((0.16 * math.sin(t * math.pi * 2.2),
                            0.06 * math.sin(t * math.pi * 3.1), 0.0))
        cam_angle = math.radians(fangle)
    cam.location = aim + Vector((dist * math.sin(cam_angle),
                                 -dist * math.cos(cam_angle),
                                 dist * 0.52))
    cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()

    cam_dir = (cam.location - center).normalized()
    for ob in label_objs:
        if False:
            anchor = label_anchors[ob.name]
            ob.location = anchor + cam_dir * 1.4
        ob.scale = (0, 0, 0)
        ob.rotation_euler = cam.rotation_euler
    for ob, lead, arr in zip(label_objs, leader_objs, arrow_objs):
        if False:
            target = LABEL_TARGETS.get(ob.name)
            start = target.matrix_world.translation.copy() if target else label_anchors[ob.name]
            end = ob.location - cam_dir * 0.42
            vec = end - start
            length = max(vec.length, 0.01)
            mid = (start + end) / 2
            lead.location = mid
            lead.rotation_euler = vec.to_track_quat("Z", "Y").to_euler()
            lead.scale = (1, 1, length)
            dirn = vec.normalized()
            arr.location = start + dirn * 0.14
            arr.rotation_euler = dirn.to_track_quat("Z", "Y").to_euler()
            lead.scale = (1, 1, length)
            arr.scale = (1, 1, 1)
        else:
            lead.scale = (0, 0, 0)
            arr.scale = (0, 0, 0)

    fp = {}
    for lname, target in LABEL_TARGETS.items():
        co = world_to_camera_view(scene, cam, target.matrix_world.translation)
        fp[lname] = [round(co.x, 5), round(1.0 - co.y, 5)]
    fp["_focus"] = active_focus or ""
    fp["_fw"] = round(fblend if active_focus else 0.0, 3)
    fp["_pistons"] = frame_pistons
    fp["_pins"] = frame_pins
    fp["_crank"] = round(angle, 5)
    proj_frames.append(fp)


    for _o, _x, _z, _sp, _ph in dust:
        _o.location = (_x + 0.25 * math.sin(t * 6.28 * _sp + _ph),
                       _o.location.y,
                       _z + 0.35 * math.sin(t * 3.14 * _sp + _ph))
    scene.frame_set(f)
    if not SKIP and (not STEP or (f - 1) % STEP == 0):
        scene.render.filepath = os.path.join(outdir, f"frame_{f - 1:04d}.png")
        bpy.ops.render.render(write_still=True)

json.dump({"frames": frames, "fps": fps,
           "width": scene.render.resolution_x, "height": scene.render.resolution_y,
           "crank": {"r": CRANK_R, "l": ROD_L, "z": CRANK_Z},
           "proj": proj_frames},
          open(os.path.join(outdir, "proj.json"), "w"))

print(f"rendered {frames} frames to {outdir}")
