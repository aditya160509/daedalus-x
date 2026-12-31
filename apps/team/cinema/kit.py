"""The tools of the film: places in millimetres of the car, lamps, camera, boxes, dust and mist.

The car is 20 cm long and is filmed as if it were five metres: SCALE is the only place that says so.
"""

import math

import bpy
import metal
import numpy as np
from mathutils import Euler, Vector

SCALE = 0.025  # metres of film for one millimetre of car
MIDDLE = 53.9  # mm: halfway along the car
BORE = 31.2  # height of the gas chamber's axis, mm
Triple = tuple[float, float, float]
WARM, WHITE, COLD = (1.0, 0.86, 0.7), (1.0, 0.92, 0.82), (0.5, 0.72, 1.0)
GLINTS: list[tuple[Triple, float, str]] = []  # lights that burn into the lens: place, size, kind


def at(x: float, y: float, z: float) -> Vector:
    """A place in millimetres of the real car: x from its middle to the tail, y left, z up."""
    return Vector(((x + MIDDLE) * SCALE, y * SCALE, z * SCALE))


def group(name: str):
    """A named set of things, made when first asked for."""
    found = bpy.data.collections.get(name)
    if not found:
        found = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(found)
    return found


def lamp(
    where: Triple,
    to: Triple,
    size: tuple[float, float],
    glow: float,
    colour: Triple,
    only=False,
    car_only=False,
    hard=0,
):
    """A sheet or strip of light. `glow` is how bright it looks in a mirror: 1 is white paper.

    Metal shows the lamp itself, so its looks are set, not its power. It fades to all sides, or with
    `hard` = 1 or -1 it is full at one long side and fades to the other: that edge draws the shape.
    `only` makes it a reflection and nothing else: matte things never see it.
    """
    light = bpy.data.lights.new("lamp", "AREA")
    light.shape = "RECTANGLE"
    light.size, light.size_y = (v * SCALE for v in size)
    light.energy, light.color = glow * math.pi * light.size * light.size_y, colour
    light.cycles.max_bounces = 1 if only else 4
    tree = light.node_tree

    def sums(op, a, b, c=0.0):
        n = tree.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b, c)):
            if hasattr(v, "node"):
                tree.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    split = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(tree.nodes.new("ShaderNodeNewGeometry").outputs["Parametric"], split.inputs[0])
    fall = None
    for way, side in ((split.outputs[0], 0), (split.outputs[1], hard)):
        away = sums("SUBTRACT", way, {0: 0.5, 1: 0.0, -1: 1.0}[side])
        soft = sums("MULTIPLY_ADD", sums("MULTIPLY", away, away), -0.98 if side else -3.7, 1.0)
        fall = sums("MULTIPLY", fall, soft) if fall else soft
    tree.links.new(fall, tree.nodes["Emission"].inputs["Strength"])
    o = bpy.data.objects.new("lamp", light)
    o.visible_diffuse = not only
    if only or car_only:  # else wet floors mirror the lamp as a pale square
        o.light_linking.receiver_collection = group("car")
    bpy.context.collection.objects.link(o)
    o.location = at(*where)
    o.rotation_euler = (at(*to) - at(*where)).to_track_quat("-Z", "Y").to_euler()
    return o


def black(where: Triple, to: Triple, size: tuple[float, float]) -> None:
    """A black cloth that only the metal sees. It cuts a highlight off where the shape turns."""
    bpy.ops.mesh.primitive_plane_add(size=1)
    o = bpy.context.object
    o.scale = (size[0] * SCALE, size[1] * SCALE, 1)
    o.location = at(*where)
    o.rotation_euler = (at(*to) - at(*where)).to_track_quat("Z", "Y").to_euler()
    o.data.materials.append(plain("cloth", (0.0, 0.0, 0.0), 1.0))
    o.visible_camera = o.visible_diffuse = o.visible_shadow = False


def plain(name: str, colour: Triple, rough: float, metallic=0.0, glow=0.0):
    """One colour. For small things, and things out of focus."""
    look = bpy.data.materials.get(name)
    if not look:
        look = bpy.data.materials.new(name)
        body = look.node_tree.nodes["Principled BSDF"]
        body.inputs["Base Color"].default_value = (*colour, 1)
        body.inputs["Roughness"].default_value = rough
        body.inputs["Metallic"].default_value = metallic
        body.inputs["Emission Color"].default_value = (*colour, 1)
        body.inputs["Emission Strength"].default_value = glow
    return look


