"""Blender Cycles: the close-up photographs of the car for the gallery.

uv run --no-project --python 3.13 --with bpy python stills.py <car-raw.glb> <shot> <out> <w> <n>
"""

import math
import sys

import bpy  # isort: skip  (it makes the next import possible)
from mathutils import Vector  # isort: skip

CAR, SHOT, OUT, WIDTH, SAMPLES = sys.argv[1], sys.argv[2], sys.argv[3], *map(int, sys.argv[4:6])
MIDDLE = 1.0215

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=CAR)
scene = bpy.context.scene
parts = {o.name: o for o in scene.objects if o.type == "MESH"}
for o in parts.values():
    o.location.x -= MIDDLE
    o.rotation_mode = "XYZ"
bpy.context.view_layer.update()


def surface(name, color, rough, metal=0.0, coat=0.0, grain=0.0, scale=400.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    p = t.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = 0.02
    if grain:
        place, noise, bump = (
            t.nodes.new(f"ShaderNode{n}") for n in ("TexCoord", "TexNoise", "Bump")
        )
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 4
        bump.inputs["Strength"].default_value = grain
        bump.inputs["Distance"].default_value = 0.002
        t.links.new(place.outputs["Object"], noise.inputs["Vector"])
        t.links.new(noise.outputs[0], bump.inputs["Height"])
        t.links.new(bump.outputs[0], p.inputs["Normal"])
    return m


def painted():
    """Teal with flakes, the two orange cuts and the ink tail, as on the site."""
    m = surface("paint", (0.002, 0.15, 0.18), 0.3, 0.45, 1, 0.1, 900)
    t = m.node_tree
    place, split = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeSeparateXYZ")
    lean, minus = t.nodes.new("ShaderNodeMath"), t.nodes.new("ShaderNodeMath")
    lean.operation, minus.operation = "MULTIPLY", "SUBTRACT"
    lean.inputs[1].default_value = 0.95
    shift = t.nodes.new("ShaderNodeMath")
    shift.inputs[1].default_value = 1
    half = t.nodes.new("ShaderNodeMath")
    half.operation = "MULTIPLY"
    half.inputs[1].default_value = 0.5
    ramp = t.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    teal, orange, ink = (0.002, 0.15, 0.18, 1), (0.78, 0.1, 0.002, 1), (0.003, 0.016, 0.02, 1)
    stops = [(0, teal), (0.425, orange), (0.437, teal), (0.46, orange), (0.52, ink)]
    e = ramp.color_ramp.elements
    e[0].color = teal
    e[1].position, e[1].color = 1, ink
    for at, color in stops[1:]:
        e.new((at + 1) / 2).color = color
    for a, b in (
        (place.outputs["Object"], split.inputs[0]),
        (split.outputs["X"], minus.inputs[0]),
        (split.outputs["Z"], lean.inputs[0]),
        (lean.outputs[0], minus.inputs[1]),
        (minus.outputs[0], shift.inputs[0]),
        (shift.outputs[0], half.inputs[0]),
        (half.outputs[0], ramp.inputs[0]),
        (ramp.outputs[0], t.nodes["Principled BSDF"].inputs["Base Color"]),
    ):
        t.links.new(a, b)
    return m


def wheel():
    """Rubber, an orange line, a bright rim and a dark cover, by distance from the axle."""
    m = surface("tyre", (0.012, 0.012, 0.013), 0.5, 0, 0, 0.2, 260)
    t = m.node_tree
    p = t.nodes["Principled BSDF"]
    place, split = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeSeparateXYZ")
    flat, far = t.nodes.new("ShaderNodeCombineXYZ"), t.nodes.new("ShaderNodeVectorMath")
    far.operation = "LENGTH"
    size = t.nodes.new("ShaderNodeMath")
    size.operation, size.inputs[1].default_value = "DIVIDE", 0.1415
    t.links.new(place.outputs["Object"], split.inputs[0])
    t.links.new(split.outputs["X"], flat.inputs["X"])
    t.links.new(split.outputs["Z"], flat.inputs["Z"])
    t.links.new(flat.outputs[0], far.inputs[0])
    t.links.new(far.outputs["Value"], size.inputs[0])
    bands = [
        (0, (0.03, 0.035, 0.038), 1),
        (0.665, (0.72, 0.74, 0.76), 1),
        (0.715, (0.012, 0.012, 0.013), 0),
        (0.83, (0.85, 0.12, 0.003), 0),
        (0.865, (0.012, 0.012, 0.013), 0),
    ]
    for socket in ("Base Color", "Metallic"):
        ramp = t.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "CONSTANT"
        e = ramp.color_ramp.elements
        while len(e) < len(bands):
            e.new(0.5)
        for stop, (at, color, metal) in zip(e, bands, strict=True):
            stop.position = at
            stop.color = (*color, 1) if socket == "Base Color" else (metal, metal, metal, 1)
        t.links.new(size.outputs[0], ramp.inputs[0])
        t.links.new(ramp.outputs[0], p.inputs[socket])
    p.inputs["Roughness"].default_value = 0.42
    return m


looks = {
    "body": painted(),
    "nose": surface("orange", (0.8, 0.12, 0.003), 0.36, 0, 0.5, 0.08),
    "halo": surface("black", (0.01, 0.01, 0.011), 0.3, 0, 0.6),
    "ballast": surface("tungsten", (0.2, 0.2, 0.215), 0.3, 1, 0, 0.12, 250),
    "steel": surface("steel", (0.74, 0.76, 0.79), 0.16, 1, 0, 0.03, 900),
    "tyre": wheel(),
    "nylon": surface("nylon", (0.62, 0.62, 0.59), 0.55, 0, 0, 0.12),
}
looks["rearwing"] = looks["nose"]
for name, o in parts.items():
    kind = name.split("_")[0]
    kind = {
        "wheel": "tyre",
        "bearing": "steel",
        "axle": "steel",
        "tube": "nylon",
        "tether": "nylon",
    }.get(kind, kind)
    o.data.materials.clear()
    o.data.materials.append(looks[kind])


def aim(o, to):
    o.rotation_euler = (Vector(to) - o.location).to_track_quat("-Z", "Y").to_euler()


def light(at, size, watts, to=(0, 0, 0.2), color=(1, 1, 1)):
    d = bpy.data.lights.new("l", "AREA")
    d.shape, d.size, d.size_y = "RECTANGLE", *size
    d.energy, d.color = watts, color
    o = bpy.data.objects.new("l", d)
    o.location = at
    scene.collection.objects.link(o)
    aim(o, to)


def camera(at, to, lens, focus, stop):
    d = bpy.data.cameras.new("c")
    d.lens = lens
    d.dof.use_dof = True
    d.dof.focus_distance = (Vector(focus) - Vector(at)).length
    d.dof.aperture_fstop = stop
    o = bpy.data.objects.new("c", d)
    o.location = at
    scene.collection.objects.link(o)
    aim(o, to)
    scene.camera = o


def studio(floor, wall, power=0.6, rough=0.5):
    w = bpy.data.worlds.new("w")
    scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (*wall, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = power
    curve = [(-9, 0), (3, 0)]
    curve += [
        (3 + 2 * math.sin(a / 14 * 1.57), 2 - 2 * math.cos(a / 14 * 1.57)) for a in range(1, 15)
    ]
    curve += [(5, 12)]
    points = [(x, y, z) for x in (-40, 40) for y, z in curve]
    n = len(curve)
    mesh = bpy.data.meshes.new("sweep")
    mesh.from_pydata(points, [], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)])
    for f in mesh.polygons:
        f.use_smooth = True
    mesh.materials.append(surface("sweep", floor, rough))
    scene.collection.objects.link(bpy.data.objects.new("sweep", mesh))


