"""The entrance. A feather falls out of the dark, writes one line in gold, is let go, and where it touches the ground the
film begins.

python apps/team/cinema/quill.py <car.npz> <art folder> <out folder> feather [--at .5 | --run COUNT FIRST LAST EVERY]

The feather is grown, not drawn: a shaft that is cut to a pen, barbs that leave it on both sides and part here and there,
and on each barb the small hooks that hold a real feather together. All of it are hairs, which Cycles knows how to light.
What it writes is `written.npz` (tools/write.py --film): for each spot when it is written, and how thick the gold is.
One unit is ten centimetres. The line lies on the ground, its letters stand towards +y.
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import cut
import kit
import lens as glass
from works import cycles

COUNT = cut.ENTRANCE["feather"]
FALL, WRITE, LET, TOUCH = 54, 164, 178, 200  # frames: the pen is down, the last stroke, nobody holds it, the ground
WIDE = 6.4  # how long the line is
LONG = 1.95  # the feather


def soft(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


INK = np.load(HERE / "written.npz")
HIGH = WIDE * INK["when"].shape[0] / INK["when"].shape[1]
PEN = np.c_[(INK["pen"][:, 0] - 0.5) * WIDE, (0.5 - INK["pen"][:, 1]) * HIGH]


def pen_at(f: float) -> Vector:
    u = min(1.0, max(0.0, (f - FALL) / (WRITE - FALL))) * (len(PEN) - 1)
    i = min(len(PEN) - 2, int(u))
    p = PEN[i] + (PEN[i + 1] - PEN[i]) * (u - i)
    return Vector((p[0], p[1], 0.012))


# --- the feather ------------------------------------------------------------------------------------


def hairs(name: str, lines: np.ndarray, thick: np.ndarray, tone: np.ndarray, look):
    """Many hairs of one length: places (n, points, 3), radius (n, points), and a number that colours them (n, points)."""
    n, k = lines.shape[:2]
    data = bpy.data.hair_curves.new(name)
    data.add_curves([k] * n)
    data.position_data.foreach_set("vector", lines.astype(np.float32).ravel())
    data.attributes.new("radius", "FLOAT", "POINT").data.foreach_set("value", thick.astype(np.float32).ravel())
    data.attributes.new("tone", "FLOAT", "POINT").data.foreach_set("value", tone.astype(np.float32).ravel())
    data.materials.append(look)
    o = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(o)
    return o


def shaft(u: np.ndarray) -> np.ndarray:
    """The middle line, from the point (0) to the tip (1): almost straight where one holds it, bent back at the end."""
    u = np.asarray(u, float)
    return np.stack([LONG * u * (1 - 0.035 * u**2), LONG * (0.012 * np.sin(3 * u) + 0.075 * u**2.6), LONG * (0.05 * u - 0.115 * u**2.4)], -1)


def gilded() -> bpy.types.Material:
    """A golden eagle's feather, and gold leaf that wore off towards the shaft."""
    look = bpy.data.materials.new("feather")
    tree, body = look.node_tree, look.node_tree.nodes["Principled BSDF"]
    tone = tree.nodes.new("ShaderNodeAttribute")
    tone.attribute_name = "tone"
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    marks = ((0.0, (0.016, 0.006, 0.002)), (0.30, (0.11, 0.042, 0.010)), (0.62, (0.60, 0.29, 0.060)), (1.0, (1.0, 0.64, 0.22)))
    while len(ramp.color_ramp.elements) < len(marks):
        ramp.color_ramp.elements.new(0.5)
    for e, (at, c) in zip(ramp.color_ramp.elements, marks, strict=True):
        e.position, e.color = at, (*c, 1)
    tree.links.new(tone.outputs["Fac"], ramp.inputs[0])
    tree.links.new(ramp.outputs[0], body.inputs["Base Color"])
    metal = tree.nodes.new("ShaderNodeMapRange")
    for i, v in enumerate((0.25, 0.9, 0.15, 0.85), 1):
        metal.inputs[i].default_value = v
    tree.links.new(tone.outputs["Fac"], metal.inputs[0])
    tree.links.new(metal.outputs[0], body.inputs["Metallic"])
    body.inputs["Roughness"].default_value = 0.34
    through = tree.nodes.new("ShaderNodeBsdfTranslucent")  # light shines through its edge
    tree.links.new(ramp.outputs[0], through.inputs[0])
    both = tree.nodes.new("ShaderNodeMixShader")
    both.inputs[0].default_value = 0.24
    tree.links.new(body.outputs[0], both.inputs[1])
    tree.links.new(through.outputs[0], both.inputs[2])
    tree.links.new(both.outputs[0], tree.nodes["Material Output"].inputs[0])
    return look