def sway(seconds: float, seed: int) -> float:
    """A slow wander between -1 and 1 that never repeats: what a heavy tripod does."""
    total = 0.0
    for swing, share in ((50 / 24, 0.8), (20 / 24, 0.2)):
        x = seconds / swing + 31.7 * seed
        k = math.floor(x)
        a, b = (np.random.default_rng((seed, j + 9999, round(swing * 10))).uniform(-1, 1) for j in (k, k + 1))
        u = x - k
        total += share * (a + (b - a) * u * u * (3 - 2 * u))
    return total


def place(eye: Triple, look: Triple, seconds: float, seed: int, loose=0.0007, tilt=0.0):
    """Where the camera stands and how it is turned, with its drift."""
    turn = (at(*look) - at(*eye)).to_track_quat("-Z", "Y")
    drift = Euler((loose * sway(seconds, seed), loose * sway(seconds, seed + 1), math.radians(tilt)))
    return at(*eye), turn @ drift.to_quaternion()


def camera(eye: Triple, look: Triple, lens: float, stop: float, focus: Triple):
    c = bpy.data.cameras.new("camera")
    o = bpy.data.objects.new("camera", c)
    bpy.context.collection.objects.link(o)
    bpy.context.scene.camera = o
    o.rotation_mode = "QUATERNION"
    o.location, o.rotation_quaternion = place(eye, look, 0, 1, 0.0)
    c.lens, c.clip_start, c.clip_end = lens, 0.02, 500
    c.dof.use_dof, c.dof.aperture_fstop, c.dof.aperture_blades = True, stop, 9
    ahead = o.rotation_quaternion @ Vector((0, 0, -1))
    c.dof.focus_distance = max(0.05, (at(*focus) - at(*eye)).dot(ahead))
    return o


def mix(a: Triple, b: Triple, t: float) -> Triple:
    return tuple(p + (q - p) * t for p, q in zip(a, b, strict=True))


