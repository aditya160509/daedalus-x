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
import lens
import machine
import metal
from kit import (
    BORE, COLD, GLINTS, MIDDLE, SCALE, WARM, WHITE, Triple, air, at, ball, black, box, camera, card,
    drops, dust, garage, group, lamp, mix, night, place, plain, shine, wake,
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
    for word, value in (("wall", wall), ("sunk", sunk), ("patch", np.ones_like(wall)), ("ember", sunk if name == "number" else 0 * sunk)):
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
        if name == "body" and not check:  # around the engraving the body has no edge: it goes on as the patch
            own = np.zeros(len(p), np.float32)
            for cut_name, seen in SEEN.items():
                a, b = cuts[f"{cut_name}/a"], cuts[f"{cut_name}/b"]
                other = p[:, 2] if seen == "side" else p[:, 1]
                near = (p[:, 0] > a[0] - 4) & (p[:, 0] < a[-1] + 4) & (other > b[0] - 4) & (other < b[-1] + 4)
                own[near & (p[:, 1] < -2 if seen == "side" else p[:, 2] > 30)] = 1
            mesh.attributes.new("patch", "FLOAT", "POINT").data.foreach_set("value", own)
        kind = name.split("_")[0]
        if kind == "wheel" and not check:
            middle = (p.min(axis=0) + p.max(axis=0)) / 2 * SCALE
            looks["wheel"] = metal.tyre(
                str(art / "mark.png"), 431 / 2176, (middle[0], middle[2]), SCALE, middle[1]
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

def feather(where: Triple, turn: Triple, long=10.0, glow=0.10, dark=False) -> None:
    """One golden feather: a bent shaft and barbs that part here and there."""
    pick, points, faces = np.random.default_rng(26), [], []
    count = 130

    def spine(u):
        return np.array((u * long, 0.09 * long * math.sin(2.2 * u), long * (0.10 * math.sin(math.pi * u) + 0.03 * u)))

    for side in (-1, 1):
        gap = 0.0
        for i in range(count):
            u = 0.16 + 0.84 * i / count
            gap = gap * 0.8 + (pick.uniform(0.2, 0.5) if pick.random() < 0.03 else 0)
            wide = 0.145 * long * math.sin(math.pi * min(1, (u - 0.1) * 1.05)) ** 0.6 * (1 if side > 0 else 0.7)
            root, first = spine(u), len(points)
            for j in range(5):
                v = j / 4
                lean = 1.5 * v * wide * 0.55 + gap * v
                thin = 0.0044 * long * (1 - 0.6 * v)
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
    colour = (0.02, 0.014, 0.008) if dark else (1.0, 0.70, 0.34)
    mesh.materials.append(plain("feather", colour, 0.34, metallic=0.85, glow=glow))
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

    return there(shot, t, mirror(back(EYE[shot](t, t)[0]), seen, far)), there(shot, t, seen)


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


# From here on the car drives. It is asked for in frames, `f`, so that a cut can carry its speed on.
STAYS, TURNED = 900.0, math.radians(-14)  # mm from the box at which it stops, and how it stands there


SINKS = -0.22  # mm: the rubber stands on a patch and not on a line. That is weight


def gone(shot: str, t: float) -> float:
    """How far the front of the car is from where it slept, in mm."""
    f = t * (COUNT[shot] - 1)
    if shot == "half":
        return 226 + 3.1 * f + 0.004 * f * f  # it already rolls when we see it
    if shot == "halo":  # it starts a little further back than the last shot ended, or nothing opens
        return 128 + 5.6 * f + 0.10 * f * f
    if shot == "flank":
        return 452 + 7.6 * f
    if shot == "hero":
        return STAYS - 142 * (1 - min(1.0, t * 1.12)) ** 2.0
    return STAYS


def drive(shot: str):
    def move(t, _=0):
        far = gone(shot, t)
        turn = TURNED * {"hero": 0.55 + 0.45 * min(1.0, 1.2 * t), "stadium": 1.0, "stop": 1.0, "still": 1.0}.get(shot, 0.0)
        up, dip = SINKS, 0.0
        if shot == "half":  # the front wheels roll over the sill
            after = (t * (COUNT[shot] - 1) - 20) / 5
            if after > 0:
                dip = math.exp(-after * 0.8) * math.sin(2.4 * after)
                up, dip = SINKS - 0.9 * dip, math.radians(0.5) * dip
        if shot in ("halo", "flank"):  # the road is not a table
            up = SINKS + 0.16 * kit.sway(t * 2.2, 61)
            dip = math.radians(0.10) * kit.sway(t * 2.6, 66)
        if shot == "hero":  # it brakes, the nose goes down and comes back
            after = (t - 0.86) * COUNT[shot] / 7
            dip = math.radians(-0.32) * (math.exp(-after) * math.cos(2.2 * after) if after > 0 else min(1.0, max(0.0, t * 1.6)))
        spin = 0.0
        if shot == "stop":  # the only thing in the world that turns: once in eight seconds
            spin = -math.tau * t * (COUNT[shot] - 1) / FPS / 8 + math.tau * HELD
        if shot == "still":
            spin = held(t * (COUNT[shot] - 1) + 1) + STAYS / 14.15
        return -far, 0, turn, up, dip, spin

    return move


OUT = ("half", "halo", "flank", "hero", "stadium")  # the drive, in its order
HELD = 0.02  # so that GARUDA stands upright at the end of the frozen moment


def there(shot: str, t: float, p: Triple) -> Triple:
    """A place on the car, given as if it stood in its garage, where it is now."""
    x, y, turn, *_ = MOVE[shot](t, t)
    c, s = math.cos(turn), math.sin(turn)
    u, v = p[0] + MIDDLE, p[1]
    return c * u - s * v + x - MIDDLE, s * u + c * v + y, p[2]


def eye_half(t, _):
    return mix((-596, -136, 12.5), (-590, -134, 12.5), t), mix((-357, -8, 17), (-361, -8, 17), t), 85, 4, (-352, -14, 15)


def eye_halo(t, _):
    x = -gone("halo", t)
    return (x - 13, 0, 58.5), (x - 150, 0, 30 + 6 * t), 14, 7, (x - 90, 0, 20)


def eye_flank(t, _):
    u = 1 - max(0.0, 1 - t) ** 1.7
    x = -gone("flank", t) + mix((-60, 0, 0), (52, 0, 0), u)[0]
    return (x - 16, -152, 21 + 5 * u), (x, -14, 24 + 6 * u), 62, 3.2, (x, -16, 28)


def eye_hero(t, _):
    u = t * t * (3 - 2 * t) * 0.6 + t * 0.4
    return mix((-1236, -168, 12), (-1094, -141, 15), u), mix((-880, -8, 24), (-917, 0, 21), u), 35, 2.8, (-gone("hero", t) - 62, -14, 17)


# Thrown up like a ball: from the last picture of `hero` over the car, and down beside its front wheel.
# Around the car it only ever turns one way, so there is no back and forth.
TOP, UPRIGHT = 540.0, 46.0  # how high it gets, and how far it still is from straight above


def flight(around: float, wide: float, high: float, middle: Triple) -> Triple:
    return middle[0] + wide * math.cos(around), middle[1] + wide * math.sin(around), high


def over() -> tuple[Triple, float]:
    """What it looks at from the top, and from which side."""
    return there("stop", 0, (2, 0, 18)), TURNED - math.radians(104)


def eye_stadium(t, _):
    u = min(1.0, max(0.0, t))
    rise = 1 - (1 - u) ** 2.3 * (1 + 1.3 * u)  # off quickly, but not with a jolt, and slower and slower
    begin, look = (-1094, -141, 15), (-917, 0, 21)
    middle, side = over()
    wide, around = math.hypot(begin[0] - look[0], begin[1]), math.atan2(begin[1], begin[0] - look[0])
    turn = u * u * (3 - 2 * u)
    seen = mix(look, middle, turn)
    eye = flight(mix((around,) * 3, (side,) * 3, turn)[0], wide + (UPRIGHT - wide) * turn, 15 + (TOP - 15) * rise, seen)
    return eye, seen, 35, 5.6, seen


def eye_stop(t, _):
    v = min(1.0, max(0.0, t * (COUNT["stop"] - 1) / 64))
    fall = v**3 * (10 - 15 * v + 6 * v * v)  # it hangs, falls, and lands without a sound
    out = min(1.0, 1.25 * v)
    out = out * out * (3 - 2 * out)
    middle, side = over()
    wheel_, last = there("stop", 1, (-28, -33, 14.4)), there("stop", 1, (-28, -183, 15.0))
    seen = mix(middle, wheel_, out)
    eye = flight(mix((side,) * 3, (TURNED - math.pi / 2,) * 3, out)[0], UPRIGHT + (150 - UPRIGHT) * out, TOP + (last[2] - TOP) * fall, seen)
    return eye, seen, 35, 4 + 2.3 * out, mix(middle, there("stop", 1, (-40, -40, 14)), out)


def eye_still(t, _):
    """Film B begins in the last picture of film A."""
    return eye_stop(1, 1)


def held(f: float) -> float:
    """How the front wheel stands, f frames after film A has ended. It is the only thing that still turns."""
    return -STAYS / 14.15 - math.tau * (COUNT["stop"] - 1 + f) / FPS / 8 + math.tau * HELD


def part_of(middle: float) -> int:
    """The dream: 0 beside the wheel, 1 towards us and over us, 2 gone."""
    f = middle * (COUNT["flashes"] - 1) + 0.01
    return 0 if f < 10 else 1 if f < 18 else 2


def eye_flashes(t, middle):
    f, part = t * (COUNT["flashes"] - 1), part_of(middle)
    x = travel_flashes(t, middle)[0]
    if part == 0:  # the wheel stands where it will stand when time has stopped, and as large
        a = x - 27.5 + 1.5 * kit.sway(f / 3, 71)
        return (a - 9, -109, 11.5 + kit.sway(f / 3, 72)), (a, -33, 14.6), 17, 11, (x - 60, -33, 14)
    if part == 1:
        return (-1130, -30, 9), (-600, -6, 21), 24, 8, (-1000, 0, 18)
    f -= 18
    return (x + 230 + 26 * f, 26, 74 + 2 * f), (x - 90, 4, 12), 50, 8, (x + 60, 0, 30)


def travel_flashes(t, middle):
    f, part = t * (COUNT["flashes"] - 1), part_of(middle)
    x = (-60 - 105 * f, -330 - 128 * (f - 10), -100 - 118 * (f - 18))[part]
    bump = 0.35 * kit.sway(f / 5, 40)
    return x, 0, 0, 0.35 * kit.sway(f / 6, 44), bump * 0.5


EYE = {k[4:]: v for k, v in list(globals().items()) if k.startswith("eye_")}
MOVE = {shot: drive(shot) for shot in ("half", "halo", "flank", "hero", "stadium", "stop", "still")}
MOVE["flashes"] = travel_flashes
SHUTTER = {"flashes": 0.95, "stadium": 0.2, "stop": 0.3, "crest": 0.2, "spine": 0.3, "above": 0.35}
NIGHT = {"flashes": 0.16, "half": 0.1, "halo": 0.3, "flank": 0.34, "hero": 0.36, "stadium": 0.32, "stop": 0.16, "still": 0.04,
         "crest": 0.12, "lines": 0.02, "door": 0.015}  # fmt: skip
COUNT = {shot: length for film in "ba" for shot, (_, length) in cut.spans(film).items()}


# --- the shots --------------------------------------------------------------------------------------


def flashes(t: float) -> None:
    """What it dreams of: a real circuit at night, seen in three pictures too fast to study."""
    f, part = t * (COUNT["flashes"] - 1), part_of(t)
    eye, _, lens, *_ = eye_flashes(t, t)
    x = travel_flashes(t, t)[0]
    arena.track(eye, lens, (x, 105) if part != 1 else None)
    lamp((x - 60, -150, 170), (x, 0, 20), (520, 70), 7, WHITE, car_only=True, hard=1)
    lamp((x - 60, 190, 120), (x, 0, 20), (420, 50), 8, (1.0, 0.6, 0.28), only=True)
    lamp((x - 260, -20, 90), (x - 60, 0, 14), (60, 90), 5, COLD, only=True)
    lamp((x + 240, 30, 150), (x + 60, 0, 30), (200, 60), 7 if part == 2 else 3, COLD, only=True)
    if part == 0:  # lamps beside the road run over the wheel
        lamp((x - 140 + 70 * (f % 3), -70, 70), (x - 54, -33, 14), (26, 60), 26, WHITE, only=True)
    now = round(f)
    if now in (0, 1):  # one hears it before one sees it
        GLINTS.append(((0, 0, 0), (0.0, 0.35)[now], "level"))
    if now in (10, 18):  # somebody takes a photograph: the eye has no time to see that it was a cut
        GLINTS.append(((0, 0, 0), 0.8, "white"))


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
    lit = wake(t + 0.06, 0.16)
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
    lit = wake((t - 0.2) / 0.8, 0.3) * out if t > 0.2 else 0.0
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
    feather((-93, -26, 8.6), (0.25, -0.05, 2.7), 8)  # caught on the front wing. One takes it for dirt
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
    p = (f - 55) / 16
    if 0 <= p <= 1:  # something crosses the light. Dark, one golden glint, gone: a thought, not a sight
        glint = 0.2 * math.exp(-(((p - 0.62) / 0.09) ** 2))
        feather((150, -25 + 24 * p + 1.5 * math.sin(5 * p), 35 + 10 * p**0.8), (0.4 + 0.8 * p, 1.2 + 0.5 * math.sin(3 * p), 1.2 + 1.1 * p),
                11, glint, dark=glint < 0.08)  # fmt: skip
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


def outside(t: float, shot: str, each_second: float, wave=0.0, house=False) -> None:
    """The arena, with or without the box standing in it."""
    eye, look, lens, *_ = EYE[shot](t, t)
    since = sum(COUNT[k] for k in OUT[: OUT.index(shot)])
    seconds = (since + t * (COUNT[shot] - 1)) / FPS
    arena.stands(eye, look, lens, seconds, wave)
    arena.floodlights()
    arena.ground()
    arena.ring(eye, look, lens)
    lit = arena.flashes(eye, look, lens, round(t * (COUNT[shot] - 1)), each_second, len(shot))
    for p, age in lit[:3]:  # the nearest ones are seen in the gold
        lamp(p, there(shot, t, (0, 0, 25)), (60, 60), 90 * (1, 0.3, 0.1)[age], (0.9, 0.95, 1.0), only=True)
    if house:
        the_box()


def the_box() -> None:
    """The door it comes out of: a worn painted frame."""
    garage(1.0, 420.0, full=False)
    paint = plain("frame", (0.022, 0.03, 0.05), 0.35)
    white = plain("mark", (0.5, 0.5, 0.48), 0.5)
    for side in (-1, 1):
        box((-341, side * 131 - 8, 0), (-336, side * 131 + 8, 182), paint)
        for i in range(17):  # a worn white line up the frame, broken where things knocked against it
            if (i * 7 + side) % 5:
                box((-341.6, side * 131 - 1.2, 3 + 10.4 * i), (-341, side * 131 + 1.2, 12.6 + 10.4 * i), white)
    box((-341, -139, 178), (-336, 139, 206), paint)


def reward(shot: str, t: float, power: float, edge: float | None = None) -> None:
    """Broad warm sheets, each just where one part of the car mirrors it: here the gold is richest.

    With `edge` only what has come out past that place is lit: behind it is still night.
    """
    for seen, size, glow in (
        ((-78, -7.5, 11), (90, 46), 2.0),
        ((-70, 0, 14.5), (240, 110), 1.3),
        ((-40, -13, 17), (130, 60), 1.8),
        ((14, -16.5, 18), (150, 34), 0.62),
        ((33, -16, 30), (110, 60), 1.9),
        ((66, -12.5, 34), (120, 60), 1.7),
        ((40, 0, 43.5), (120, 50), 2.2),
    ):
        where, place_ = mirror_on(shot, t, seen, 170)
        here = 1.0 if edge is None else max(0.0, min(1.0, (edge - place_[0]) / 26))
        if here:
            lamp(where, place_, size, glow * power * here, WHITE, only=True, hard=1)


def half(t: float) -> None:
    """Half of it. The nose comes out of the black and stops the light; behind it is still night."""
    outside(t, "half", 26, 0.3, house=True)
    eye, look, *_ = eye_half(t, t)
    # Hard light from the side, cut off by the frame of the door.
    lamp((-420, -330, 96), (-350, 0, 14), (26, 90), 46, WHITE, car_only=True)
    lamp((-470, -300, 30), (-356, -8, 14), (60, 7), 30, WARM, only=True)
    lamp((-520, 170, 120), (-360, 10, 24), (30, 160), 22, COLD, only=True)
    lamp((-250, 40, 170), (-300, 0, 40), (200, 30), 9, COLD, only=True)  # its outline, before the light
    lamp((-430, -20, 230), (-372, 0, 10), (90, 120), 5, WHITE, car_only=True)
    reward("half", t, 1.9, edge=-322)
    air((-332, -120, 1), (-120, 120, 170), 0.004, t)
    dust(eye, look, t, 60, 0.4, 1.3, 0.035)


def halo(t: float) -> None:
    """Its own eyes: black, then the opening comes and everything outside bursts open."""
    outside(t, "halo", 60, 0.6, house=True)
    x = -gone("halo", t)
    eye, look, *_ = eye_halo(t, t)
    out = max(0.0, min(1.0, (-250 - x) / 90))  # the nose is past the door
    for k in range(9):  # lamps over the way, passed one after another: they run over the nose towards us
        a = -420 - 130 * k
        lamp((a, 0, 150), (a + 60, 0, 20), (16, 190), 9 * (0.15 + 0.85 * out), (0.95, 0.96, 1.0), car_only=True)
    lamp((x - 210, -40, 120), (x - 80, 0, 18), (60, 110), 3.4 * out, WARM, only=True)
    lamp((-420, 0, 120), (x - 60, 0, 20), (30, 200), 6 * (0.25 + 0.75 * t), COLD, only=True)
    for side in (-1, 1):
        lamp((x - 60, side * 150, 80), (x - 40, 0, 24), (160, 40), 3 * out + 0.3, COLD, only=True)
    dust(eye, look, t, 50, 0.3, 1.2, 0.03)


def flank(t: float) -> None:
    """The camera runs beside it. Wheel, crest and name pass through the lamps."""
    outside(t, "flank", 60, 0.7)
    x = -gone("flank", t)
    eye, look, *_ = eye_flank(t, t)
    for k in range(9):  # sheets of light that stand beside the way; the car carries their mirror along
        a = -330 - 96 * k
        lamp((a, -230, 74), (a + 10, -10, 26), (30, 150), 4.4, ((1.0, 0.84, 0.62), (0.80, 0.90, 1.0))[k % 2], car_only=True)
    lamp((look[0] + 10, -210, 120), (look[0], -14, 28), (170, 60), 2.6, WARM, only=True, hard=1)
    lamp((look[0] - 30, -190, 14), (look[0], -14, 22), (140, 9), 7, WHITE, only=True)
    lamp((x + 30, 60, 150), (x + 20, 0, 44), (240, 20), 16, COLD, only=True)
    reward("flank", t, 0.75)
    dust(eye, look, t, 40, 0.4, 1.6, 0.03)


def shown(power=1.0, high=False) -> None:
    """The lamps for the place where it stops. The strongest stands right over it, so its shadow lies under it."""
    for y, glow in ((-300, 15), (30, 9), (290, 12)):
        o = lamp((-1240, y, 330), (-920, y * 0.1, 10), (170, 70), glow * power, (0.9, 0.95, 1.0), hard=1)
        o.visible_glossy = not high  # from above the wet floor would show them as white patches
    # A pool of light on the wet floor: the eye goes where the floor is bright.
    pool = lamp((-880, 10, 560), (-872, 0, 0), (210, 120), 34 * power, (1.0, 0.92, 0.80))
    pool.data.spread = math.radians(40)
    pool.visible_glossy = False
    lamp((-960, -230, 40), (-880, -20, 18), (150, 6), 26 * power, WARM, only=True)
    lamp((-700, 60, 170), (-840, 0, 44), (240, 40), 26 * power, COLD, only=True)


SHORE = 16


def standing(shot: str, t: float) -> None:
    """Where rubber meets a wet floor: a dark rim of water, and two wet lines from where it came."""
    water, damp = plain("rim of water", (0.0025, 0.0028, 0.0032), 0.02), plain("wet line", (0.006, 0.0062, 0.0068), 0.10)
    pick = np.random.default_rng(12)
    for x, y in ((0.0, -26.1), (0.0, 26.1), (121.0, -24.1), (121.0, 24.1)):
        points, n = [], 40
        for q in range(n):
            a = math.tau * q / n
            r = 1 + 0.10 * math.sin(3 * a + x + y) + 0.07 * math.sin(5 * a + 2 * y)
            points.append(at(*there(shot, t, (x - MIDDLE + 9.5 * r * math.cos(a), y + 9.4 * r * math.sin(a), 0.0))[:2], 0.10)[:])
        for name, look, rows, faces in (("rim", water, points, [tuple(range(n))]),):
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(rows, [], faces)
            mesh.materials.append(look)
            bpy.context.collection.objects.link(bpy.data.objects.new(name, mesh))
        if x:  # behind the rear wheels: one wet line, uneven at its edges, that dries out
            rows, faces, bend, n = [], [], 0.00055, 150  # it came straight and turned in
            for k in range(n):
                a = x + 7 + 2.6 * k
                left = (1 - k / n) ** 0.5
                rough_ = [0.9 * math.sin(k / 2.3 + s_ * 2 + y) + 0.7 * math.sin(k / 0.9 + s_) + pick.normal(0, 0.35) for s_ in (0, 1)]
                hole = 1.0 if math.sin(k / 7.0 + y) + 0.8 * math.sin(k / 3.1) > -1.1 + 1.0 * k / n else 0.25
                for side, e in ((-1, rough_[0]), (1, rough_[1])):
                    rows.append(at(*there(shot, t, (a - MIDDLE, y + side * (5.2 * left * hole + 0.35 * e * left) + bend * (a - x) ** 2, 0.0))[:2], 0.07)[:])
                if k:
                    faces.append((2 * k - 2, 2 * k - 1, 2 * k + 1, 2 * k))
            mesh = bpy.data.meshes.new("wet")
            mesh.from_pydata(rows, [], faces)
            mesh.materials.append(damp)
            bpy.context.collection.objects.link(bpy.data.objects.new("wet", mesh))
    # Rain that stands: still black water around the place, in which the whole stadium hangs upside down.
    for x, y, r, long, seed in ((-150, -96, 46, 1.9, 1), (30, 104, 62, 2.1, 2), (190, -92, 52, 1.6, 3), (-70, -210, 70, 1.8, 4), (-230, 60, 58, 1.5, 5),
                                (120, 230, 90, 1.7, 6), (330, 40, 66, 1.9, 7), (60, -70, 17, 2.4, 8), (-120, 40, 15, 1.7, 9)):  # fmt: skip
        for shore in range(SHORE + 1):  # the floor is damp around it, darker and smoother towards the water
            u, points, n = shore / SHORE, [], 150
            for q in range(n):
                a = math.tau * q / n
                edge = r * (1 + 0.24 * math.sin(2 * a + seed) + 0.17 * math.sin(3 * a + 2.3 * seed) + 0.09 * math.sin(7 * a + seed * 5) + 0.05 * math.sin(13 * a + seed * 3))
                edge *= 1 + 0.30 * (1 - u) * (1 + 0.5 * math.sin(4 * a + 3 * seed))
                points.append(at(*there(shot, t, (x + long * edge * math.cos(a), y + 0.8 * edge * math.sin(a), 0.0))[:2], 0.010 + 0.036 * u + 0.0002 * seed)[:])
            mesh = bpy.data.meshes.new("puddle")
            mesh.from_pydata(points, [], [tuple(range(n))])
            mesh.materials.append(water if shore == SHORE else plain(f"shore{shore}", (0.0265 - 0.021 * u,) * 3, 0.50 - 0.36 * u**1.5))
            bpy.context.collection.objects.link(bpy.data.objects.new("puddle", mesh))


def hero(t: float) -> None:
    """There it is. It rolls up to the lens and stands."""
    outside(t, "hero", 80, 0.9)
    shown()
    standing("hero", t)
    reward("hero", t, 1.15)
    eye, look, *_ = eye_hero(t, t)
    dust(eye, look, t, 50, 0.4, 1.4, 0.035)


def stadium(t: float) -> None:
    """All this, for something this small. The same shot goes on, up into the air."""
    outside(t, "stadium", 90 + 90 * t, 1.0)
    shown(high=True)
    standing("stadium", t)
    arena.mirrored(sum(COUNT[k] for k in OUT[:-1]) / FPS + t * (COUNT["stadium"] - 1) / FPS, 1.0, 0.0)
    reward("stadium", t, 1.15 + 0.5 * t)


def stop(t: float, after=0.0, beat=None, on=1.0) -> None:
    """Every camera fires. Then nothing moves any more, but for us and one wheel."""
    f = t * (COUNT["stop"] - 1)
    eye, look, lens, *_ = eye_stop(t, t)
    held = sum(COUNT[k] for k in OUT) / FPS
    fall = max(0.0, 1 - max(0.0, f - 6) / 50)
    frozen(eye, look, lens, held, 0.05 + 0.2 * fall, on)
    if on:
        arena.stars(eye, look, lens, max(0.0, f - 50) * 0.7)  # they wait until we are down and see them
    # With every beat of the heart the gold takes a breath.
    beat = beat if beat is not None else max(math.exp(-(f - b) / 3.2) * min(1.0, (f - b + 1) / 2) for b in (24, 40.5, 57)) if f >= 24 else 0.0
    shown(0.3 * fall, True)
    standing("stop", t)
    if on:
        arena.mirrored(0.0, 0.0, 0.55 * on)
    if on:
        reward("stop", t, (0.5 * fall + 0.045 + 0.12 * beat) * on)
    near = min(1.0, max(0.0, (f - 22) / 36))
    seen = there("stop", t, (-54, -33, 14.15))
    # A flat strip over the rubber, a cold line on the flank behind, a warm point on the hub.
    for where, size, glow, colour in (
        ((-92, -42, 58), (9, 46), 130, WHITE), ((-20, -41, 44), (30, 5), 50, WARM), ((-54, -120, 60), (46, 12), 2.0, COLD),
    ):  # fmt: skip
        lamp(there("stop", t, where), seen, size, glow * near, colour, car_only=True)
    lamp(there("stop", t, (-54, -90, 17)), seen, (5, 5), 26 * near * (0.7 + 0.6 * beat), WARM, only=True)
    lamp(there("stop", t, (30, -120, 60)), there("stop", t, (30, -16, 28)), (170, 4), (1.6 + 2.4 * beat) * near, COLD, only=True)
    lamp(there("stop", t, (10, 90, 120)), there("stop", t, (10, 0, 42)), (200, 8), 5 * near, COLD, only=True)
    if near > 0.4:
        dust(eye, look, held / 90, 70, 0.25, 1.2, 0.028)
    # The feather: far behind, small, not quite sharp, sinking. Nobody points at it.
    f += after
    feather(there("stop", t, (-122 + 0.05 * f, 66, 47 - 0.07 * f)), (1.0, -0.25 + f / 900, TURNED + 0.1 + f / 420), 13, 0.05 * on)
    drops(there("stop", t, (-20, -95, 16)), 110, (90, 70, 24))
    drops(there("stop", t, (110, -20, 12)), 60, (60, 46, 14))
    drops(there("stop", t, (0, -60, 150)), 160, (150, 90, 190))
    # A few hang where we fall past them: large lenses with the whole car in them, upside down.
    # Only the water sees these lamps: a cold sky over it, a warm window at one side. That is what makes it shine.
    for where, size, glow, colour in (((-28, -90, 140), (190, 60), 26, (0.62, 0.8, 1.0)), ((90, -60, 40), (26, 70), 70, WARM), ((-150, -80, 40), (18, 80), 60, WHITE),
                                      ((-28, 30, 90), (260, 40), 24, WARM)):
        lamp(there("stop", t, where), there("stop", t, (-28, -80, 18)), size, glow * near, colour).light_linking.receiver_collection = group("water")
    for x, y, z, r in ((-80, -84, 27, 2.3), (-66, -92, 6.5, 1.3), (6, -78, 30, 1.7), (18, -96, 8, 1.1), (-22, -70, 5, 0.8), (-92, -62, 15, 1.0), (30, -66, 21, 0.9),
                       (-60, -96, 92, 2.4), (34, -84, 150, 2.6), (-30, -70, 236, 2.8), (40, -52, 330, 3.0)):  # fmt: skip
        kit.drop(there("stop", t, (x, y, z)), r)
    for o in tuple(group("water").objects):  # one that passes right before the lens is only a white stripe
        if (o.location - kit.at(*eye)).length < (70 if o.scale.x > 0.6 * SCALE else 30) * SCALE:
            bpy.data.objects.remove(o)
    for k, o in enumerate(group("water").objects):  # some of them catch a lamp just so
        p = o.location / SCALE
        p = Vector((p.x - MIDDLE, p.y, p.z))
        toward = (Vector(eye) - p).normalized()
        r = o.scale.x / SCALE
        if near and p.z > 1.5 and (r > 0.6 or (k % 5 == 0 and r > 0.13)):
            spark = 0.6 + 0.4 * math.sin(f / 7 + 2.4 * k)
            GLINTS.append((tuple(p + toward * (r * 1.3 + 0.6) + Vector((-0.45 * r, 0, 0.5 * r))), (0.019 if r > 0.6 else 0.010) * near * spark * (0.35 + 0.65 * on), "flash"))
    if f < 1.5:
        GLINTS.append(((0, 0, 0), (0.93, 0.8)[round(f)], "white"))


def still(t: float) -> None:
    """The heart beats once. Time comes back, all the water falls at the same moment, and the lights go out."""
    f = t * (COUNT["still"] - 1)
    kit.FALLEN[0] = max(0.0, f - 10)
    beat = math.exp(-(f - 6) / 3.2) * min(1.0, (f - 5) / 2) if f > 5 else 0.0
    stop(1.0, after=f + 1, beat=max(0.0, beat), on=1.0 if f < 21 else (0.35, 0.8, 0.0)[min(2, int(f - 21))])


def frozen(eye, look, lens, seconds: float, light: float, on=1.0) -> None:
    """The same arena at the moment of the flash, with its lamps out."""
    arena.stands(eye, look, lens, seconds, 1.0, phones=(0.12 + 4 * light) * on)
    arena.floodlights(light * on)
    arena.ground()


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
    f.__name__: f
    for f in (flashes, lines, spine, wheel, above, face, door, crest, half, halo, flank, hero, stadium, stop, still, hole, into, inside)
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
            loose, tilt = {"flashes": (0.005, 5.0), "halo": (0.003, 1.2), "flank": (0.0016, 0.5)}.get(shot, (0.0007, 0.0))
            eye.location, turned = place(where, look, now * count / FPS, 3 + len(shot), loose, tilt)
            turned.make_compatible(eye.rotation_quaternion)
            eye.rotation_quaternion = turned
            eye.keyframe_insert("location", frame=frame)
            eye.keyframe_insert("rotation_quaternion", frame=frame)
        if move:
            x, y, turn, up, dip, *spin = move(now, t)
            root.location = Vector((x, y, up)) * SCALE
            root.rotation_euler = (0, dip, turn)
            root.keyframe_insert("location", frame=frame)
            root.keyframe_insert("rotation_euler", frame=frame)
            for axle in axles.values():
                axle.rotation_euler = (0, x / 14.15 + (spin[0] if spin else 0), 0)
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
        if kind in ("white", "level"):  # the whole picture
            found.append([0, 0, size, kind])
            continue
        way = at(*where) - eye  # not through a wall
        room = 60 * SCALE if kind == "lamp" else 9 * SCALE if way.length > 10 else 0.04
        # A light has a size: what passes before it covers it bit by bit, and its glow goes and comes softly.
        far, free = max(0.01, way.length - room), 0
        across = 0.006 * way.length * 2 * math.tan(scene.camera.data.angle / 2)
        side = way.cross(Vector((0, 0, 1))).normalized()
        rays = [(0.0, 0.0)] + [(r, math.tau * k / 6 + r) for r in (0.5, 1.0) for k in range(6)]
        for r, turn in rays:
            aim = way + (side * math.cos(turn) + side.cross(way).normalized() * math.sin(turn)) * r * across
            free += not scene.ray_cast(solid, eye, aim.normalized(), distance=far)[0]
        if not free:
            continue
        size *= free / len(rays)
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
        kit.FALLEN[0] = 0.0
        if a.shot == "inside":
            metal.OWN.clear()
        arena.DATA = Path(a.car).parent
        metal.FAR[0] = a.shot in (*OUT, "stop", "still")
        metal.WET[0] = 1.0 if a.shot in ("hero", "stadium", "stop", "still") else 0.0
        car(a.car, a.art, a.check)
        bpy.ops.mesh.primitive_plane_add(size=120)
        bpy.context.object.data.materials.append(metal.floor(a.shot in (*OUT, "stop", "still", "flashes")))
        plug()
        cartridge()
        for name in ("cartridge", "Cylinder"):  # they are lit with the car
            o = bpy.data.objects[name]
            for home in tuple(o.users_collection):
                home.objects.unlink(o)
            group("car").objects.link(o)
        shot, now, long = a.shot, t, count
        if shot == "stop" and round(t * (count - 1)) == 1:  # in the white the dream comes back, for one frame
            shot, long = "flashes", COUNT["flashes"]
            now = 6 / (long - 1)
        if shot in EYE:
            camera(*EYE[shot](now, now))
        SHOTS[shot](now)
        if shot != a.shot:
            GLINTS.append(((0, 0, 0), 0.72, "white"))
        expose(shot, now, long)
        dim = max(0.25, 1 - now * 1.3) if shot == "stop" else 1.0
        world(NIGHT.get(shot, 0.05) * dim)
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
        bpy.ops.render.render()
        file.parent.mkdir(parents=True, exist_ok=True)
        file.with_suffix(".json").write_text(json.dumps([*burned_in(s), [0, 0, 1, "raw"]]))
        lens.develop(file)
        print(f"{a.shot} at {t}: {time.time() - start:.1f} s")


if __name__ == "__main__":
    main()