def feather(home, bent: float) -> None:
    """Grown around its shaft. `bent`: how much the air presses on it."""
    pick, look = np.random.default_rng(26), gilded()
    made = []
    v = np.linspace(0, 1, 15)
    for side, wide, count in ((1, 0.205, 950), (-1, 0.095, 850)):  # one side of a flight feather is wider
        u = 0.235 + 0.755 * (np.arange(count) + pick.uniform(-0.3, 0.3, count)) / count
        root, ahead = shaft(u), shaft(u + 0.004) - shaft(u)
        ahead /= np.linalg.norm(ahead, axis=1)[:, None]
        across = np.stack([-ahead[:, 1], ahead[:, 0], np.zeros(count)], 1) * side
        form = np.clip((u - 0.215) / 0.13, 0, 1) ** 0.6 * np.clip((1.012 - u) / 0.34, 0, 1) ** 0.55  # its outline
        size = LONG * wide * form * (1 + 0.012 * pick.normal(size=count))
        # Barbs hold together in bundles. Between two bundles the vane has parted, a few times deeply.
        cuts = np.sort(pick.uniform(0.25, 0.97, 13 if side > 0 else 8))
        deep = pick.uniform(0.01, 0.045, len(cuts)) * np.where(pick.random(len(cuts)) < 0.3, 2.3, 1)
        part = sum(d * np.exp(-np.abs(u - c) / 0.012) * np.sign(u - c) for c, d in zip(cuts, deep, strict=True))
        lean = math.radians(47 if side > 0 else 33) * (1 - 0.35 * u)
        bow = 0.32 + 0.12 * pick.normal(size=count) * 0.15
        turn = lean[:, None] * (1 - bow[:, None] * v[None] ** 1.3)
        step = size[:, None] / (len(v) - 1)
        along = np.cumsum(np.cos(turn) * step, 1) - np.cos(turn[:, :1]) * step
        out = np.cumsum(np.sin(turn) * step, 1) - np.sin(turn[:, :1]) * step
        along = along + part[:, None] * LONG * 0.55 * v[None] ** 1.5
        drop = -(0.42 + 0.9 * bent) * out**2 / (LONG * wide) * 0.55 + 0.004 * pick.normal(size=(count, 1)) * v[None]
        line = root[:, None] + ahead[:, None] * along[..., None] + across[:, None] * out[..., None] + np.array((0, 0, 1.0)) * drop[..., None]
        bars = 0.5 + 0.5 * np.sin(u * 46 + 0.7 * np.sin(u * 17))  # faint dark bars, as an eagle's have
        tone = 0.24 + 0.66 * v[None] ** 0.75 - 0.42 * (bars[:, None] ** 4) * (1 - 0.4 * v[None]) + 0.05 * pick.normal(size=(count, 1))
        tone = tone + 0.12 * (u[:, None] - 0.5)
        made.append(hairs("barbs", line, 0.0030 * (1 - 0.72 * v[None] ** 1.5) * np.ones((count, 1)), tone, look))
        # The hooks: on each barb a row to both sides, so fine that one sees them only as silk.
        rows = 34
        w = (np.arange(rows) + 0.5) / rows * 0.97
        i = np.minimum((w * (len(v) - 1)).astype(int), len(v) - 2)
        t = (w * (len(v) - 1) - i)[None, :, None]
        at = line[:, i] * (1 - t) + line[:, i + 1] * t
        way = line[:, i + 1] - line[:, i]
        way /= np.maximum(1e-9, np.linalg.norm(way, axis=2))[..., None]
        beside = np.cross(way, (0, 0, 1.0))
        beside /= np.maximum(1e-9, np.linalg.norm(beside, axis=2))[..., None]
        gap = LONG * 0.755 / count
        for s in (-1, 1):
            tip = way * gap * 1.5 + beside * s * gap * 1.15 + np.array((0, 0, 0.0012 * s))
            hook = np.stack([at, at + tip * 0.55 + (0, 0, 0.0012), at + tip], 2).reshape(-1, 3, 3)
            made.append(hairs("hooks", hook, np.tile((0.0011, 0.0009, 0.0003), (len(hook), 1)), np.repeat(np.interp(w, v, np.linspace(0, 1, len(v)))[None] * 0.62 + 0.27 - 0.36 * bars[:, None] ** 4, 3).reshape(-1, 3), look))
    # The down at its foot: loose, soft, it follows no order.
    n, k = 260, 16
    u = pick.uniform(0.195, 0.275, n)
    q = np.linspace(0, 1, k)
    a, size = pick.uniform(0, math.tau, n), LONG * pick.uniform(0.03, 0.10, n)
    curl = pick.normal(0, 1, (n, 4))
    root = shaft(u)
    line = root[:, None] + np.stack([size[:, None] * (0.75 * q + 0.10 * np.sin(5 * q + curl[:, :1])), size[:, None] * (np.cos(a)[:, None] * q + 0.22 * np.sin(6 * q + 3 * curl[:, 1:2]) * q),
                                     size[:, None] * (0.45 * np.sin(a)[:, None] * q + 0.20 * np.sin(5 * q + 3 * curl[:, 2:3]) * q)], -1)
    made.append(hairs("down", line, 0.0016 * (1 - 0.8 * q[None]) * np.ones((n, 1)), 0.62 + 0.25 * q[None] * np.ones((n, 1)), look))
    # The shaft: horn, cut to a point as a pen is, with gold still on the point.
    horn = bpy.data.materials.new("horn")
    tree, body = horn.node_tree, horn.node_tree.nodes["Principled BSDF"]
    own = tree.nodes.new("ShaderNodeAttribute")
    own.attribute_name = "own"
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    marks = ((0.0, (1.0, 0.68, 0.28)), (0.05, (1.0, 0.68, 0.28)), (0.075, (0.74, 0.60, 0.40)), (0.30, (0.60, 0.40, 0.20)), (1.0, (0.10, 0.045, 0.018)))
    while len(ramp.color_ramp.elements) < len(marks):
        ramp.color_ramp.elements.new(0.5)
    for e, (at_, c) in zip(ramp.color_ramp.elements, marks, strict=True):
        e.position, e.color = at_, (*c, 1)
    tree.links.new(own.outputs["Fac"], ramp.inputs[0])
    tree.links.new(ramp.outputs[0], body.inputs["Base Color"])
    wet = tree.nodes.new("ShaderNodeMapRange")
    for i, value in enumerate((0.045, 0.07, 1.0, 0.0), 1):
        wet.inputs[i].default_value = value
    tree.links.new(own.outputs["Fac"], wet.inputs[0])
    tree.links.new(wet.outputs[0], body.inputs["Metallic"])
    body.inputs["Roughness"].default_value, body.inputs["Subsurface Weight"].default_value = 0.24, 0.25
    body.inputs["Subsurface Radius"].default_value, body.inputs["Coat Weight"].default_value = (0.05, 0.025, 0.012), 0.5
    m = 220
    u = np.linspace(0, 1, m) ** 1.25
    line, points, faces, values = shaft(u), [], [], []
    for i in range(m):
        r = 0.026 * (1 - 0.93 * u[i] ** 0.8)
        point = min(1.0, u[i] / 0.055)  # the cut: from below it is taken away to a thin tongue
        ahead = shaft(u[i] + 0.004) - line[i]
        ahead /= np.linalg.norm(ahead)
        side = np.cross((0, 0, 1.0), ahead)
        side /= np.linalg.norm(side)
        up = np.cross(ahead, side)
        for s in range(20):
            b = math.tau * s / 20
            y, z = math.cos(b) * r * (0.10 + 0.90 * point**0.7), math.sin(b) * r
            z = max(z, r * (0.86 - 1.86 * point**1.6)) if point < 1 else z
            points.append(line[i] + side * y + up * (z - r * (1 - point) * 0.9))
            values.append(u[i])
        if i:
            faces += [(20 * i - 20 + s, 20 * i - 20 + (s + 1) % 20, 20 * i + (s + 1) % 20, 20 * i + s) for s in range(20)]
    mesh = bpy.data.meshes.new("shaft")
    mesh.from_pydata(np.array(points).tolist(), [], faces)
    mesh.shade_smooth()
    mesh.attributes.new("own", "FLOAT", "POINT").data.foreach_set("value", np.array(values, np.float32))
    mesh.materials.append(horn)
    o = bpy.data.objects.new("shaft", mesh)
    bpy.context.collection.objects.link(o)
    made.append(o)
    for o in made:
        o.parent = home