ORANGE, TEAL, PAPER, INK = (
    (0.86, 0.13, 0.002),
    (0.002, 0.15, 0.17),
    (0.86, 0.85, 0.81),
    (0.003, 0.02, 0.025),
)
if SHOT == "nose":
    studio(TEAL, TEAL, 0.7)
    light((-0.6, 0.1, 2.3), (3.2, 0.5), 60, (-0.8, 0, 0.1))
    light((-3.2, 1.6, 0.9), (0.3, 2), 55, (-0.8, 0, 0.1), (1, 0.93, 0.85))
    light((-1.8, -2.6, 1.2), (1.6, 0.5), 22, (-0.8, 0, 0.1))
    camera((-2.35, -1.25, 0.34), (-0.62, 0.02, 0.17), 80, (-0.93, -0.05, 0.1), 2.2)
elif SHOT == "tail":
    studio(INK, INK, 0.5, 0.22)
    light((2.4, 1.6, 1.7), (0.35, 2.6), 90, (0.6, 0, 0.3), (0.75, 0.95, 1))
    light((0.2, 0.3, 2.5), (3.4, 0.3), 55, (0.4, 0, 0.3))
    light((2.8, -1.9, 0.7), (0.3, 1.6), 38, (0.9, 0, 0.3), (1, 0.6, 0.3))
    camera((2.75, -1.75, 0.62), (0.42, 0, 0.27), 62, (0.93, -0.2, 0.42), 2.8)
