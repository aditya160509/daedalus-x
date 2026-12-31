"""Shoots the entrance film in Blender 5.3.

python apps/team/cinema/shoot.py <car.npz> <art folder> <out folder> <shot>
    [--at 0.5] [--wide 960] [--samples 64] [--check]

The car is 20 cm long and is filmed as if it were five metres: SCALE is the only place that says so.
Every frame depends on its own number alone, so any machine can render any frame.
"""

import argparse
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
import machine
import metal

SCALE = 0.025  # metres of film for one millimetre of car
MIDDLE = 53.9  # mm: halfway along the car
BORE = 31.2  # height of the gas chamber's axis, mm
Triple = tuple[float, float, float]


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


def car(file: str, art: Path, check: bool) -> None:
    data = np.load(file)
    looks = {
        "gold": metal.gold(
            (0, at(0, 0, BORE).z),
            SCALE,
            prints=[(at(71, 0, 0).x, at(0, 0, 36).z)],
            crest=(
                str(art / "crest.png"),
                (at(33, 0, 0).x, at(0, 0, 29.5).z),
                19 * SCALE,
                1675 / 2176,
            ),
        ),
        "halo": metal.shell(),
        "steel": metal.steel(),
    }
    if check:
        looks = dict.fromkeys([*looks, "wheel"], metal.stripes())
    for name in sorted({k.split("/")[0] for k in data.files}):
        p, n, t = (data[f"{name}/{k}"] for k in "pnt")
        mesh = bpy.data.meshes.new(name)
        # Whole arrays at once; handing over half a million triangles one by one takes many seconds.
        mesh.vertices.add(len(p))
        mesh.vertices.foreach_set("co", (p * SCALE).astype(np.float32).ravel())
        mesh.loops.add(t.size)
        mesh.loops.foreach_set("vertex_index", t.astype(np.int32).ravel())
        mesh.polygons.add(len(t))
        mesh.polygons.foreach_set("loop_start", np.arange(0, t.size, 3, dtype=np.int32))
        mesh.update(calc_edges=True)
        mesh.shade_smooth()
        # The CAD's own normals, stored as they are. normals_split_custom_set_from_vertices crashes
        # Blender 5.3.1 at random on these parts.
        normals = mesh.attributes.new("custom_normal", "FLOAT_VECTOR", "POINT")
        normals.data.foreach_set("vector", n.astype(np.float32).ravel())
        kind = name.split("_")[0]
        if kind == "wheel" and not check:
            middle = (p.min(axis=0) + p.max(axis=0)) / 2 * SCALE
            looks["wheel"] = metal.tyre(
                str(art / "mark.png"), 431 / 2176, (middle[0], middle[2]), SCALE
            )
        if kind in ("bearing", "axle") and not check:
            middle = (p.min(axis=0) + p.max(axis=0)) / 2 * SCALE
            looks[kind] = metal.turned((middle[0], middle[2]), SCALE, "y")
        mesh.materials.append(
            looks[
                "gold"
                if kind in ("body", "nose", "rearwing")
                else kind
                if kind in looks
                else "steel"
            ]
        )
        group("car").objects.link(bpy.data.objects.new(name, mesh))


def cartridge() -> None:
    """The steel bottle of gas in the tail: 8 g of CO2, a drawn shoulder, a neck and a foil seal."""
    outline = [(0, -44), (6, -43.6), (8.5, -41.5), (9, -38), (9, 1), (8.9, 3.2),
               (8.4, 5.6), (7.2, 7.6), (5.8, 9), (4.6, 10), (4.15, 11.2), (4.1, 14.6), (3.95, 15.1),
               (3.6, 15.35), (3.1, 15.35), (2.95, 15.05), (2.9, 14.7), (0, 14.62)]  # fmt: skip
    around = 192
    turn = np.linspace(0, 2 * np.pi, around, endpoint=False)
    points = [
        ((x + 133) * SCALE, r * np.cos(a) * SCALE, (BORE + r * np.sin(a)) * SCALE)
        for r, x in outline
        for a in turn
    ]
    faces = [
        (
            k * around + i,
            k * around + (i + 1) % around,
            (k + 1) * around + (i + 1) % around,
            (k + 1) * around + i,
        )
        for k in range(len(outline) - 1)
        for i in range(around)
    ]
    mesh = bpy.data.meshes.new("cartridge")
    mesh.from_pydata(points, [], faces)
    mesh.shade_smooth()
    mesh.materials.append(metal.turned((0, BORE * SCALE), SCALE))
    o = bpy.data.objects.new("cartridge", mesh)
    bpy.context.collection.objects.link(o)
    smooth = o.modifiers.new("smooth", "SUBSURF")
    smooth.levels = smooth.render_levels = 1