EYE_SIDE = Vector((-0.25, -0.86, 0.45))


def held(way: Vector, face: Vector) -> Matrix:
    """Its shaft along `way`, its broad side towards `face`."""
    x = way.normalized()
    z = (face - x * face.dot(x)).normalized()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()


def pose(f: float) -> tuple[Vector, Matrix]:
    """Where the point of the feather is, and how it is turned."""
    writing = Vector((0.70, 0.36, 0.58))
    if f < FALL:  # from side to side, turning against the way it swings; the point comes down last
        u = max(0.0, f / FALL)
        left = (1 - u) ** 1.15
        swing = math.sin(8.2 * u + 0.4) * left
        start = pen_at(FALL)
        p = start + Vector((1.0 * swing, 0.35 * left, 2.5 * left**1.25 + 0.05 * (1 - soft(u))))
        way = writing.lerp(Vector((0.95, 0.25, 0.22)), min(1.0, 1.4 * left)) + Vector((0, 0, 0.55 * swing))
        face = EYE_SIDE + Vector((0.5 * swing, 0, 0.9 * left))
        return p, held(way, face)
    p = pen_at(f)
    ahead = sum((pen_at(f + k + 1.5) - pen_at(f + k - 1.5) for k in (-6, -4, -2, 0, 2, 4, 6)), Vector()) / 7
    way = writing + Vector((0.9 * ahead.x, 0.7 * ahead.y, 0)) + Vector((0.02 * math.sin(f / 3.1), 0.02 * math.sin(f / 4.3), 0))
    face = EYE_SIDE + Vector((0.10 * math.sin(f / 9), 0, 0))
    if f <= LET:
        up = 0.10 * soft((f - WRITE - 2) / 10)
        return p + Vector((0.02, 0, up)), held(way, face)
    u = min(1.0, (f - LET) / (TOUCH - LET))  # it tips over, slowly at first
    fallen = Vector((0.93, -0.36, 0.045))
    w = u * u * (3 - 2 * u) * 0.35 + 0.65 * u**2.4
    return p + Vector((0.02 + 0.10 * w, -0.45 * w, 0.10 * (1 - w) + 0.45 * math.sin(math.pi * u) * 0.35 + 0.02)), held(way.lerp(fallen, w), face.lerp(Vector((0, -0.35, 1.0)), w))