def _thing(name: str, points, faces, look, where=None):
    """A mesh made directly. Blender's operators get slower with every object in the scene."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(look)
    o = bpy.data.objects.new(name, mesh)
    if where is not None:
        o.location = where
    bpy.context.collection.objects.link(o)
    return o


def box(low: Triple, high: Triple, look):
    """A block between two corners, with its edges broken as a real one's are."""
    half = (at(*high) - at(*low)) / 2
    points = [(x * half.x, y * half.y, z * half.z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = _thing("box", points, faces, look, (at(*low) + at(*high)) / 2)
    edge = o.modifiers.new("edge", "BEVEL")
    edge.width, edge.segments = min(0.02, min(abs(v) for v in half) * 0.4), 2
    return o


def garage(door: float, long=1110.0, full=True) -> None:
    """The box the car waits in. The door before its nose sinks by `door`, 0 to 1."""
    wall, x = metal.painted(), -330.0
    for side in (-1, 1):
        for i in range(int(long // 24)):  # folded steel, one fold every 24 mm
            box((x + i * 24, side * 150 - 6, 0), (x + i * 24 + 13, side * 150 + 6, 210), wall)
        box((x, side * 156 - 1, 0), (x + long, side * 156 + 1, 210), wall)
        box((x - 8, side * 140 - 15, 0), (x + 8, side * 140 + 15, 210), wall)
    box((x, -157, 210), (x + long, 157, 214), wall)
    box((x - 8, -124, 176), (x + 8, 124, 210), wall)
    if not full:
        box((x + long, -157, 0), (x + long + 3, 157, 214), wall)
    for i in range(17):
        top = 11 + i * 10.4 - door * 178
        if top > 0:
            box((x - 4, -121.5, top - 10), (x + 4, 121.5, top), wall)
    if full:
        fittings(1, x + 40, x + 700, 141)
        fittings(-1, x + 40, x + 700, 141)
    if door < 1:  # a sheet behind the panels, so no light leaks between them
        box((x - 5.5, -121.5, 0), (x + 3, 121.5, 177.4 * (1 - door)), wall)


def shine(low: Triple, high: Triple, glow: float, fade=1.0, colour=None) -> None:
    """Something that is seen to glow. Lamps light the set but no camera sees them."""
    look = bpy.data.materials.new("shine")
    light = look.node_tree.nodes.new("ShaderNodeEmission")
    light.inputs["Color"].default_value = (*(colour or COLD), 1)
    # Brightest at the bottom, where the lit air of the hall is thickest.
    tree, high_up = look.node_tree, look.node_tree.nodes.new("ShaderNodeMapRange")
    split = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(tree.nodes.new("ShaderNodeNewGeometry").outputs["Position"], split.inputs[0])
    tree.links.new(split.outputs[2], high_up.inputs[0])
    for i, value in enumerate((low[2] * SCALE, high[2] * SCALE, glow, glow * fade), 1):
        high_up.inputs[i].default_value = value
    tree.links.new(high_up.outputs[0], light.inputs["Strength"])
    look.node_tree.links.new(light.outputs[0], look.node_tree.nodes["Material Output"].inputs[0])
    box(low, high, look)


def tube(a: Triple, b: Triple, r: float, look) -> None:
    """A pipe from a to b, `r` mm thick from its middle."""
    p, q = at(*a), at(*b)
    n, half = 24, (q - p).length / 2
    round_ = [(r * SCALE * math.cos(k * math.tau / n), r * SCALE * math.sin(k * math.tau / n)) for k in range(n)]
    points = [(x, y, z) for z in (-half, half) for x, y in round_]
    faces = [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    faces += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    o = _thing("pipe", points, faces, look, (p + q) / 2)
    o.rotation_euler = (q - p).to_track_quat("Z", "Y").to_euler()
    o.data.shade_smooth()
    o.data.set_sharp_from_angle(angle=0.6)


def fittings(side: float, x0: float, x1: float, out: float) -> None:
    """What hangs and stands along a wall: pipes with clamps, shelves, boxes."""
    dark, bare, rubber = metal.painted(), metal.steel(), metal.shell()
    y = side * out
    for z, r, look in ((150, 3.2, bare), (142, 2, dark), (187, 4.5, dark)):
        tube((x0, y, z), (x1, y, z), r, look)
        for k in range(int((x1 - x0) // 62)):
            x = x0 + 31 + k * 62
            box((x - 2, y - r - 1.2, z - r - 1.2), (x + 2, y + r + 1.2, z + r + 1.2), dark)
    pick = np.random.default_rng(7 if side > 0 else 11)
    x = x0 + 60
    while x < x1 - 90:
        wide, deep = pick.uniform(60, 95), 16.0
        near = y - side * deep
        low, high = sorted((y, near))
        for z in (28, 60, 92):
            box((x, low, z), (x + wide, high, z + 1.6), dark)
            spot = x + 3
            while spot < x + wide - 14:
                w, h = pick.uniform(8, 22), pick.uniform(7, 24)
                kind, stop = pick.random(), min(spot + w, x + wide)
                foot, middle = z + 1.6, (low + high) / 2
                if kind < 0.4:
                    box((spot, low + 2, foot), (stop, high - 2, foot + h), dark)
                elif kind < 0.62:  # tins and bottles
                    r, px = min(4.2, (stop - spot) / 2), spot + min(4.2, (stop - spot) / 2)
                    tube((px, middle, foot), (px, middle, foot + h * 0.8), r, bare)
                    tube((px, middle, foot), (px, middle, foot + h * 0.95), r * 0.35, dark)
                elif kind < 0.82 and w > 11:  # spare wheels, on edge
                    r = min(w, 22) / 2
                    px, pz = spot + r, foot + r
                    tube((px, low + 3, pz), (px, high - 3, pz), r, rubber)
                    tube((px, low + 2.6, pz), (px, high - 2.6, pz), r * 0.6, bare)
                spot += w + pick.uniform(1, 8)
        for px in (x, x + wide - 2):
            box((px, high - 2, 0), (px + 2, high, 118), dark)
            box((px, low, 0), (px + 2, low + 2, 118), dark)
        x += wide + pick.uniform(40, 120)


def dust(eye: Triple, look: Triple, t: float, count: int, near=0.25, far=1.3, size=0.11) -> None:
    """Specks that hang in the light and drift. Out of focus they turn into soft discs."""
    grain = Paintless.speck()
    pick = np.random.default_rng(23)
    a, b = np.array(eye, float), np.array(look, float)
    ahead = b - a
    long = np.linalg.norm(ahead)
    ahead /= long
    right = np.cross(ahead, (0, 0, 1))
    right /= np.linalg.norm(right)
    up = np.cross(right, ahead)
    for _ in range(count):
        deep = long * pick.uniform(near, far)
        u, v = pick.uniform(-0.55, 0.55, 2) * deep * (0.9, 0.42)
        drift = pick.normal((0, 0, -0.8), 1.6)
        p = a + ahead * deep + right * u + up * v + drift * t
        o = bpy.data.objects.new("speck", grain)
        o.location = at(*p)
        o.scale = [size * SCALE * pick.lognormal(0, 0.45)] * 3
        bpy.context.collection.objects.link(o)


FALLEN = [0.0]  # for how many frames the water in the air has been falling. 0: time stands still
DOWN = 0.34  # half of what a frame adds, in mm: the car is five metres long, so everything falls slowly


def _falls(o, r: float) -> None:
    """A drop on its way, or what it throws up where it has struck the wet floor."""
    high, f = o.location.z / SCALE, FALLEN[0]
    if not f:
        return
    down = math.sqrt(max(0.0, high - 0.5) / DOWN)
    if f < down:
        o.location.z -= DOWN * f * f * SCALE
        o.scale.z *= 1 + min(1.6, 0.13 * f)  # the shutter draws it out
        return
    age, x, y = f - down, o.location.x, o.location.y
    bpy.data.objects.remove(o)
    if age > 9 or r < 0.10:
        return
    pick = np.random.default_rng(int(1e4 * abs(x) + 1e5 * abs(y)) % 99991)
    for _ in range(7):  # a small crown
        a, out, up = pick.uniform(0, math.tau), pick.uniform(0.25, 0.8), pick.uniform(1.0, 2.2)
        z = up * age - DOWN * age * age
        if z > 0:
            p = bpy.data.objects.new("drop", bpy.data.meshes["drop"])
            p.location = (x + out * age * math.cos(a) * SCALE, y + out * age * math.sin(a) * SCALE, z * SCALE)
            p.scale = [min(0.32, 0.34 * r) * pick.uniform(0.6, 1.2) * SCALE] * 3
            bpy.context.collection.objects.link(p)


def _wobbled(mesh, k: int):
    """Water in the air is never a ball: it swings between flat and long, and some of it has just torn off."""
    name = f"drop{k}"
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    new, pick = mesh.copy(), np.random.default_rng(k + 40)
    new.name = name
    p = np.empty(len(new.vertices) * 3)
    new.vertices.foreach_get("co", p)
    p = p.reshape(-1, 3)
    d = p / np.maximum(1e-6, np.linalg.norm(p, axis=1))[:, None]
    r = 1 + 0.16 * pick.normal() * (1.5 * d[:, 2] ** 2 - 0.5)
    for _ in range(3):
        w = pick.normal(0, 1, 3)
        w /= np.linalg.norm(w)
        u = d @ w
        r += pick.uniform(-0.09, 0.09) * (2.5 * u**3 - 1.5 * u) + pick.uniform(-0.05, 0.05) * (1.5 * u**2 - 0.5)
    if k in (2, 5):  # a tail
        r += 0.55 * np.clip(d[:, 2], 0, 1) ** 7
    new.vertices.foreach_set("co", (d * r[:, None]).ravel())
    new.update()
    return new


def drops(middle: Triple, count: int, spread: Triple) -> None:
    """Water that hangs in the air because time has stopped."""
    look = bpy.data.materials.get("drop")
    if not look:
        look = bpy.data.materials.new("drop")
        body = look.node_tree.nodes["Principled BSDF"]
        for word, value in (("Transmission Weight", 1.0), ("Roughness", 0.0), ("IOR", 1.33), ("Base Color", (1, 1, 1, 1))):
            body.inputs[word].default_value = value
        mesh = bpy.data.meshes.new("drop")
        n, m, points, faces = 40, 24, [], []
        for j in range(m + 1):
            a = math.pi * j / m
            points += [(math.sin(a) * math.cos(math.tau * i / n), math.sin(a) * math.sin(math.tau * i / n), math.cos(a)) for i in range(n)]
        for j in range(m):
            faces += [(j * n + i, j * n + n + i, j * n + n + (i + 1) % n, j * n + (i + 1) % n) for i in range(n)]
        mesh.from_pydata(points, [], faces)
        mesh.shade_smooth()
        mesh.materials.append(look)
    if not count:
        return
    mesh, pick = bpy.data.meshes["drop"], np.random.default_rng(count)
    kinds = [_wobbled(mesh, k) for k in range(7)]
    for _ in range(count):
        p = [m_ + s_ * v for m_, s_, v in zip(middle, spread, pick.normal(0, 0.5, 3), strict=True)]
        o = bpy.data.objects.new("drop", kinds[len(bpy.data.objects) % 7])
        r = 0.16 * pick.lognormal(0, 0.55)
        o.location = at(p[0], p[1], max(0.6, abs(p[2])))
        o.scale = (r * SCALE, r * SCALE, r * pick.uniform(1.0, 1.5) * SCALE)
        o.rotation_euler = (pick.normal(0, 0.5), pick.normal(0, 0.5), 0)
        group("water").objects.link(o)
        _falls(o, r)


def drop(where: Triple, r: float) -> None:
    """One large drop, a little out of round, as falling water is."""
    drops(where, 0, (0, 0, 0))
    o = bpy.data.objects.new("drop", _wobbled(bpy.data.meshes["drop"], int(r * 97) % 7))
    o.location, o.scale = at(*where), (r * SCALE, 0.97 * r * SCALE, 1.06 * r * SCALE)
    o.rotation_euler = (0.2 * math.sin(37 * r), 0.2 * math.cos(53 * r), 0)
    group("water").objects.link(o)
    _falls(o, r)


class Paintless:
    """Shapes that are used many times and need no paint of their own."""

    @staticmethod
    def speck():
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
        o = bpy.context.object
        mesh = o.data
        bpy.data.objects.remove(o)
        look = bpy.data.materials.new("speck")
        look.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (
            0.45,
            0.44,
            0.42,
            1,
        )
        mesh.materials.append(look)
        return mesh


def air(low: Triple, high: Triple, dense: float, t: float) -> None:
    """Thin mist in one place only, with slow clouds in it."""
    look = bpy.data.materials.new("air")
    tree = look.node_tree
    mist = tree.nodes.new("ShaderNodeVolumePrincipled")
    mist.inputs["Anisotropy"].default_value = 0.55
    place = tree.nodes.new("ShaderNodeMapping")
    tree.links.new(tree.nodes.new("ShaderNodeNewGeometry").outputs["Position"], place.inputs[0])
    place.inputs["Location"].default_value = (-0.5 * t, 0.1 * t, 0.35 * t)
    cloud = tree.nodes.new("ShaderNodeTexNoise")
    cloud.inputs["Scale"].default_value, cloud.inputs["Detail"].default_value = 0.55, 3
    tree.links.new(place.outputs[0], cloud.inputs["Vector"])
    thick = tree.nodes.new("ShaderNodeMapRange")
    for i, value in enumerate((0.32, 0.7, dense * 0.25, dense * 1.9), 1):
        thick.inputs[i].default_value = value
    tree.links.new(cloud.outputs[0], thick.inputs[0])
    tree.links.new(thick.outputs[0], mist.inputs["Density"])
    tree.links.new(mist.outputs[0], tree.nodes["Material Output"].inputs["Volume"])
    tree.nodes.remove(tree.nodes["Principled BSDF"])
    box(low, high, look)


def ball(where: Triple, r: float, glow: float) -> None:
    """A round lamp far away, looked straight into."""
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=32, ring_count=16, radius=r * SCALE, location=at(*where)
    )
    look = bpy.data.materials.new("ball")
    tree = look.node_tree
    light = tree.nodes.new("ShaderNodeEmission")
    light.inputs["Color"].default_value = (0.75, 0.87, 1, 1)
    light.inputs["Strength"].default_value = glow
    tree.links.new(light.outputs[0], tree.nodes["Material Output"].inputs[0])
    bpy.context.object.data.materials.append(look)


def night(lit: float, x: float, tall: float) -> None:
    """The far side of the garage: a wall with its shelves, just bright enough to be there."""
    wall = metal.painted()
    for i in range(80):
        box((-960 + i * 24, 508, 0), (-947 + i * 24, 520, 330), wall)
    box((-1000, 520, 0), (1000, 524, 330), wall)
    fittings(1, -700, 700, 496)
    lamp((x - 60, 330, 300), (x, 520, tall), (420, 60), lit, COLD).visible_glossy = False
    for px, pz, colour in (
        (x + 118, 74, (1, 0.35, 0.1)),
        (x - 170, 99, (0.4, 0.8, 1)),
        (x + 260, 67, (1, 0.8, 0.5)),
    ):
        shine((px, 476, pz), (px + 1.6, 478, pz + 1.6), 60, 1.0, colour)


def wake(t: float, by=0.24) -> float:
    """Every shot opens in the dark: its light comes up as it moves into place."""
    k = min(1.0, max(0.0, t / by))
    return 0.02 + 0.98 * k * k * (3 - 2 * k)


def card(x: float, side: float, glow: float) -> None:
    """A big, dim sheet that shows the shape of the metal where no lamp reaches."""
    lamp((x, side * 190, 210), (x, 0, 25), (360, 190), glow, (0.95, 0.93, 1.0))