def plug() -> None:
    """The driver is left out of the film. This closes the hole they are pushed into."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=6.2 * SCALE, depth=2 * SCALE)
    o = bpy.context.object
    o.location = Vector((49 * SCALE, 0, 26.9 * SCALE))
    o.data.materials.append(metal.shell())


def lamp(
    where: Triple,
    to: Triple,
    size: tuple[float, float],
    glow: float,
    colour: Triple,
    only=False,
    car_only=False,
):
    """A soft strip, brightest in its middle.

    `glow` is how bright it looks in a mirror: 1 is white paper.

    Metal shows the lamp itself, so its looks are set, not its power. `only` makes it a reflection
    and nothing else: matte things never see it.
    """
    light = bpy.data.lights.new("lamp", "AREA")
    light.shape = "RECTANGLE"
    light.size, light.size_y = (v * SCALE for v in size)
    light.energy, light.color = glow * math.pi * light.size * light.size_y, colour
    light.cycles.max_bounces = 1 if only else 4
    tree = light.node_tree
    place = tree.nodes.new("ShaderNodeNewGeometry").outputs["Parametric"]
    u, v, _ = tree.nodes.new("ShaderNodeSeparateXYZ").outputs
    tree.links.new(place, u.node.inputs[0])
    fall = None
    for way in (u, v):
        away = tree.nodes.new("ShaderNodeMath")
        away.operation, away.inputs[1].default_value = "SUBTRACT", 0.5
        tree.links.new(way, away.inputs[0])
        soft = tree.nodes.new("ShaderNodeMath")
        soft.operation = "MULTIPLY_ADD"
        square = tree.nodes.new("ShaderNodeMath")
        square.operation = "MULTIPLY"
        tree.links.new(away.outputs[0], square.inputs[0])
        tree.links.new(away.outputs[0], square.inputs[1])
        tree.links.new(square.outputs[0], soft.inputs[0])
        soft.inputs[1].default_value, soft.inputs[2].default_value = -3.7, 1.0
        if fall:
            both = tree.nodes.new("ShaderNodeMath")
            both.operation = "MULTIPLY"
            tree.links.new(fall, both.inputs[0])
            tree.links.new(soft.outputs[0], both.inputs[1])
            fall = both.outputs[0]
        else:
            fall = soft.outputs[0]
    tree.links.new(fall, tree.nodes["Emission"].inputs["Strength"])
    o = bpy.data.objects.new("lamp", light)
    o.visible_diffuse = not only
    if only or car_only:  # else wet floors mirror the lamp as a pale square
        o.light_linking.receiver_collection = group("car")
    bpy.context.collection.objects.link(o)
    o.location = at(*where)
    o.rotation_euler = (at(*to) - at(*where)).to_track_quat("-Z", "Y").to_euler()
    return o


def camera(eye: Triple, look: Triple, lens: float, stop: float, focus: Triple) -> None:
    c = bpy.data.cameras.new("camera")
    o = bpy.data.objects.new("camera", c)
    bpy.context.collection.objects.link(o)
    bpy.context.scene.camera = o
    o.location = at(*eye)
    turn = (at(*look) - at(*eye)).to_track_quat("-Z", "Y")
    o.rotation_euler = turn.to_euler()
    c.lens, c.clip_end = lens, 500
    c.dof.use_dof, c.dof.aperture_fstop, c.dof.aperture_blades = True, stop, 9
    c.dof.focus_distance = (at(*focus) - at(*eye)).dot(turn @ Vector((0, 0, -1)))


def mix(a: Triple, b: Triple, t: float) -> Triple:
    return tuple(p + (q - p) * t for p, q in zip(a, b, strict=True))


WARM, WHITE, COLD = (1.0, 0.86, 0.7), (1.0, 0.92, 0.82), (0.5, 0.72, 1.0)


def box(low: Triple, high: Triple, look) -> None:
    """A block between two corners, with its edges broken as a real one's are."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(at(*low) + at(*high)) / 2)
    o = bpy.context.object
    o.scale = at(*high) - at(*low)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    edge = o.modifiers.new("edge", "BEVEL")
    edge.width, edge.segments = min(0.02, min(o.dimensions) * 0.2), 2
    o.data.materials.append(look)