elif SHOT == "wheel":
    studio(PAPER, PAPER, 0.5)
    light((-0.4, -0.2, 2.4), (3, 0.6), 60, (-0.6, -0.2, 0.15))
    light((-2.6, -1.2, 0.9), (0.4, 1.8), 34, (-0.6, -0.2, 0.15))
    light((1.4, -2.4, 1.6), (1.5, 0.5), 26, (-0.6, -0.2, 0.15))
    camera((-1.45, -1.75, 0.3), (-0.42, -0.1, 0.2), 85, (-0.62, -0.32, 0.17), 2.4)
elif SHOT == "laid":
    # Every part laid out flat, seen from straight above.
    studio(ORANGE, (1, 0.95, 0.9), 0.55, 0.6)
    spots = {
        "body": (-0.1, 0.3, 0), "nose": (-1.42, 0.35, 0), "rearwing": (1.32, 0.45, 0),
        "halo": (-0.55, -0.32, 0),
        "wheel_front_left": (-1.55, -0.38, 1), "wheel_front_right": (-1.17, -0.38, 1),
        "wheel_rear_left": (1.17, -0.38, 1), "wheel_rear_right": (1.55, -0.38, 1),
        "axle_front": (0.1, -0.22, 2), "axle_rear": (0.1, -0.31, 2), "tube_front": (0.1, -0.42, 2),
        "tube_rear": (0.1, -0.52, 2), "ballast": (0.58, -0.25, 0),
        "tether_front": (0.5, -0.45, 0), "tether_rear": (0.68, -0.45, 0),
    }  # fmt: skip
    for i in range(8):
        spots[f"bearing_{i + 1}"] = (-0.62 + i * 0.075, -0.62, 1)
    for name, (x, y, way) in spots.items():
        o = parts[name]
        if way:
            o.rotation_euler = (math.pi / 2, 0, math.pi / 2 if way == 2 else 0)
        if way == 2:
            o.rotation_euler = (0, 0, math.pi / 2)
        bpy.context.view_layer.update()
        low = min((o.matrix_world @ Vector(c)).z for c in o.bound_box) - o.location.z
        o.location = (x, y, -low + 0.002)
    light((-1.8, 1.6, 3.4), (1.2, 1.2), 150)
    light((2, -1, 4), (4, 4), 60)
    camera((0, -0.12, 6.2), (0, -0.119, 0), 62, (0, 0, 0.1), 8)
else:
    raise SystemExit(f"no shot called {SHOT}")

r = scene.render
r.engine = "CYCLES"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.cycles.adaptive_threshold = 0.03
r.resolution_x, r.resolution_y = WIDTH, WIDTH * 5 // 8
r.filepath = OUT
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - High Contrast"
scene.view_settings.exposure = {"wheel": -0.35, "laid": -0.5, "tail": 1.1}.get(SHOT, 0.5)
bpy.ops.render.render(write_still=True)
print("OK", SHOT)