def eye(f: float) -> tuple[Vector, Vector, float, Vector]:
    """Near the point while it writes, then back until one can read all of it."""
    late = Vector((sum(pen_at(f - 2.5 * k).x for k in range(9)) / 9, sum(pen_at(f - 2.5 * k).y for k in range(9)) / 9 * 0.4, 0))
    near = soft((f - 10) / 44)
    back = soft((f - WRITE + 46) / 58)
    look = (late + Vector((0.42, 0.20, 0.30 + 0.45 * (1 - near)))).lerp(Vector((0.42, 0.16, 0.16)), back)
    far = 6.4 - 1.5 * near + 6.0 * back
    a = math.radians(30 + 6 * near + 14 * back)
    side = -0.10 + 0.0008 * f
    where = look + Vector((side * math.cos(a), -math.cos(a), math.sin(a))).normalized() * far
    p, turn = pose(f)
    return where, look, 50, p + turn @ Vector((0.45 * (1 - back), 0, 0))


# --- what is written, and what it lies on ------------------------------------------------------------


def written(f: float) -> None:
    now = (f - FALL) / (WRITE - FALL)
    if now <= 0:
        return
    when, high = INK["when"], INK["high"]
    here = (when <= now) & (high > 0.02)
    if not here.any():
        return
    h, w = when.shape
    index = -np.ones((h, w), int)
    grown = here.copy()  # one spot more on each side, down on the ground
    for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        grown |= np.roll(here, (a, b), (0, 1))
    ys, xs = np.nonzero(grown)
    index[ys, xs] = np.arange(len(ys))
    fresh = np.clip((now - when[ys, xs]) * (WRITE - FALL) / 24, 0, 9)  # seconds since it was written
    z = np.where(here[ys, xs], high[ys, xs] ** 0.8, 0) * 0.030 * (1 + 0.35 * np.exp(-fresh * 2.4))
    z *= np.clip(fresh * 12 + 0.25, 0, 1)
    points = np.c_[(xs / w - 0.5) * WIDE, (0.5 - ys / h) * HIGH, z + 0.0004]
    a, b, c, d = index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]
    full = (a >= 0) & (b >= 0) & (c >= 0) & (d >= 0)
    mesh = bpy.data.meshes.new("gold")
    mesh.from_pydata(points.tolist(), [], np.stack([a[full], b[full], c[full], d[full]], 1).tolist())
    mesh.shade_smooth()
    mesh.attributes.new("fresh", "FLOAT", "POINT").data.foreach_set("value", fresh.astype(np.float32))
    look = bpy.data.materials.new("gold")
    tree, body = look.node_tree, look.node_tree.nodes["Principled BSDF"]
    body.inputs["Base Color"].default_value, body.inputs["Metallic"].default_value = (1.0, 0.66, 0.26, 1), 1.0
    age = tree.nodes.new("ShaderNodeAttribute")
    age.attribute_name = "fresh"
    rough = tree.nodes.new("ShaderNodeMapRange")  # wet it is a mirror, dry it is leaf
    for i, v in enumerate((0.0, 1.6, 0.05, 0.27), 1):
        rough.inputs[i].default_value = v
    tree.links.new(age.outputs["Fac"], rough.inputs[0])
    grain = tree.nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value, grain.inputs["Detail"].default_value = 60, 6
    tree.links.new(tree.nodes.new("ShaderNodeTexCoord").outputs["Object"], grain.inputs["Vector"])
    add = tree.nodes.new("ShaderNodeMath")
    add.operation, add.inputs[2].default_value = "MULTIPLY_ADD", 0.0
    tree.links.new(rough.outputs[0], add.inputs[0])
    span = tree.nodes.new("ShaderNodeMapRange")
    for i, v in enumerate((0.3, 0.7, 0.7, 1.3), 1):
        span.inputs[i].default_value = v
    tree.links.new(grain.outputs[0], span.inputs[0])
    tree.links.new(span.outputs[0], add.inputs[1])
    tree.links.new(add.outputs[0], body.inputs["Roughness"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.25, 0.01
    tree.links.new(grain.outputs[0], bump.inputs["Height"])
    tree.links.new(bump.outputs[0], body.inputs["Normal"])
    mesh.materials.append(look)
    bpy.context.collection.objects.link(bpy.data.objects.new("gold", mesh))


def ground() -> None:
    """Black stone, polished once and touched since."""
    look = bpy.data.materials.new("stone")
    tree, body = look.node_tree, look.node_tree.nodes["Principled BSDF"]
    here = tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    cloud, fine = tree.nodes.new("ShaderNodeTexNoise"), tree.nodes.new("ShaderNodeTexNoise")
    for n, scale, detail in ((cloud, 0.9, 9), (fine, 34, 8)):
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        tree.links.new(here, n.inputs["Vector"])
    tone, rough = tree.nodes.new("ShaderNodeValToRGB"), tree.nodes.new("ShaderNodeMapRange")
    tone.color_ramp.elements[0].color, tone.color_ramp.elements[1].color = (0.0022, 0.0024, 0.0030, 1), (0.0095, 0.0095, 0.0105, 1)
    tree.links.new(cloud.outputs[0], tone.inputs[0])
    tree.links.new(tone.outputs[0], body.inputs["Base Color"])
    for i, v in enumerate((0.35, 0.65, 0.20, 0.42), 1):
        rough.inputs[i].default_value = v
    tree.links.new(cloud.outputs[0], rough.inputs[0])
    tree.links.new(rough.outputs[0], body.inputs["Roughness"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.10, 0.01
    tree.links.new(fine.outputs[0], bump.inputs["Height"])
    tree.links.new(bump.outputs[0], body.inputs["Normal"])
    bpy.ops.mesh.primitive_plane_add(size=80)
    bpy.context.object.data.materials.append(look)


def lamp(where, to, size, watts, colour, stone=0.0, spread=180.0) -> None:
    """`stone`: how much of it the ground gets. What is polished and flat would show the lamp as a grey cloud."""
    for much, others in ((1.0, True), (stone, False)):
        if not much:
            continue
        light = bpy.data.lights.new("lamp", "AREA")
        light.shape, light.size, light.size_y, light.energy, light.color = "RECTANGLE", *size, watts * much, colour
        light.spread = math.radians(spread)
        o = bpy.data.objects.new("lamp", light)
        o.location = where
        o.rotation_euler = (Vector(to) - Vector(where)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(o)
        o.light_linking.receiver_collection = kit.group("bright" if others else "stone")


def light(f: float) -> None:
    for o in bpy.data.objects:
        if o.type in ("MESH", "CURVES"):
            home = kit.group("stone" if o.name.startswith("Plane") else "bright")
            for c in tuple(o.users_collection):
                c.objects.unlink(o)
            home.objects.link(o)
    p, turn = pose(f)
    come = soft(f / 20)
    body = p + turn @ Vector((LONG * 0.55, 0, 0))
    # The feather: from behind, so that its edge glows and light comes through it; a soft warm sheet before it; a cold line.
    lamp(body + Vector((0.8, 3.0, 2.2)), body, (1.4, 0.9), 300 * come, (1.0, 0.80, 0.54), 0.0, 60)
    lamp(body + Vector((-3.0, 1.2, 1.6)), body, (0.5, 2.0), 60 * come, (0.66, 0.80, 1.0), 0.0, 90)
    lamp(body + Vector((-0.8, -3.4, 2.2)), body, (2.6, 1.6), 42 * come, (1.0, 0.86, 0.68), 0.0, 100)
    # The gold: it is what it mirrors. A long sheet behind, a narrow one that wanders, darkness between them.
    drift = 1.2 * math.sin(f / 46)
    lamp((p.x * 0.6, 4.6, 3.4), (p.x * 0.6, 0, 0), (9, 1.6), 260 * come, (1.0, 0.84, 0.62), 0.004)
    lamp((-3.2 + drift, 1.0, 4.4), (0, 0, 0), (0.7, 4.0), 150 * come, (1.0, 0.92, 0.80), 0.0)
    lamp((5.2, 2.0, 2.2), (1, 0, 0), (0.3, 3.0), 70 * come, (0.60, 0.77, 1.0), 0.012)
    lamp((p.x - 0.6, -0.8, 3.0), (p.x, 0, 0), (0.6, 0.6), 24 * come, (1.0, 0.62, 0.30), 0.045, 60)  # a pool of light around the pen


def dust(f: float) -> None:
    pick = np.random.default_rng(4)
    p = pick.uniform((-4, -2.5, 0.1), (4, 3, 3.6), (240, 3)) + np.c_[np.sin(f / 60 + pick.uniform(0, 6, 240)) * 0.12, np.zeros(240), -0.0016 * f * np.ones(240)]
    look = kit.plain("dust", (1.0, 0.88, 0.7), 0.6)
    size = pick.uniform(0.0016, 0.0050, 240)
    tetra = np.array(((1, 0, -0.4), (-0.5, 0.9, -0.4), (-0.5, -0.9, -0.4), (0, 0, 1)))
    points = (p[:, None] + tetra[None] * size[:, None, None]).reshape(-1, 3)
    faces = [tuple(4 * i + k for k in t) for i in range(240) for t in ((0, 1, 3), (1, 2, 3), (2, 0, 3), (0, 2, 1))]
    mesh = bpy.data.meshes.new("dust")
    mesh.from_pydata(points.tolist(), [], faces)
    mesh.materials.append(look)
    bpy.context.collection.objects.link(bpy.data.objects.new("dust", mesh))


def build(f: float) -> None:
    scene = bpy.context.scene
    home = bpy.data.objects.new("feather", None)
    scene.collection.objects.link(home)
    fall = 1 - soft(f / FALL)
    feather(home, 0.25 * fall + (0.5 * math.sin(math.pi * min(1.0, max(0.0, (f - LET) / (TOUCH - LET)))) if f > LET else 0.0))
    written(f)
    ground()
    dust(f)
    light(f)
    data = bpy.data.cameras.new("camera")
    camera = bpy.data.objects.new("camera", data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    home.rotation_mode = camera.rotation_mode = "QUATERNION"
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    shutter = 0.5
    for part in (-0.5, 0.0, 0.5):
        now, key = f + part * shutter, 1 + part * shutter
        p, turn = pose(now)
        for o, where, q in ((home, p, turn.to_quaternion()), (camera, eye(now)[0], (eye(now)[1] - eye(now)[0]).to_track_quat("-Z", "Y"))):
            o.location = where
            q.make_compatible(o.rotation_quaternion)
            o.rotation_quaternion = q
            o.keyframe_insert("location", frame=key)
            o.keyframe_insert("rotation_quaternion", frame=key)
    scene.render.use_motion_blur, scene.render.motion_blur_shutter, scene.render.motion_blur_position = True, shutter, "CENTER"
    scene.frame_set(1)
    where, look, data.lens, sharp = eye(f)
    data.clip_start = 0.02
    data.dof.use_dof, data.dof.aperture_blades = True, 9
    data.dof.aperture_fstop = 0.30 + 0.40 * soft((f - WRITE + 46) / 58)  # as near as ten centimetres really are
    data.dof.focus_distance = max(0.2, (sharp - where).dot((look - where).normalized()))
    world = bpy.data.worlds.new("dark")
    scene.world = world
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.0010, 0.0013, 0.0020, 1)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("car")
    p.add_argument("art", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("shot")
    p.add_argument("--at", type=float, nargs="+", default=[0.5])
    p.add_argument("--run", type=int, nargs=4)
    p.add_argument("--wide", type=int, default=960)
    p.add_argument("--samples", type=int, default=32)
    a = p.parse_args()
    if a.run:
        _, start, last, every = a.run
        wanted = [(f"{a.shot}/{i:04}", i) for i in range(start, last + 1, every)]
    else:
        wanted = [(f"{a.shot}-{round(t * 1000):04}", t * (COUNT - 1)) for t in a.at]
    for name, f in wanted:
        file = a.out.resolve() / f"{name}.png"
        if a.run and file.exists():
            continue
        begun = time.time()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        build(f)
        cycles(a.wide, a.samples, round(f * 997) % 9973)
        built = time.time()
        bpy.ops.render.render()
        file.parent.mkdir(parents=True, exist_ok=True)
        marks = [[0, 0, 1, "raw"]]
        if f >= TOUCH:  # it touches the ground, and there is light
            marks.append([0, 0, min(1.0, 0.35 + 0.25 * (f - TOUCH)), "white"])
        file.with_suffix(".json").write_text(json.dumps(marks))
        glass.develop(file)
        print(f"{a.shot} at {f}: built in {built - begun:.1f} s, {time.time() - built:.1f} s")


if __name__ == "__main__":
    main()