def garage(door: float) -> None:
    """The box the car waits in. The door before its nose sinks by `door`, 0 to 1."""
    wall, x = metal.painted(), -330.0 + metal.SHIFT[0] / SCALE
    for side in (-1, 1):
        for i in range(46):  # folded steel, one fold every 24 mm
            box((x + i * 24, side * 150 - 6, 0), (x + i * 24 + 13, side * 150 + 6, 210), wall)
        box((x, side * 156 - 1, 0), (x + 1110, side * 156 + 1, 210), wall)
        box((x - 8, side * 140 - 15, 0), (x + 8, side * 140 + 15, 210), wall)
    box((x, -157, 210), (x + 1110, 157, 214), wall)
    box((x - 8, -124, 176), (x + 8, 124, 210), wall)
    for i in range(17):
        top = 11 + i * 10.4 - door * 178
        if top > 0:
            box((x - 4, -121.5, top - 10), (x + 4, 121.5, top), wall)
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
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r * SCALE, depth=(q - p).length)
    o = bpy.context.object
    o.location, o.rotation_euler = (p + q) / 2, (q - p).to_track_quat("Z", "Y").to_euler()
    o.data.materials.append(look)
    o.data.shade_smooth()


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


def lines(t: float) -> None:
    """A shut door, and the two lines of light that find its edges."""
    for o in bpy.data.objects:  # the camera stands where the car is, and the car is not seen yet
        o.hide_render = o.name != "Plane"
    garage(0)
    look = mix((-330, 0, 46), (-330, 0, 40), t)
    camera(mix((60, 0, 26), (-20, 0, 28), t), look, 35, 5.6, (-326, 0, 60))
    drawn = 0.3 + 0.7 * min(1, max(0, (t - 0.04) / 0.5)) ** 0.8  # its top is above the picture
    for side in (-1, 1):
        far, near = sorted((side * 121.7, side * 123.1))
        shine((-327, far, 176 * (1 - drawn)), (-326, near, 176), 7)
        middle, long = 176 - 88 * drawn, 176 * drawn
        lamp((-318, side * 122, middle), (-60, side * 20, 0), (3, long), 14, COLD)
        # The same light, scraping over the panels.
        lamp((-316, side * 123, middle), (-326, side * 40, middle), (3, long), 34, COLD)
    dust((20, 0, 27), (-330, 0, 60), t, 170, 0.3, 0.98, 0.16)


def spine(t: float) -> None:
    """The upper edge of the car, and one light travelling along it."""
    look = mix((39, 0, 46.5), (59, 0, 47.5), t)
    camera(mix((-28, -128, 63), (4, -124, 61), t), look, 85, 8, (40, -11, 43))
    x = -60 + 120 * t
    lamp((x, 74, 120), (x + 24, 0, 40), (230, 34), 3.3 * wake(t), WHITE)
    lamp((x + 34, -80, 120), (x + 26, -10, 36), (60, 3), 9 * wake(t), WHITE, only=True)
    # The rim: metal seen at a glance mirrors what stands low behind it.
    lamp((60, 170, 67), (50, 0, 44), (340, 9), 2.4, COLD)
    lamp((190, 170, 70), (70, 0, 40), (30, 90), 1.6, COLD)
    card(40, -1, 0.4 * wake(t, 0.4))
    night(70, 120, 80)
    dust((-12, -126, 62), look, t, 60, 0.45, 1.25, 0.05)


def wheel(t: float) -> None:
    """Past a front wheel that is as tall as a house, and along the flank behind it."""
    eye = mix((-126, -78, 13), (-62, -84, 16), t)
    focus = mix((-62, -33, 15), (-40, -33, 16), t)
    camera(eye, mix((-44, -26, 18), (10, -22, 21), t), 28, 8, focus)
    x = -120 + 150 * t
    lamp((x, -110, 120), (x + 36, -24, 20), (170, 44), 26 * wake(t), WHITE)
    lamp((x + 50, -130, 46), (x + 46, -20, 22), (70, 4), 16, WHITE, only=True)
    lamp((-150, 60, 70), (-50, -20, 20), (40, 110), 14, COLD)
    card(-10, -1, 1.7 * wake(t, 0.4))
    night(70, 330, 70)
    lamp((620, 300, 300), (700, 520, 60), (420, 60), 90, COLD).visible_glossy = False
    dust(eye, (10, -22, 21), t, 60, 0.5, 1.8, 0.06)


