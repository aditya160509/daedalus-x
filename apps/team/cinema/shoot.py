"""Shoots the entrance film in Blender 5.3.

python apps/team/cinema/shoot.py <car.npz> <art folder> <out folder> <shot>
    [--at 0.5] [--wide 960] [--samples 64] [--check]

`cuts.npz` (from `cuts.py`) lies beside car.npz. Every frame depends on its own number alone, so any
machine can render any frame. For each shot, EYE says where the camera is at a moment and MOVE where
the car is, so that both can be asked for the time just before and after: that is the motion blur.
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Vector

sys.path.insert(0, str(Path(__file__).parent))
import arena
import cut
import kit
import machine
import metal
from kit import (
    BORE, COLD, GLINTS, MIDDLE, SCALE, WARM, WHITE, Triple, air, at, ball, black, box, camera, card,
    dust, garage, group, lamp, mix, night, place, plain, shine, wake,
)  # fmt: skip

SEEN = {"crest": "side", "mark": "side", "number": "top"}
FPS = 24


def engraved(cuts, name: str, seen: str, look) -> None:
    """The patch of metal with the cut in it: every slope is there, so each catches its own light."""
    a, b, surface, solid = (cuts[f"{name}/{k}"] for k in ("a", "b", "surface", "solid"))
    depth = cuts[f"{name}/depth"].astype(np.float32) / 1e5
    step, out = float(a[1] - a[0]), 0.0015
    level = surface + (depth - out if seen == "side" else out - depth)
    aa, bb = np.meshgrid(a, b)
    points = np.stack((aa, level, bb) if seen == "side" else (aa, bb, level), -1)
    # The slope of the car as its CAD gives it, plus the slope of the cut: no seam to the body.
    lean_b, lean_a = np.gradient(depth, step)
    da, db = (cuts[f"{name}/lean_{k}"].astype(np.float32) + v for k, v in (("a", lean_a), ("b", lean_b)))
    one = np.ones_like(level)
    normals = np.stack((da, -one, db) if seen == "side" else (da, db, one), -1)
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
    wall = np.clip(np.hypot(lean_a, lean_b) * 1.6, 0, 1)
    deep = {"crest": 0.12, "mark": 0.28, "number": 0.33}[name]
    sunk = np.clip(depth / deep, 0, 1) ** 2 * (1 - wall)
    rows, columns = level.shape
    k = np.arange(rows * columns).reshape(rows, columns)
    corners = (k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1])
    faces = np.stack(corners, -1)[solid[:-1, :-1] & solid[1:, 1:]].reshape(-1, 4)
    world = (points.reshape(-1, 3) + (MIDDLE, 0, 0)) * SCALE
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(world))
    mesh.vertices.foreach_set("co", world.astype(np.float32).ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype=np.int32))
    mesh.update(calc_edges=True)
    mesh.shade_smooth()
    smooth = mesh.attributes.new("custom_normal", "FLOAT_VECTOR", "POINT")
    smooth.data.foreach_set("vector", normals.astype(np.float32).ravel())
    for word, value in (("wall", wall), ("sunk", sunk), ("patch", np.ones_like(wall))):
        mesh.attributes.new(word, "FLOAT", "POINT").data.foreach_set("value", value.astype(np.float32).ravel())
    mesh.materials.append(look)
    group("car").objects.link(bpy.data.objects.new(name, mesh))


def car(file: str, art: Path, check: bool) -> None:
    data = np.load(file)
    bore = (0, at(0, 0, BORE).z)
    cuts = np.load(Path(file).parent / "cuts.npz")
    looks = {
        "gold": metal.gold(bore, SCALE),
        "nose": metal.gold(bore, SCALE, "nose"),
        "rearwing": metal.gold(bore, SCALE, "rearwing"),
        "halo": metal.shell(),
        "steel": metal.steel(),
    }
    if check:
        looks = dict.fromkeys([*looks, "wheel"], metal.stripes())
    for name in sorted({k.split("/")[0] for k in data.files}):
        p, n, t = ((cuts if name == "body" else data)[f"{name}/{k}"] for k in "pnt")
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
            looks["gold" if kind == "body" else kind if kind in looks else "steel"]
        )
        group("car").objects.link(bpy.data.objects.new(name, mesh))
    if not check:
        for name, seen in SEEN.items():
            engraved(cuts, name, seen, looks["gold"])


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

def feather(where: Triple, turn: Triple, long=10.0) -> None:
    """One golden feather: a bent shaft and barbs that part here and there."""
    pick, points, faces = np.random.default_rng(26), [], []
    count = 70

    def spine(u):
        return np.array((u * long, 0.9 * math.sin(2.2 * u), 1.3 * math.sin(math.pi * u) + 0.4 * u))

    for side in (-1, 1):
        gap = 0.0
        for i in range(count):
            u = 0.16 + 0.84 * i / count
            gap = gap * 0.8 + (pick.uniform(0.2, 0.5) if pick.random() < 0.06 else 0)
            wide = 1.9 * math.sin(math.pi * min(1, (u - 0.1) * 1.05)) ** 0.6 * (1 if side > 0 else 0.7)
            root, first = spine(u), len(points)
            for j in range(5):
                v = j / 4
                lean = 1.5 * v * wide * 0.55 + gap * v
                thin = 0.085 * (1 - 0.6 * v)
                for w in (-thin, thin):
                    points.append(root + (lean + w, side * wide * v, -0.35 * v * v * wide + 0.02 * pick.normal()))
            for j in range(4):
                k = first + 2 * j
                faces.append((k, k + 1, k + 3, k + 2))
    for i in range(24):
        r, c = 0.11 * (1 - 0.8 * i / 23), spine(i / 23)
        points += [c + (0, r * math.cos(q), r * math.sin(q)) for q in np.linspace(0, 2 * np.pi, 6, endpoint=False)]
        if i:
            k = len(points) - 12
            faces += [(k + q, k + (q + 1) % 6, k + 6 + (q + 1) % 6, k + 6 + q) for q in range(6)]
    mesh = bpy.data.meshes.new("feather")
    mesh.from_pydata([[c * SCALE for c in p] for p in points], [], faces)
    mesh.materials.append(plain("feather", (1.0, 0.68, 0.27), 0.28, metallic=1.0))
    o = bpy.data.objects.new("feather", mesh)
    o.location, o.rotation_euler = at(*where), turn
    solid = o.modifiers.new("solid", "SOLIDIFY")
    solid.thickness = 0.03 * SCALE
    bpy.context.collection.objects.link(o)


def mirror(eye: Triple, seen: Triple, far: float) -> Triple:
    """Where a light must stand, `far` mm away, for the camera to see it in the metal at `seen`."""
    bpy.context.view_layer.update()
    a, b = at(*eye), at(*seen)
    hit, where, normal, *_ = bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(), a, (b - a).normalized())
    if not hit:
        return eye
    p = where + (b - a).normalized().reflect(normal) * far * SCALE
    return p.x / SCALE - MIDDLE, p.y / SCALE, p.z / SCALE


def mirror_on(shot: str, t: float, seen: Triple, far: float) -> tuple[Triple, Triple]:
    """The same for a car that has moved: where the light stands, and the place it lights."""
    x, y, turn, *_ = MOVE[shot](t, t)
    c, s = math.cos(turn), math.sin(turn)

    def back(p):  # from the arena into the car's own place, whose centre of turning is its front axle
        u, v = p[0] - x + MIDDLE, p[1] - y
        return c * u + s * v - MIDDLE, -s * u + c * v, p[2]

    def there(p):
        u, v = p[0] + MIDDLE, p[1]
        return c * u - s * v + x - MIDDLE, s * u + c * v + y, p[2]

    return there(mirror(back(EYE[shot](t, t)[0]), seen, far)), there(seen)


def left_behind(x: float, y: float) -> None:
    """A wheel nut in its own small puddle, a cloth, a line of worn tape: somebody was just here."""
    steel = metal.steel()
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.75 * SCALE, depth=0.8 * SCALE)
    nut = bpy.context.object
    nut.location, nut.rotation_euler = at(x, y, 0.4), (0, 0, 0.4)
    nut.data.materials.append(steel)
    edge = nut.modifiers.new("edge", "BEVEL")
    edge.width, edge.segments = 0.002, 3
    pick = np.random.default_rng(2)
    n, points = 40, []
    for j in range(n):
        for i in range(n):
            u, v = i / (n - 1) - 0.5, j / (n - 1) - 0.5
            fold = 1.4 * abs(math.sin(5 * u + 3 * v + math.sin(7 * v))) * (1 - 2.6 * (u * u + v * v))
            points.append(at(x + 11 + 13 * u + 2 * v, y + 9 + 10 * v - 3 * u, 0.15 + max(0, fold) + 0.05 * pick.random())[:])
    cloth = bpy.data.meshes.new("cloth")
    cloth.from_pydata(points, [], [(k, k + 1, k + n + 1, k + n) for k in range(n * (n - 1)) if (k + 1) % n])
    cloth.shade_smooth()
    cloth.materials.append(plain("rag", (0.22, 0.035, 0.025), 0.9))
    bpy.context.collection.objects.link(bpy.data.objects.new("rag", cloth))
    tape = plain("tape", (0.55, 0.36, 0.03), 0.6)
    for i in range(14):
        if pick.random() < 0.8:  # worn away where feet cross it
            box((x - 60 + i * 11, y - 9, 0.02), (x - 60 + i * 11 + pick.uniform(7, 11), y - 7, 0.1), tape)


# --- where the camera is, and where the car is ------------------------------------------------------


def eye_lines(t, _):
    d = 178 - 24 * t
    return (-330 + d, 0, 9), (-330, 0, 9 + d * math.tan(math.radians(16.5))), 20, 8, (-326, 0, 30)


def eye_spine(t, _):
    x = 61.5 + 6 * t
    return (x - 9 + 6 * t, -129, 50 - 2 * t), (x, -12, 38.2), 100, 11, (x, -12.6, 36)


def eye_wheel(t, _):
    u = t * t * (3 - 2 * t) * 0.45 + t * 0.55
    eye = mix(mix((-128, -76, 12), (-104, -84, 13), u), mix((-104, -84, 13), (-69, -77.5, 14.5), u), u)
    look = mix((-46, -26, 17), (-52.5, -33, 14.6), u)
    return eye, look, 28, 9, mix((-64, -33, 14), (-55, -33, 15), u)


def eye_above(t, _):
    u = 0.35 * t + 0.65 * t * t * (3 - 2 * t)
    x = -22 + 78 * u
    return (x, -0.01, 154 - 49 * u), (x, 0, 44), 50, 11, (x, 0, 39 + 5 * u)


def eye_face(t, _):
    eye = mix((-157, -58, 11.5), (-141, -57, 15), t)
    return eye, mix((-89, -11, 12.5), (-82, -10, 13.5), t), 60, 9, mix((-97, -9, 10), (-90, -10, 12), t)


def eye_door(t, _):
    return mix((306, 0, 12), (284, 0, 15), t), (0, 0, mix((38, 0, 0), (36, 0, 0), t)[0]), 50, 8, (98, 0, 46)


def eye_crest(t, _):
    look = mix((26, -20, 29.6), (32.5, -20, 29.4), t)
    return mix((6, -119, 37), (27, -110, 34), t), look, 85, 9, (33, -16, 29)


def eye_box(t, _):
    return (-838 + 26 * t, 0, 22), (-330, 0, 58), 40, 1.8, (-340, 0, 30)


def eye_out(t, _):
    u = 0.5 * t + 0.5 * t * t * (3 - 2 * t)
    eye = mix((-812, 0, 22), (-640, -116, 23), min(1.0, u * 1.08))
    return eye, mix((-330, 0, 50), (-424, 2, 24), min(1, u * 1.15)), 40, 1.8, (travel(t)[0] - 45, -16, 16)


def eye_stadium(t, _):
    u = 1 - max(0.0, 1 - t) ** 2.1
    eye = mix((-640, -116, 23), (-1250, -310, 300), u)
    return eye, mix((-424, 2, 30), (-300, 60, 172), u), 28, 5.6, (-430, 0, 20)


def eye_flashes(t, middle):
    f, part = t * 24, min(2, int(middle * 24 + 0.01) // 8)
    x = travel_flashes(t, middle)[0]
    if part == 0:
        return (x - 80, -50.5, 9.5), (x - 47, -29, 17), 17, 11, (x - 60, -33, 14)
    if part == 1:
        return (-1130, -47, 13), (-600, -14, 24), 24, 8, (-1000, 0, 18)
    f -= 16
    return (x + 230 + 26 * f, 26, 74 + 2 * f), (x - 90, 4, 12), 50, 8, (x + 60, 0, 30)


def travel_flashes(t, middle):
    f, part = t * 24, min(2, int(middle * 24 + 0.01) // 8)
    x = (-60 - 105 * f, -330 - 122 * (f - 8), -100 - 118 * (f - 16))[part]
    bump = 0.35 * kit.sway(f / 5, 40)
    return x, 0, 0, 0.35 * kit.sway(f / 6, 44), bump * 0.5


def travel(t, _=0):
    """The way out: gentle, then rolling, still moving at the end. x, y, turn, height, dip of the nose."""
    far = WAITS + (428 - WAITS) * (0.25 * t + 0.75 * t * t * (3 - 2 * t))
    turn = math.radians(-12) * max(0.0, min(1.0, (t - 0.42) / 0.5)) ** 1.6
    after = (t * 97 - 60) / 8  # frames since the front wheels left the ramp, in eighths
    dip = math.exp(-after * 0.9) * math.sin(2.2 * after) if after > 0 else 0.0
    return -far, 0, turn, -1.0 * dip, math.radians(0.45) * dip


WAITS = 150  # mm: how far forward in the box it stands before it rolls
EYE = {k[4:]: v for k, v in list(globals().items()) if k.startswith("eye_")}
MOVE = {
    "box": lambda t, _: (-WAITS, 0, 0, 0, 0),
    "out": travel,
    "stadium": lambda t, _: (*travel(1.0)[:1], 0, travel(1.0)[2], 0, 0),
    "flashes": travel_flashes,
}
SHUTTER = {"flashes": 0.95, "crest": 0.2, "spine": 0.3, "above": 0.35}
NIGHT = {"flashes": 0.16, "box": 0.22, "out": 0.34, "stadium": 0.3, "crest": 0.12, "lines": 0.02, "door": 0.015}
COUNT = {shot: length for shot, (_, length) in cut.spans().items()}


# --- the shots --------------------------------------------------------------------------------------


def flashes(t: float) -> None:
    """Three pictures of a race, too fast to study."""
    arena.track()
    x = travel_flashes(t, t)[0]
    part = min(2, int(t * 24 + 0.01) // 8)
    lamp((x - 60, -150, 170), (x, 0, 20), (520, 70), 7, WHITE, car_only=True, hard=1)
    lamp((x - 60, 190, 120), (x, 0, 20), (420, 50), 8, (1.0, 0.6, 0.28), only=True)
    lamp((x - 260, -20, 90), (x - 60, 0, 14), (60, 90), 5, COLD, only=True)
    lamp((x + 240, 30, 150), (x + 60, 0, 30), (200, 60), 7 if part == 2 else 3, COLD, only=True)


def lines(t: float) -> None:
    """A shut door, and the two lines of light that find its edges."""
    for o in bpy.data.objects:  # the camera stands where the car is, and the car is not seen yet
        o.hide_render = o.name != "Plane"
    f = t * (COUNT["lines"] - 1)
    garage(0)
    for side in (-1, 1):
        drawn = max(0.0, min(1.0, (f - 7 - (3 if side < 0 else 0)) / 26)) ** 0.85
        power = 1.0
        if side > 0 and 4 <= round(f) <= 5:  # the left one tries, and dies
            drawn, power = 1.0, (0.4, 0.12)[round(f) - 4]
        if drawn <= 0:
            continue
        far, near = sorted((side * 121.6, side * 123.3))
        shine((-327, far, 176 * (1 - drawn)), (-326, near, 176), 11 * power, 1.0, (0.55, 0.93, 1.0))
        middle, long = 176 - 88 * drawn, 176 * drawn
        lamp((-318, side * 122, middle), (-60, side * 20, 0), (3, long), 15 * power, (0.46, 0.84, 1.0))
        lamp((-314, side * 124, middle), (-326, side * 40, middle), (3, long), 36 * power, (0.4, 0.8, 1.0))
    passing = (f - 38) / 5
    if 0 <= passing <= 1:  # somebody walks past outside
        y = -121 - 3.5 * passing
        box((-325.6, y - 0.8, 0), (-325, y + 1.7, 62), plain("coat", (0.0, 0.0, 0.0), 1.0))
    left_behind(-262, 52)
    dust((-160, 0, 12), (-330, 0, 52), t, 240, 0.2, 0.98, 0.09)


def spine(t: float) -> None:
    """The upper edge of the car. One light runs along it and reads the name."""
    x = 12 + 108 * t
    lit = wake(t, 0.14)
    # From above and ahead: it meets the lower slope of each letter, then its upright one.
    lamp((x, -74, 128), (x, -12, 36), (30, 74), 13 * lit, WHITE, hard=0)
    lamp((x + 34, -96, 48), (x - 4, -12, 35), (5, 60), 15 * lit, WHITE, only=True)
    # The face of the flank stays low, so that letters and body never shine together.
    lamp((x - 14, -170, 16), (x - 10, -12, 35), (52, 34), 0.75 * lit, WARM, hard=1)
    lamp((64, 150, 74), (62, 0, 44), (300, 7), 5.5, COLD, only=True)
    lamp((64, 120, 150), (62, 0, 44), (260, 24), 0.5, COLD, only=True)
    card(60, -1, 0.10)
    night(26, 120, 80)
    eye, look, *_ = eye_spine(t, t)
    dust(eye, look, t, 40, 0.45, 1.25, 0.03)


def wheel(t: float) -> None:
    """Past a front wheel that is as tall as a house, until its rubber fills the picture."""
    eye, look, *_ = eye_wheel(t, t)
    x = -150 + 190 * t
    gilded = wake(t, 0.62)
    lamp((x + 40, -120, 120), (x + 66, -24, 26), (170, 44), 20 * gilded, WHITE, car_only=True, hard=1)
    lamp((x + 20, -118, 50), (x + 44, -20, 24), (70, 4), 17 * gilded, WHITE, only=True)
    # A flat sliver skims the side of the tyre: raised letters throw shadows.
    skim = wake((t - 0.1) / 0.9, 0.4) if t > 0.1 else 0.0
    lamp((-112 + 24 * t, -39.5, 50), (-50, -33.2, 12), (7, 40), 95 * skim, WHITE)
    lamp((-64, -38.5, 66), (-54, -33, 16), (46, 6), 48 * skim, WARM)
    lamp((-150, 60, 70), (-50, -20, 20), (40, 110), 13, COLD)
    lamp((-190, -40, 34), (-54, -30, 16), (12, 70), 9, COLD, only=True)
    card(-10, -1, 1.1 * gilded)
    night(44, 330, 70)
    left_behind(-88, -62)
    dust(eye, look, t, 50, 0.4, 1.8, 0.035)


def above(t: float) -> None:
    """Straight down: black halo, then gold, then the number, which ends at two thirds of the height."""
    eye, look, *_ = eye_above(t, t)
    x = eye[0]
    lit = wake(t, 0.2)
    y = 118 - 212 * t
    lamp((x + 6, y, 122), (x + 4, y * 0.08, 40), (240, 30), 4.6 * lit, WHITE, car_only=True, hard=1)
    # Two low strips that only the slopes of the cut can see.
    found = max(0.0, min(1.0, (t - 0.46) / 0.3))
    lamp((56, 92, 74), (56, 0, 44), (90, 26), 11 * found, WHITE, only=True)
    lamp((56 - 88 + 60 * found, 0, 70), (56, 0, 44), (22, 40), 9 * found, WARM, only=True)
    lamp((x, 0, 210), (x, 0, 40), (90, 70), 0.30 * lit, WARM, only=True)
    lamp((-190, 0, 60), (0, 0, 20), (120, 20), 1.6, COLD)
    lamp((x + 60, y, 190), (x, y * 0.5, 0), (200, 90), 0.35 * lit, COLD).visible_glossy = False
    left_behind(-30, 44)


def face(t: float) -> None:
    """The nose. Two eyes open, one after the other, and the light goes out from behind them."""
    eye, look, *_ = eye_face(t, t)
    f = t * (COUNT["face"] - 1)
    out = 1 - max(0.0, min(1.0, (f - 40) / 6))
    lit = wake((t - 0.28) / 0.72, 0.35) * out if t > 0.28 else 0.0
    for start, seen, power in ((14, (-95, -7, 10), 1.0), (20, (-88, -8.5, 11.2), 0.7)):
        open_ = max(0.0, min(1.0, (f - start) / 2.5)) * (1 - max(0.0, min(1.0, (f - 45) / 2)))
        if open_:
            lamp(mirror(eye, seen, 60), seen, (6, 6), 260 * open_ * power, WHITE, only=True)
            hit = mirror(eye, seen, 0)
            GLINTS.append((hit, 0.045 * open_ * power, "flash"))
    x = -200 + 125 * t
    lamp((x, -92, 98), (x + 46, -6, 13), (120, 22), 7 * lit, WHITE, hard=1)
    lamp((x + 20, -120, 34), (-84, -10, 12), (70, 4), 8 * lit, WHITE, only=True)
    lamp((-60, 120, 70), (-84, 0, 14), (120, 12), 3.2 * min(1, f / 10) * out, COLD)
    lamp((-240, -30, 12), (-98, -14, 6), (6, 60), 7 * min(1, f / 9) * out, COLD, only=True)
    card(-90, -1, 0.3 * lit)
    night(40 * out, 40, 70)
    feather((-122, -34, 0.35), (0.1, 0.0, 2.5))
    left_behind(-66, -58)
    dust(eye, look, t, 40, 0.5, 1.6, 0.03)


def door(t: float) -> None:
    """From behind. The door sinks, one blaze falls in over it, and the car is a hole in the light."""
    f = t * (COUNT["door"] - 1)
    u = max(0.0, (f - 5) / (COUNT["door"] - 6))
    sunk = 0.015 + 0.63 * u**1.5 * (1.5 - 0.5 * u) if f > 5 else 0.0
    garage(sunk, full=False, long=700.0)
    if not sunk:
        return
    # One blaze high in the middle: no edge, no picture, only more or less light.
    blaze((-700, 0, 205), 235, 11, (0.6, 0.86, 1.0))
    black((420, 0, 90), (100, 0, 48), (420, 330))
    grow = min(1.0, u * 2.4)
    # It lies on whatever points up, and on nothing else.
    lamp((-190, 0, 150), (96, 0, 50), (150, 26), 13 * grow, (0.72, 0.88, 1.0), only=True)
    lamp((-120, 0, 120), (110, 0, 28), (300, 14), 26 * max(0.0, min(1.0, (u - 0.2) * 2.5)), COLD, only=True)
    lamp((-330, 0, 172), (60, 0, 0), (200, 14), 5 * grow, COLD)
    air((-322, -138, 1), (250, 138, 205), 0.0028 * grow, t)
    air((-322, -122, 1), (-190, 122, 190 - 120 * sunk), 0.011 * grow, t * 1.7)
    p = max(0.0, (f - 24) / 40)
    if 0 < p < 1.3:  # the first air under the door lifts it
        feather((-40 + 150 * p, -58 + 26 * p + 9 * math.sin(5 * p), 4 + 62 * p**0.7 + 4 * math.sin(7 * p)),
                (1.2 * p, 2.0 * math.sin(3 * p), 1.5 + 4 * p), 13)  # fmt: skip
    eye, look, *_ = eye_door(t, t)
    dust(eye, look, t, 60, 0.3, 1.6, 0.045)


def blaze(where: Triple, size: float, glow: float, colour: Triple) -> None:
    """A light without an edge, looked straight into."""
    bpy.ops.mesh.primitive_plane_add(size=2 * size * SCALE, location=at(*where), rotation=(0, math.pi / 2, 0))
    o = bpy.context.object
    look = bpy.data.materials.new("blaze")
    tree = look.node_tree
    here = tree.nodes.new("ShaderNodeTexCoord")
    far = tree.nodes.new("ShaderNodeVectorMath")
    far.operation = "LENGTH"
    tree.links.new(here.outputs["Object"], far.inputs[0])
    fall = tree.nodes.new("ShaderNodeMapRange")
    fall.interpolation_type = "SMOOTHERSTEP"
    tree.links.new(far.outputs["Value"], fall.inputs[0])
    for i, v in enumerate((0, size * SCALE, 1, 0), 1):
        fall.inputs[i].default_value = v
    power = tree.nodes.new("ShaderNodeMath")
    power.operation, power.inputs[1].default_value = "POWER", 3.2
    tree.links.new(fall.outputs[0], power.inputs[0])
    strong = tree.nodes.new("ShaderNodeMath")
    strong.operation, strong.inputs[1].default_value = "MULTIPLY", glow
    tree.links.new(power.outputs[0], strong.inputs[0])
    light = tree.nodes.new("ShaderNodeEmission")
    light.inputs["Color"].default_value = (*colour, 1)
    tree.links.new(strong.outputs[0], light.inputs["Strength"])
    tree.links.new(light.outputs[0], tree.nodes["Material Output"].inputs[0])
    o.data.materials.append(look)


def crest(t: float) -> None:
    """The light runs down the flank, stops short of the star, and then the crest answers."""
    eye, look, *_ = eye_crest(t, t)
    f = t * (COUNT["crest"] - 1)
    since = f - 33
    run = min(1.0, max(0.0, (f - 3) / 27))
    x = -92 + 104 * run**1.25
    if since >= 0:
        x += 52 * (1 - math.exp(-since / 9))
    lit = wake(t, 0.12)
    open_ = 1 - math.exp(-(since + 1) / 5) if since >= 0 else 0.0
    burst = 2 ** (-since / 3) if since >= 0 else 0.0
    # The big shape, with its hard side towards us.
    lamp((x, -122, 100), (x + 30, -20, 28), (96, 34), (1.9 + 1.5 * open_) * lit, WHITE, hard=1)
    # What the slopes see: from above for the lower ones, from ahead for the upright ones.
    lamp((x + 44, -60, 150), (x + 50, -16, 30), (60, 30), (7 + 9 * open_) * lit, WHITE, only=True)
    lamp((x - 60, -70, 40), (x + 46, -16, 29), (8, 60), (8 + 9 * open_) * lit, WARM, only=True)
    lamp((118, -78, 34), (34, -16, 29), (8, 60), 1.4 + 10 * open_, COLD, only=True)
    lamp((52, -128, 60), (33, -16, 27), (14, 14), 55 * burst, WHITE, only=True)
    if since >= 0:
        lamp(mirror(eye, (35, -16, 31), 120), (35, -16, 31), (120, 46), 1.1 * open_, WARM, only=True, hard=1)
    lamp((-60, 120, 90), (30, 0, 36), (120, 16), 2.4, COLD, only=True)
    card(20, -1, 0.16 + 0.12 * open_)
    night(34, 170, 70)
    dust(eye, look, t, 40, 0.45, 1.25, 0.028)
    if since >= 0:
        GLINTS.append(((33.0, -15.9, 27.25), burst, "star"))
    if since > 24:
        GLINTS.append(((41.6, -15.5, 36.1), 0.05 * math.exp(-((since - 26) ** 2) / 3), "flash"))


def outside(t: float, shot: str, each_second: float, wave=0.0) -> None:
    """The arena, with the box standing in it."""
    eye, look, lens, *_ = EYE[shot](t, t)
    seconds = t * (COUNT[shot] - 1) / FPS
    arena.stands(eye, look, lens, seconds, wave)
    arena.ring(eye, look, lens)
    arena.floodlights()
    arena.ground()
    lit = arena.flashes(eye, look, lens, round(t * (COUNT[shot] - 1)), each_second, len(shot))
    for p, age in lit[:3]:  # the nearest ones are seen in the gold
        lamp(p, (-330, 0, 25), (60, 60), 90 * (1, 0.3, 0.1)[age], (0.9, 0.95, 1.0), only=True)
    garage(1.0, 420.0, full=False)
    paint, steel = plain("frame", (0.022, 0.03, 0.05), 0.35), metal.painted()
    white = plain("mark", (0.5, 0.5, 0.48), 0.5)
    for side in (-1, 1):  # the painted frame, worn; a ramp; a tripod and a drum of cable
        box((-341, side * 131 - 8, 0), (-336, side * 131 + 8, 182), paint)
        for i in range(17):  # a worn white line up the frame, broken where things knocked against it
            if (i * 7 + side) % 5:
                box((-341.6, side * 131 - 1.2, 3 + 10.4 * i), (-341, side * 131 + 1.2, 12.6 + 10.4 * i), white)
        box((-420, side * 74 - 34, 0), (-332, side * 74 + 34, 1.1), steel)
    box((-341, -139, 178), (-336, 139, 206), paint)
    kit.tube((-372, 186, 0), (-366, 180, 62), 1.2, steel)
    kit.tube((-352, 170, 0), (-364, 179, 62), 1.2, steel)
    kit.tube((-380, 170, 0), (-368, 179, 62), 1.2, steel)
    box((-376, 173, 60), (-358, 186, 72), plain("camera", (0.02, 0.02, 0.022), 0.4))
    kit.tube((-380, -196, 16), (-380, -176, 16), 16, plain("drum", (0.12, 0.07, 0.03), 0.7))
    kit.tube((-380, -193, 16), (-380, -179, 16), 13, plain("cable", (0.02, 0.02, 0.02), 0.5))


def box_(t: float) -> None:
    """Outside for the first time. In the black box there is one thin line of gold."""
    f = t * (COUNT["box"] - 1)
    outside(t, "box", 14 + 16 * t)
    eye = EYE["box"](t, t)[0]
    for seen, size, power in (((-92, 0, 12.2), (150, 5), 11 + 6 * t), ((-72, 0, 16), (90, 3), 6.0)):
        # The car is put into its place later, so the mirror is asked as if we had moved instead.
        a, b, c = mirror((eye[0] + WAITS, eye[1], eye[2]), seen, 90)
        lamp((a - WAITS, b, c), (seen[0] - WAITS, seen[1], seen[2]), size, power, WHITE, only=True)
    lamp((-560, 0, 14), (-102 - WAITS, 0, 9), (120, 5), 16 * max(0.0, min(1.0, (f - 19) / 8)), WHITE, only=True)
    dust(eye, (-330, 0, 40), t, 40, 0.3, 0.95, 0.06)


def reward(shot: str, t: float, power: float) -> None:
    """Broad warm sheets, each just where one part of the car mirrors it: here the gold is richest."""
    for seen, size, glow in (
        ((-78, -7.5, 11), (90, 46), 2.0),
        ((-70, 0, 14.5), (240, 110), 1.3),
        ((14, -16.5, 18), (150, 40), 1.7),
        ((33, -16, 30), (110, 60), 1.9),
        ((66, -12.5, 34), (120, 60), 1.7),
        ((40, 0, 43.5), (120, 50), 2.2),
    ):
        where, place_ = mirror_on(shot, t, seen, 170)
        lamp(where, place_, size, glow * power, WHITE, only=True, hard=1)


def out(t: float) -> None:
    """The reward: it rolls out of the dark into the lamps, and is suddenly all there."""
    outside(t, "out", 34)
    x = travel(t)[0]
    # Three high lamps in front of the opening; the car drives into their light.
    for y, power in ((-230, 34), (10, 20), (250, 26)):
        lamp((-620, y, 330), (-400, y * 0.1, 10), (170, 70), power, (0.9, 0.95, 1.0), hard=1)
    eye = EYE["out"](t, t)[0]
    reward("out", t, 0.25 + 0.75 * wake((t - 0.1) / 0.9, 0.6) if t > 0.1 else 0.25)
    lamp((-470, -190, 40), (-400, -20, 18), (120, 5), 26, WARM, only=True)
    lamp((-520, 210, 120), (-400, 10, 24), (30, 160), 14, COLD, only=True)
    lamp((x + 190, 60, 150), (x + 80, 0, 44), (200, 18), 26, COLD, only=True)
    lamp((eye[0] - 60, eye[1] - 40, 120), (x, 0, 25), (220, 60), 1.6, WARM, only=True)
    dust(eye, (-400, 0, 25), t, 50, 0.4, 1.6, 0.05)


def stadium(t: float) -> None:
    """All this, for something this small."""
    outside(t, "stadium", 40 + 60 * t, wave=min(1.0, 0.3 + 1.4 * t))
    for y, power in ((-230, 34), (10, 20), (250, 26)):
        lamp((-620, y, 330), (-400, y * 0.1, 10), (170, 70), power, (0.9, 0.95, 1.0), hard=1)
    reward("stadium", t, 1.0)
    lamp((-470, -190, 40), (-400, -20, 18), (120, 5), 26, WARM, only=True)
    lamp((-200, 90, 170), (-350, 0, 44), (260, 60), 18, WHITE, only=True)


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
    f.__name__.rstrip("_"): f
    for f in (flashes, lines, spine, wheel, above, face, door, crest, box_, out, stadium, hole, into, inside)
}


def world(power: float) -> None:
    """A dim blue night around everything. Only metal sees it: the floor and the walls stay dark."""
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("night")
    tree = scene.world.node_tree
    ground = tree.nodes["Background"]
    ground.inputs[0].default_value = (0.0008, 0.001, 0.0015, 1)
    sky = tree.nodes.new("ShaderNodeBackground")
    high = tree.nodes.new("ShaderNodeMapRange")  # a pale band over the horizon, darker above
    split = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(tree.nodes.new("ShaderNodeTexCoord").outputs["Generated"], split.inputs[0])
    tree.links.new(split.outputs[2], high.inputs[0])
    for i, v in enumerate((0.0, 0.75, power, power * 0.25), 1):
        high.inputs[i].default_value = v
    sky.inputs[0].default_value = (0.16, 0.34, 1.0, 1)
    tree.links.new(high.outputs[0], sky.inputs[1])
    ray = tree.nodes.new("ShaderNodeLightPath")
    either = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(ray.outputs["Is Glossy Ray"], either.inputs[0])
    tree.links.new(ground.outputs[0], either.inputs[1])
    tree.links.new(sky.outputs[0], either.inputs[2])
    tree.links.new(either.outputs[0], tree.nodes["World Output"].inputs[0])


def rigged() -> tuple:
    """Hangs the car on one hook and each wheel on its axle, without moving anything."""

    def hook(name, where):
        o = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(o)
        o.location = where
        return o

    root, axles = hook("car", (0, 0, 0)), {}
    for end, x in (("front", 0.0), ("rear", 121.0)):
        axles[end] = hook(end, Vector((x * SCALE, 0, 14.15 * SCALE)))
        axles[end].parent = root
    bpy.context.view_layer.update()
    for o in group("car").objects:
        if o.name.startswith(("wheel", "axle")):
            o.parent = axles["front" if "front" in o.name else "rear"]
        else:
            o.parent = root
        o.matrix_parent_inverse = o.parent.matrix_world.inverted()
    return root, axles


def expose(shot: str, t: float, count: int) -> None:
    """Gives camera, car and wheels their places just before, at, and just after the moment."""
    scene, shutter = bpy.context.scene, SHUTTER.get(shot, 0.5)
    step = 1 / max(1, count - 1)
    eye = scene.camera
    move = MOVE.get(shot)
    root, axles = rigged() if move else (None, {})
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    for part in (-0.5, -0.25, 0.0, 0.25, 0.5):
        now, frame = t + part * shutter * step, 1 + part * shutter
        if shot in EYE:
            where, look, *_ = EYE[shot](now, t)
            loose, tilt = (0.005, 5.0) if shot == "flashes" else (0.0007, 0.0)
            eye.location, turned = place(where, look, now * count / FPS, 3 + len(shot), loose, tilt)
            turned.make_compatible(eye.rotation_quaternion)
            eye.rotation_quaternion = turned
            eye.keyframe_insert("location", frame=frame)
            eye.keyframe_insert("rotation_quaternion", frame=frame)
        if move:
            x, y, turn, up, dip = move(now, t)
            root.location = Vector((x, y, up)) * SCALE
            root.rotation_euler = (0, dip, turn)
            root.keyframe_insert("location", frame=frame)
            root.keyframe_insert("rotation_euler", frame=frame)
            for axle in axles.values():
                axle.rotation_euler = (0, x / 14.15, 0)
                axle.keyframe_insert("rotation_euler", frame=frame)
    scene.render.use_motion_blur = shot in EYE
    scene.render.motion_blur_shutter = shutter
    scene.render.motion_blur_position = "CENTER"
    for o in group("car").objects:
        o.cycles.use_motion_blur, o.cycles.use_deform_motion = bool(move), False
        o.cycles.motion_steps = 3
    scene.frame_set(1)


def burned_in(scene) -> list:
    """Where the lights lie that burn into the lens, for `finish.py`: left, top, size, kind."""
    found, eye = [], scene.camera.matrix_world.translation
    solid = bpy.context.evaluated_depsgraph_get()
    for where, size, kind in GLINTS:
        way = at(*where) - eye  # not through a wall
        room = 60 * SCALE if kind == "lamp" else 9 * SCALE if way.length > 10 else 0.04
        if scene.ray_cast(solid, eye, way.normalized(), distance=max(0.01, way.length - room))[0]:
            continue
        u, v, deep = world_to_camera_view(scene, scene.camera, at(*where))
        if deep > 0 and size > 0.002:
            found.append([round(u, 5), round(1 - v, 5), round(size, 4), kind])
    return found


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
    count = a.run[0] if a.run else COUNT.get(a.shot, 48)
    named = [(f"{a.shot}-{round(t * 1000):04}{'-check' if a.check else ''}", t) for t in a.at]
    for name, t in moments(a.shot, *a.run) if a.run else named:
        file = a.out.resolve() / f"{name}.png"
        if a.run and file.exists():
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        s = bpy.context.scene
        GLINTS.clear()
        if a.shot == "inside":
            metal.OWN.clear()
        car(a.car, a.art, a.check)
        bpy.ops.mesh.primitive_plane_add(size=120)
        bpy.context.object.data.materials.append(metal.floor(a.shot in ("box", "out", "stadium", "flashes")))
        plug()
        cartridge()
        for name in ("cartridge", "Cylinder"):  # they are lit with the car
            o = bpy.data.objects[name]
            for home in tuple(o.users_collection):
                home.objects.unlink(o)
            group("car").objects.link(o)
        if a.shot in EYE:
            camera(*EYE[a.shot](t, t))
        SHOTS[a.shot](t)
        expose(a.shot, t, count)
        world(NIGHT.get(a.shot, 0.05))
        s.render.engine = "CYCLES"
        c = s.cycles
        c.samples, c.use_adaptive_sampling, c.adaptive_threshold, c.adaptive_min_samples = (
            a.samples,
            True,
            0.03,
            32,
        )
        c.max_bounces, c.glossy_bounces, c.diffuse_bounces = 8, 4, 2
        c.transparent_max_bounces = 12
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
        s.render.image_settings.file_format = "PNG"
        s.render.image_settings.color_mode, s.render.image_settings.color_depth = "RGB", "16"
        s.render.filepath = str(file)
        start = time.time()
        bpy.ops.render.render(write_still=True)
        file.with_suffix(".json").write_text(json.dumps(burned_in(s)))
        print(f"{a.shot} at {t}: {time.time() - start:.1f} s")


if __name__ == "__main__":
    main()