def above(t: float) -> None:
    """Straight down, nose to tail, while a band of light crosses the car."""
    x = -74 + 128 * t
    camera((x, -0.01, 178), (x, 0, 24), 50, 11, (x, 0, 36))
    y = 130 - 260 * t
    lamp((x + 20, y, 120), (x + 10, y * 0.1, 24), (280, 34), 3.2 * wake(t), WHITE, car_only=True)
    lamp((x + 60, y, 190), (x, y * 0.5, 0), (200, 90), 0.5 * wake(t), COLD).visible_glossy = False
    lamp((x, y * 0.7, 150), (x, 0, 24), (200, 3), 8, WHITE, only=True)
    lamp((-190, 0, 60), (0, 0, 20), (120, 20), 1.5, COLD)
    card(x, 1, 0.3 * wake(t, 0.4))


def face(t: float) -> None:
    """The nose, low and close, as the light finds it: what the headlights are on another car."""
    eye = mix((-158, -62, 13), (-139, -58, 18), t)
    camera(
        eye, mix((-92, -12, 13), (-78, -10, 15), t), 60, 8, mix((-98, -10, 11), (-86, -10, 13), t)
    )
    lit, x = wake(t, 0.3), -210 + 130 * t
    lamp((x, -96, 96), (x + 50, -4, 12), (120, 20), 4.5 * lit, WHITE)
    lamp((x + 20, -120, 34), (-84, -10, 12), (70, 4), 9 * lit, WHITE, only=True)
    lamp((-60, 120, 70), (-84, 0, 14), (120, 14), 3, COLD)
    card(-90, -1, 0.35 * lit)
    night(70, 40, 70)
    dust(eye, (-84, -10, 14), t, 45, 0.5, 1.6, 0.05)


def roll(t: float) -> float:
    """How far the car has rolled out of the box, mm. Gentle at first, still moving at the end."""
    return 250 * (0.35 * t + 0.65 * t * t * (3 - 2 * t))


def crowd(t: float) -> None:
    """A dark stand full of people: thousands of dim points, and a few that go off in each frame."""
    pick = np.random.default_rng(3)
    now = np.random.default_rng(round(t * 1000))
    shift = metal.SHIFT[0] / SCALE
    dots = []
    for name, glow in (("phone", 5.0), ("flash", 420.0)):
        ball((0, 0, -900), 1.0, glow)
        o = bpy.context.object
        dots.append(o.data)
        o.hide_render = True
        o.name = name
    for _ in range(1500):
        row = pick.uniform(0, 1)
        y = pick.uniform(-1150, 1150)
        on = now.random() < 0.006
        o = bpy.data.objects.new("person", dots[1 if on else 0])
        o.location = at(520 + row * 520 + shift, y, 120 + row * 430 + pick.normal(0, 4))
        o.scale = [1.7 if on else pick.uniform(0.5, 1.1)] * 3
        o.visible_diffuse = False
        bpy.context.collection.objects.link(o)


def out(t: float) -> None:
    """Outside. The door is down, the car rolls out of the dark into the lamps and the flashes."""
    garage(1.0)
    crowd(t)
    eye = mix((-318, -46, 15), (-262, -58, 19), t)
    camera(eye, mix((-60, 0, 25), (-50, 0, 24), t), 40, 5.6, (-92, 0, 14))
    lit = 0.12 + 0.88 * wake(t, 0.45)
    # The lamps of the stadium, high up and in front: they light its nose first.
    for y, power in ((-190, 5.0), (0, 3.2), (190, 4.2)):
        lamp((-420, y, 330), (-60, 0, 20), (150, 60), power * lit, COLD)
    lamp((-250, -170, 60), (-60, -10, 18), (30, 110), 4.2 * lit, WHITE, only=True)
    lamp((-230, 150, 80), (-60, 10, 18), (20, 120), 3.0 * lit, COLD, only=True)
    # Cameras close by.
    now = np.random.default_rng(round(t * 1000) + 5)
    if now.random() < 0.14:
        side = -1 if now.random() < 0.5 else 1
        lamp((-300, side * 210, 60), (-70, 0, 20), (12, 12), 600, (0.9, 0.95, 1.0))
    dust(eye, (-60, 0, 25), t, 60, 0.4, 1.6, 0.07)


def hole(t: float) -> None:
    """The small seal that all the power comes out of. The camera goes in, the light goes around."""
    eye = mix((214, -66, 58), (166, -10, 36), t)
    camera(
        eye,
        mix((138, 0, 32), (143, 0, 31.4), t),
        70,
        11,
        (mix((140, 0, 0), (147, 0, 0), t)[0], -2, 33),
    )
    a = math.radians(-80 + 150 * t)
    lit = wake(t, 0.35)
    lamp((190, 84 * math.sin(a), 36 + 80 * math.cos(a)), (130, 0, 31), (100, 22), 11 * lit, WHITE)
    lamp(
        (206, 60 * math.sin(a), 36 + 60 * math.cos(a)),
        (140, 0, 31),
        (40, 4),
        14 * lit,
        WHITE,
        only=True,
    )
    lamp((40, 120, 110), (100, 0, 44), (110, 26), 4, COLD)
    lamp((260, 80, 70), (140, 0, 31), (120, 70), 0.9 * lit, (0.95, 0.93, 1.0))
    night(50, -120, 60)
    dust(eye, (120, 0, 32), t, 40, 0.35, 0.95, 0.03)


def door(t: float) -> None:
    """From behind. The door sinks; the light falls in over it, across the mist, onto the car."""
    sunk = 0.1 + 0.46 * (3 * t * t - 2 * t**3)
    garage(sunk)
    camera(mix((372, 0, 30), (338, 0, 38), t), (0, 0, 50 + 7 * t), 45, 5.6, (100, 0, 44))
    # Outside: a dark hall, its haze lit from the ground, and its lamps burning straight at us.
    shine((-900, -620, -20), (-896, 620, 420), 0.07, 0.05)
    for y, z in ((-150, 214), (-92, 232), (-31, 241), (31, 241), (92, 232), (150, 214)):
        ball((-820, y, z - 34), 4.2, 260)
        # What they throw in goes under the lintel and over the door, and reaches the car last.
        lamp((-640, y * 0.8, 236), (70, y * 0.2, 36), (34, 34), 300, COLD).visible_glossy = False
    # The middle of it is one blaze, and it runs along everything that points up.
    shine((-884, -230, 196), (-880, 230, 236), 5.5, 0.4)
    lamp((-250, 0, 128), (60, 0, 44), (210, 34), 16 * min(1.0, sunk * 3), COLD, car_only=True)
    lamp((-352, 0, 186), (90, 0, 40), (230, 26), 9 * min(1.0, sunk * 4), COLD)
    air((-326, -138, 1), (330, 138, 205), 0.0075, t)
    dust((355, 0, 34), (0, 0, 54), t, 60, 0.45, 1.5, 0.06)


def crest(t: float) -> None:
    """The light runs down the flank, reaches the crest halfway, and the crest answers."""
    look = mix((22, -20, 29.5), (33, -20, 29), t)
    camera(mix((-2, -118, 38), (28, -108, 35), t), look, 85, 8, (33, -14, 29))
    run = min(1, t / 0.5)
    x = -150 + 175 * run**1.4 + 34 * max(0, t - 0.5)
    lamp((x, -118, 104), (x + 30, -20, 26), (90, 26), 2.5 * wake(t, 0.12), WHITE)
    flash = math.exp(-7 * (t - 0.5)) if t >= 0.5 else max(0.0, 1 - (0.5 - t) / 0.03)
    lamp((56, -126, 62), (33, -16, 29), (36, 4), 3 + 34 * flash, WHITE, only=True)
    lamp((-60, 120, 90), (30, 0, 36), (120, 20), 1.6, COLD)
    card(20, -1, 0.3)
    night(60, 170, 70)
    dust((12, -113, 36), look, t, 45, 0.45, 1.25, 0.045)


def into(t: float) -> None:
    """Straight at the front wheel until it fills the picture. The next frame is a gear."""
    far = 330 + (HEAD_ON - 330) * (1 - (1 - t) ** 2.2)
    x, y, z = machine.START
    camera((x, y - far, z), (x, 0, z), 50, 8, (x, y, z))
    machine.head_on(lamp, 1.0)
    # Rubber and black covers answer only to a light that comes in flat across them.
    for side in (-1, 1):
        lamp((x + side * 60, y - 7, z + 34), (x, y, z), (12, 50), 15 * t, WHITE)
    lamp((x, y - far * 1.6, z + 70), (x, y, z), (60, 26), 7 * t, COLD)
    night(12 * (1 - t) + 0.01, 40, 60)


def inside(t: float) -> None:
    """The gear that was the wheel, then through it into the machine, and out at another one."""
    for o in bpy.data.objects:
        o.hide_render = True
    machine.build(t, at, SCALE)
    eye, look, focus = machine.path(t)
    camera(eye, look, 28 + 22 * max(0.0, 1 - t * 8), 4, focus)
    machine.light(t, lamp, eye)


HEAD_ON = 28.3 * 50 / (0.95 * 36 / 2.35)  # mm from the wheel at which it is 95 % of the height
SHOTS = {
    f.__name__: f for f in (lines, spine, wheel, above, face, door, crest, out, hole, into, inside)
}


def moments(shot: str, count: int, first: int, last: int, every: int) -> list[tuple[str, float]]:
    """Frame names and times for a run, the coarse ones first: a rough film exists early."""
    wanted = [i for i in range(first, last + 1) if i % every == 0]
    wanted.sort(
        key=lambda i: next(k for k, step in enumerate((32, 16, 8, 4, 2, 1)) if i % step == 0)
    )
    return [(f"{shot}/{i:04}", i / (count - 1)) for i in wanted]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("car")
    p.add_argument("art", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("shot")
    p.add_argument("--at", type=float, nargs="+", default=[0.5])
    p.add_argument("--run", type=int, nargs=4, metavar=("COUNT", "FIRST", "LAST", "EVERY"))
    p.add_argument("--wide", type=int, default=960)
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--check", action="store_true")
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else None)
    named = [(f"{a.shot}-{round(t * 1000):04}{'-check' if a.check else ''}", t) for t in a.at]
    for name, t in moments(a.shot, *a.run) if a.run else named:
        file = a.out.resolve() / f"{name}.png"
        if a.run and file.exists():
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        s = bpy.context.scene
        metal.SHIFT[0] = roll(t) * SCALE if a.shot == "out" else 0.0
        car(a.car, a.art, a.check)
        bpy.ops.mesh.primitive_plane_add(size=120)
        bpy.context.object.data.materials.append(metal.floor())
        plug()
        cartridge()
        for name in ("cartridge", "Cylinder"):  # they are lit with the car
            o = bpy.data.objects[name]
            for home in tuple(o.users_collection):
                home.objects.unlink(o)
            group("car").objects.link(o)
        SHOTS[a.shot](t)
        s.world = bpy.data.worlds.new("night")
        s.world.color = (0, 0, 0)
        ground = s.world.node_tree.nodes["Background"] if s.world.node_tree else None
        if ground:
            ground.inputs[0].default_value = (0.0008, 0.001, 0.0015, 1)
        s.render.engine = "CYCLES"
        c = s.cycles
        c.samples, c.use_adaptive_sampling, c.adaptive_threshold, c.adaptive_min_samples = (
            a.samples,
            True,
            0.03,
            32,
        )
        c.max_bounces, c.glossy_bounces, c.diffuse_bounces = 8, 4, 2
        c.caustics_reflective = c.caustics_refractive = False
        c.sample_clamp_direct, c.sample_clamp_indirect = 36, 5
        c.use_light_tree = c.use_denoising = True
        c.denoiser, c.denoising_input_passes, c.denoising_prefilter = (
            "OPENIMAGEDENOISE",
            "RGB_ALBEDO_NORMAL",
            "ACCURATE",
        )
        s.render.resolution_x, s.render.resolution_y = a.wide, round(a.wide / 2.35 / 2) * 2
        s.view_settings.view_transform, s.view_settings.look = "AgX", "AgX - Medium High Contrast"
        c.seed = round(t * 1e6) % 9973
        s.render.filepath = str(file)
        start = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"{a.shot} at {t}: {time.time() - start:.1f} s")


if __name__ == "__main__":
    main()
