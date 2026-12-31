"""Film B, the car itself: the gear is our wheel again, all parts hang in the air, five hits close it.

The way the parts fly home, the circling camera, its shake and the dip of the lamps follow `explode_assemble`
and `shot_2B` of Leon Lin's Escapement (MIT, see licenses/), in our measures and on the beat of our song.

python apps/team/cinema/parts.py <car.npz> <art folder> <out folder> <shot> [--at .5 | --run COUNT FIRST LAST EVERY]

Places are in millimetres of the car as its CAD has them: x from the front axle to the tail, y left, z up.
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).parent))
import cut
import kit
import lens as glass
import metal
import shoot
from kit import COLD, GLINTS, MIDDLE, SCALE, WARM, WHITE, dust, group, plain
from works import cycles

FPS, BEAT = 24, 24 * 60 / 87.4
COUNT = {k: cut.MACHINE[k] for k in ("into", "open", "close", "lock", "roar", "leaf")}
HITS = [round(k * BEAT) for k in (1, 2, 3, 4, 5)]  # 16, 33, 49, 66, 82
# Which hit brings it home, how far away it waits, how it is turned there (degrees).
AWAY = {
    "body": (0, (0, 0, 33), (0, 2, 0)),
    "ballast": (0, (-8, 0, 22), (0, 0, 14)),
    "axle_front": (0, (0, 0, 2), (0, 0, 0)), "axle_rear": (0, (0, 0, 2), (0, 0, 0)),
    "tube_front": (0, (0, 0, 14), (0, 0, 0)), "tube_rear": (0, (0, 0, 14), (0, 0, 0)),
    "tether_front": (0, (-16, 0, 7), (0, 0, 20)), "tether_rear": (0, (16, 0, 7), (0, 0, -20)),
    "bearing": (1, (0, 15, 0), (0, 0, 0)), "wheel": (1, (0, 44, 0), (0, 0, 0)),
    "cartridge": (2, (66, 0, 33), (0, 0, 0)),
    "halo": (3, (-10, 0, 62), (0, -7, 0)), "rearwing": (3, (34, 0, 50), (0, 12, 0)),
    "nose": (4, (-46, 0, 24), (0, 8, 0)),
}  # fmt: skip
RIDES = {"crest": "body", "mark": "body", "number": "body", "Cylinder": "halo", "notch": "cartridge", "sign": "body"}  # fixed to another part


def kind(name: str) -> str:
    name = RIDES.get(name, name)
    return name if name in AWAY else name.split("_")[0]


def waiting(name: str) -> tuple[int, Vector, tuple]:
    hit, off, turn = AWAY[kind(name)]
    off = Vector(off)
    if name.startswith(("wheel", "bearing")):  # to its own side; the inner bearing goes half as far
        y = bpy.data.objects[name]["middle"][1]
        off = Vector((off.x, math.copysign(off.y * (0.45 if name.startswith("bearing") and abs(y) < 22 else 1), y), off.z))
    return hit, off, turn


# How it comes home: how many frames it flies, how far it goes too far or springs back (share of its way), how long that takes.
WEIGHT = {"body": (11, -0.010, 7), "ballast": (10, 0.0, 1), "cartridge": (9, 0.020, 4), "halo": (6, 0.075, 7), "rearwing": (6, 0.095, 8),
          "nose": (7, 0.050, 6), "wheel": (8, 0.030, 5), "bearing": (6, 0.040, 4)}  # fmt: skip


def share(what: str, f: float) -> float:
    """1 while a part waits, 0 when it is home. What is heavy comes slowly and lies still, what is light springs back once."""
    long, spring, after = WEIGHT.get(what, (7, -0.016, 3))
    hit = HITS[AWAY[what][0]]
    s = f - hit
    if s <= -long:
        return 1.0 - 0.06 * max(0.0, f) / (hit - long)
    if s < 0:  # drawn in faster and faster
        return 0.94 * (1 - 2 ** (10 * ((s + long) / long - 1)))
    return spring * math.sin(math.pi * s / after) if s < after else 0.0


def shaken(f: float, much: float) -> Vector:
    """Every hit goes through the camera: five frames, each weaker and the other way."""
    out, pick = Vector((0, 0, 0)), np.random.default_rng(5)
    for s in HITS:
        way = Vector(pick.uniform((-1, -1, -0.3), (1, 1, 1))).normalized()
        k = f - s
        if 0 <= k < 5:
            steps = (1.0, -0.6, 0.35, -0.15, 0.05, 0.0)
            out += way * much * (steps[int(k)] + (steps[int(k) + 1] - steps[int(k)]) * (k % 1))
    return out


def lamps(f: float) -> float:
    """They dip on every hit, as if it took their power."""
    for s in HITS:
        k = f - s
        if 0 <= k < 3:
            return (0.32, 1.25, 1.08)[int(k)]
    return 1.0


# --- where the camera is, in mm of the car: eye, look, lens, stop, focus ----------------------------

HUB = Vector((0, -33 - 44, 14.15))  # the front wheel while it waits


REST = (25.9, -183.0, 15.0), (25.9, -33.0, 14.4), 35  # the last picture of film A, seen from the car


def eye_into(f):
    u = min(1.0, max(0.0, f / 23))
    near = 28.3 * 35 / (0.95 * 36 / 2.35)  # here the tyre is as tall as the wheel of the watch is
    side = 1 - (1 - min(1.0, u * 1.25)) ** 3  # it turns to the wheel at once, and falls into it faster and faster
    x, far = REST[0][0] * (1 - side), 150 + (near - 150) * (0.25 * u + 0.75 * u**3)
    return (x, -33 - far, 15 - 0.85 * side), (x, -33, 14.4 - 0.25 * side), 35, 6.3 + 2 * u, (0, -36, 14.15)


OPEN = Vector((236, -276, 40)), Vector((54, 0, 45))  # where the page explains the parts: `close` begins here


def eye_open(f):
    near = 28.3 * 28 / (1.22 * 36 / 2.35)  # as large as the last gear of the flight is
    u = min(1.0, max(0.0, (f - 6) / 26))
    u = 1 - (1 - u) ** 3 if u > 0.5 else 3.5 * u * u  # leaves softly, brakes long
    first, last = Vector((0, HUB.y - near, 14.15)), OPEN[0]
    eye = first.lerp(last, u) + Vector((-10, -62, 6)) * math.sin(math.pi * u)
    look = Vector((0, HUB.y, 14.15)).lerp(OPEN[1], min(1.0, u * 1.1))
    return eye, look, 28, 2.8 + 6 * u, Vector((0, HUB.y, 14.15)).lerp(Vector((20, -20, 40)), u)


def eye_close(f):
    """Low beside the hanging parts, then past the flank and the nose, until the car faces us as
    the last part comes home. The way of `shot_2B` of Escapement, a third of a circle in one breath."""
    u = min(1.0, max(0.0, f / 87))
    ease = 0.75 * u * u * (3 - 2 * u) + 0.25 * u
    begin = OPEN[0] - OPEN[1]
    first = math.atan2(begin.y, begin.x)
    a = first + (math.radians(-163) - first) * ease
    far = math.hypot(begin.x, begin.y) * (1 - 0.24 * ease)
    middle = OPEN[1].lerp(Vector((34, 0, 21)), ease)
    high = OPEN[0].z + (15 - OPEN[0].z) * ease + 9 * math.sin(math.pi * u) ** 2
    eye = Vector((middle.x + far * math.cos(a), middle.y + far * math.sin(a), high)) + shaken(f, 3.6)
    return eye, middle + shaken(f, 2.0), 28, 8 - 3 * ease, Vector((60, -40, 34)).lerp(Vector((-30, -8, 16)), ease)


def eye_lock(f):
    return (214 - 0.42 * f, -35, 44), (146, -1, 31.4), 85, 5.6, (149, -3, 32)


def eye_roar(f):
    back = 9 * rev(f)  # what comes out of it pushes the camera away
    return (-214 + 0.45 * f - back, -150 - 0.7 * back, 15 + 0.05 * f), (24, -4, 20 + 0.04 * f), 35, 4, (-20, -22, 16)


def eye_leaf(f):
    """The same place. It sinks a little and lets the car stand before what opens behind it."""
    first, look, *_ = eye_roar(35)
    u = min(1.0, max(0.0, f / 39))
    u = u * u * (3 - 2 * u)
    return Vector(first).lerp(Vector((-246, -96, 11)), u), Vector(look).lerp(Vector((20, 4, 30)), u), 35, 4 + 2 * u, (-20, -22, 16)


EYE = {k[4:]: v for k, v in list(globals().items()) if k.startswith("eye_")}


# --- where every part is ---------------------------------------------------------------------------


def pose(shot: str, f: float) -> dict:
    out = {}
    for o in group("car").objects:
        middle = Vector(o["middle"])
        hit, off, turn = waiting(o.name)
        part = {"into": 0.0, "open": 1.0, "close": share(kind(o.name), f) if shot == "close" else 0.0}.get(shot, 0.0)
        off, turn = off * part, [math.radians(v) * max(0.0, part) for v in turn]
        if part > 0.5:  # it hangs, and breathes
            seed = sum(map(ord, kind(o.name)))
            slow = (f + (0 if shot == "open" else 30)) / FPS
            off += Vector([1.1 * kit.sway(slow, seed + k) for k in (0, 1, 2)]) * (part - 0.5) * 2
        up = 0.0
        if shot == "close":  # the ones that are home feel each hit
            up = -sum(0.35 * math.exp(-(f - s) / 1.6) for s in HITS if f >= s and s != HITS[hit])
        if shot in ("roar", "leaf") and not o.name.startswith(("wheel", "axle", "bearing")):
            up = -1.1 * rev(f if shot == "roar" else 36 + f)  # the engine pushes the car down on its wheels
        if shot == "lock" and o.name in ("cartridge", "notch"):
            q = min(1.0, max(0.0, (f - 5) / 8))
            q = q * q * (3 - 2 * q)
            off, turn = Vector((1.6 * (1 - q), 0, 0)), [math.radians(-90) * (1 - q), 0, 0]
        spin = 0.0
        if o.name.startswith(("wheel", "axle")):
            if shot == "into":
                spin = shoot.held(37 + f) - math.radians(9.5 * 23 / 3 * (max(0.0, f) / 23) ** 3)
            elif shot == "open":  # 26 degrees a frame at the cut, as the gear had; then it runs out
                spin = math.radians(26) * 9 * (1 - math.exp(-max(-1.0, f) / 9))
            elif shot == "close":
                spin = math.radians(26) * 9 + 0.02 * min(f, HITS[1]) + 1.5 * math.pi * min(1.0, max(0.0, (f - HITS[1] + 8) / 13)) ** 2  # it arrives turning
        axis = Vector((middle.x, 0, 14.15)) if spin else middle
        if o.name == "notch":  # it sits off the middle of the bottle and turns with it
            axis = Vector((149, 0, kit.BORE))
        turned = Euler(turn).to_matrix() if not spin else Matrix.Rotation(spin, 3, "Y")
        out[o.name] = (axis - turned @ axis + off + Vector((0, 0, up)), turned.to_quaternion())
    return out


def rev(f: float) -> float:
    """The engine of the last shot: a first short roar, then the long one."""
    return max(0.0, math.exp(-((f - 6) ** 2) / 8)) * 0.6 + (1 / (1 + math.exp(-(f - 15) / 1.4))) * (1 - 0.35 * max(0.0, f - 20) / 15)


# --- light and what stands around -------------------------------------------------------------------


def lamp(where, to, *rest, **more):
    return kit.lamp((where[0] - MIDDLE, *where[1:]), (to[0] - MIDDLE, *to[1:]), *rest, **more)


def studio(shot: str, f: float, power: float, seen: float) -> None:
    """A black hall with a wet floor, lit as one lights cars for a living (after Bill Bennett, ASC): two large soft
    walls, warm on one side and cold on the other, black over it, and no lamp in the picture. What one sees of the
    room is a weak glow far behind, so that the car has an outline."""
    eye, look, *_ = EYE[shot](f)
    eye, look = Vector(eye), Vector(look)
    middle = Vector((50, 0, 30))
    side = (eye - middle).normalized()
    across = Vector((-side.y, side.x, 0)).normalized()
    flat = Vector((side.x, side.y, 0)).normalized()
    # The walls. They go with the camera, so whatever is looked at has something large to mirror.
    lamp(middle + across * 250 + flat * 60 + Vector((0, 0, 70)), middle, (330, 150), 3.0 * power, (1.0, 0.82, 0.60), car_only=True, hard=1)
    lamp(middle - across * 260 + flat * 20 + Vector((0, 0, 60)), middle, (330, 130), 1.7 * power, (0.86, 0.90, 1.0), car_only=True, hard=1)  # cold light on gold turns green: only a breath of it
    lamp((50, -10, 250), (50, 0, 30), (330, 90), 3.4 * power, (1.0, 0.90, 0.76), car_only=True, hard=1)
    kit.black((-MIDDLE + middle.x + flat.x * 200, flat.y * 200, 170), (0, 0, 30), (420, 90))
    # The line that draws the shape, and the edge towards the dark.
    lamp(middle + flat * 170 + across * 120 + Vector((0, 0, 14)), (50, 0, 22), (190, 7), 13 * power, WHITE, only=True)
    lamp(middle - flat * 190 - across * 110 + Vector((0, 0, 120)), (50, 0, 24), (260, 36), 26 * power, (0.80, 0.87, 1.0), car_only=True)
    lamp(middle - flat * 190 + across * 160 + Vector((0, 0, 80)), (50, 0, 18), (90, 80), 24 * power, WARM, car_only=True)
    if seen:  # far behind: no lamp, only that it is not black there
        glow = middle - flat * 900
        look_ = bpy.data.materials.new("far glow")
        tree = look_.node_tree
        here = tree.nodes.new("ShaderNodeTexCoord")
        ball_ = tree.nodes.new("ShaderNodeTexGradient")
        ball_.gradient_type = "QUADRATIC_SPHERE"
        tree.links.new(here.outputs["Object"], ball_.inputs[0])
        light = tree.nodes.new("ShaderNodeEmission")
        light.inputs[0].default_value = (0.21, 0.32, 0.52, 1)
        times = tree.nodes.new("ShaderNodeMath")
        times.operation, times.inputs[1].default_value = "MULTIPLY", 0.16 * power * seen
        tree.links.new(ball_.outputs["Fac"], times.inputs[0])
        tree.links.new(times.outputs[0], light.inputs[1])
        tree.links.new(light.outputs[0], tree.nodes["Material Output"].inputs[0])
        bpy.ops.mesh.primitive_plane_add(size=2, location=kit.at(glow.x - MIDDLE, glow.y, 40))
        o = bpy.context.object
        o.scale = (700 * SCALE, 330 * SCALE, 1)
        o.rotation_euler = flat.to_track_quat("Z", "Y").to_euler()
        o.data.materials.append(look_)
    lamp((50, 0, 420), (50, 0, 0), (420, 300), 0.22 * power, COLD).visible_glossy = False
    hall(shot, f, power * seen)
    dust((eye.x - MIDDLE, eye.y, eye.z), (look.x - MIDDLE, look.y, look.z), f / 60, 60, 0.3, 1.5, 0.05)


def hall(shot: str, f: float, power: float) -> None:
    """Tall bars of warm light stand around in the dark, one cold sheet hangs over them (the hall of Escapement, in our
    colours). As we go round the car they run through its gold. When the engine wakes it takes their power."""
    if shot == "roar":
        power *= 1 - min(1.0, max(0.0, (f - 3) / 9))
    if shot not in ("open", "close", "roar") or power < 0.01:
        return
    warm, dark = (1.0, 0.66, 0.36), plain("bar frame", (0.012, 0.012, 0.014), 0.4)
    for turn, far, high in ((152, 470, 150), (122, 520, 172), (86, 440, 132), (52, 540, 176), (20, 470, 150), (-8, 520, 160)):
        a = math.radians(turn)
        p = Vector((50 + far * math.cos(a), far * math.sin(a), 0))
        kit.box((p.x - MIDDLE - 9, p.y - 9, 0), (p.x - MIDDLE + 9, p.y + 9, 7), dark)
        kit.shine((p.x - MIDDLE - 4.5, p.y - 4.5, 7), (p.x - MIDDLE + 4.5, p.y + 4.5, high), 3.6 * power, 0.75, (1.0, 0.55, 0.25))
        o = lamp(p + (Vector((50, 0, 40)) - p).normalized() * 12 + Vector((0, 0, high * 0.55)), (50, 0, 30), (12, high * 0.9), 16 * power, warm)
        o.data.cycles.max_bounces = 2
    kit.shine((-70 - MIDDLE, -70, 236), (170 - MIDDLE, 70, 239), 0.9 * power, 1.0, (0.86, 0.92, 1.0))


# Each group has its own light while the five hits bring it home: what flies is what one looks at.
OWN_LIGHT = {0: (1.0, 0.80, 0.55), 1: (0.60, 0.78, 1.0), 2: (0.9, 0.95, 1.0), 3: (1.0, 0.90, 0.78), 4: (1.0, 0.74, 0.44)}


def follow(shot: str, f: float) -> None:
    """A small hard lamp with every part that still hangs. The next one to go home is the brightest."""
    eye = Vector(EYE[shot](f)[0])
    now = next((k for k, h in enumerate(HITS) if f < h), 5) if shot == "close" else -1
    for name, (off, _) in pose(shot, f).items():
        what = kind(name)
        if what not in ("wheel", "cartridge", "halo", "rearwing", "nose", "body"):
            continue
        hit = AWAY[what][0]
        p = Vector(bpy.data.objects[name]["middle"]) + off
        if off.length < 1 and hit != now:
            continue
        strong = 1.0 if hit == now else 0.6
        way = (eye - p).normalized()
        up = Vector((0, 0, 1))
        beside = way.cross(up).normalized()
        o = lamp(p + way * 60 + up * 62 + beside * (26 if p.y < 0 else -26), p, (34, 9), (62 if what in ("wheel", "halo") else 30) * strong, OWN_LIGHT[hit])
        o.visible_glossy = what in ("wheel", "halo")
        o.data.spread = math.radians(50)


SPARKS = [  # where iron meets, for each hit; rubber gives none
    [(0, -20, 14), (121, 17, 14)], [], [(149, 0, 31)], [(12, -8, 30), (142, -14, 39)], [(-9, -13, 12), (-9, 13, 12)],
]  # fmt: skip


def sparks(f: float) -> None:
    """Dozens of tiny ones, white where they leave, then orange, then red. They fall, jump once on the floor and die."""
    looks = [plain(f"spark{k}", c, 0.5, glow=g) for k, (c, g) in enumerate((((1.0, 0.80, 0.45), 130), ((1.0, 0.42, 0.10), 70), ((1.0, 0.14, 0.02), 24)))]
    points, faces, kinds = [], [], []

    def flown(start, way, s: float) -> np.ndarray:
        slow = (1 - math.exp(-0.16 * s)) / 0.16  # the air holds them
        p = start + way * slow
        p[2] -= 0.17 * s * s
        if p[2] < 0.3:
            p[2] = 0.3 + 0.35 * (0.3 - p[2]) * math.exp(-0.25 * s)
        return p

    for k, places in enumerate(SPARKS):
        age = f - HITS[k]
        if not -0.5 <= age < 15:
            continue
        for j, place_ in enumerate(places):
            pick = np.random.default_rng((k, j))
            for _ in range(95 if k == 4 else 70):
                way = pick.normal(0, 1, 3) * (1, 1, 0.8) + (0, 0, 0.35)
                fast, life, r = 0.6 + 9.5 * pick.random() ** 2.2, 2.5 + 11 * pick.random() ** 1.6, pick.uniform(0.045, 0.13)
                if age > life:
                    continue
                way *= fast / np.linalg.norm(way)
                a, b = (flown(np.array(place_, float), way, max(0.0, age + d)) for d in (-0.22, 0.22))
                along = b - a
                along /= max(1e-6, np.linalg.norm(along))
                side = np.cross(along, (0.3, 0.2, 1.0))
                side /= max(1e-6, np.linalg.norm(side))
                up, r, first = np.cross(side, along), r * (1 - 0.6 * age / life), len(points)
                for c, e in ((a - along * r, 0.4), (b + along * r, 1.0)):
                    points += [kit.at(*(c + (side * math.cos(q * math.pi / 2) + up * math.sin(q * math.pi / 2)) * r * e - (MIDDLE, 0, 0)))[:] for q in range(4)]
                faces += [(first + q, first + (q + 1) % 4, first + 4 + (q + 1) % 4, first + 4 + q) for q in range(4)]
                faces += [tuple(first + 4 + q for q in range(4)), tuple(first + 3 - q for q in range(4))]
                kinds += [0 if age < 0.22 * life else 1 if age < 0.62 * life else 2] * 6
            if age < 3:  # and for a blink they light what they come from
                lamp(np.array(place_) + (0, -26 if place_[1] <= 0 else 26, 16), place_, (4, 4), 60 * (1 - max(0.0, age) / 3), (1.0, 0.62, 0.30))
    if points:
        mesh = bpy.data.meshes.new("sparks")
        mesh.from_pydata(points, [], faces)
        for look in looks:
            mesh.materials.append(look)
        mesh.polygons.foreach_set("material_index", kinds)
        bpy.context.collection.objects.link(bpy.data.objects.new("sparks", mesh))


def into(f: float) -> None:
    """The last metre: straight at the wheel until only three rings of light are left of the world."""
    t = f / 23
    far = -33 - eye_into(f)[0][1]
    for side in (-1, 1):
        lamp((side * 60, -40, 48), (0, -33, 14), (12, 50), 80 * t, WHITE, car_only=True)
    lamp((0, -33 - far * 1.6, 84), (0, -33, 14), (60, 26), 9 * t, COLD, car_only=True)
    lamp((-38, -42, 58), (0, -33, 14), (9, 46), 120 * (1 - 0.6 * t), WHITE, car_only=True)
    lamp((34, -41, 44), (0, -33, 14), (30, 5), 46 * (1 - 0.6 * t), WARM, car_only=True)
    lamp((0, -90, 17), (0, -33, 14), (5, 5), 26, WARM, only=True)
    lamp((84, -120, 60), (84, -16, 28), (170, 4), 1.6 * (1 - t), COLD, only=True)


def open_(f: float) -> None:
    """The gear is the wheel. It lets go of us, and the whole car hangs in the air."""
    grown = min(1.0, max(0.0, (f - 5) / 20))
    studio("open", f, 0.05 + 0.95 * grown, grown)
    if grown > 0.3:
        follow("open", f)
    for side in (-1, 1):  # the same light as before the cut, for the three rings
        lamp((side * 60, HUB.y - 9, 48), HUB, (12, 50), 90 * (1 - 0.7 * grown), WHITE, car_only=True)
    lamp((0, HUB.y - 80, 70), HUB, (50, 20), 22 * (1 - 0.7 * grown), COLD, car_only=True)
    lamp((0, HUB.y + 20, 14.15), (0, HUB.y - 10, 14.15), (26, 26), 9 * (1 - grown), WARM, car_only=True)  # through the hub
    for k in range(6):  # a warm ring behind the tyre: the rim of the gear was bright there, and so the two are one
        a = math.tau * (k + 0.5) / 6
        out = Vector((math.cos(a), 0, math.sin(a)))
        o = lamp(HUB + out * 24 + Vector((0, 11, 0)), HUB + out * 13 - Vector((0, 6, 0)), (7, 7), 150 * (1 - 0.85 * grown), (1.0, 0.56, 0.22), car_only=True)
        o.data.cycles.max_bounces = 2


def close(f: float) -> None:
    """Five hits. After each a part belongs to the others."""
    studio("close", f, lamps(f), 1.0)
    follow("close", f)
    sparks(f)


def lock(f: float) -> None:
    """A quarter turn, from very near. Now it is tight."""
    a = math.radians(-70 + 5.5 * f)
    lamp((330, -20, 60), (149, 0, 31), (90, 60), 5, WHITE, only=True, hard=1)
    lamp((230, -150, 90), (149, -10, 34), (70, 30), 14, WARM, car_only=True)
    lamp((236, 84 * math.sin(a), 36 + 80 * math.cos(a)), (150, 0, 31), (100, 22), 24, WHITE)
    lamp((250, 60 * math.sin(a), 36 + 60 * math.cos(a)), (150, 0, 31), (40, 4), 40, WHITE, only=True)
    lamp((94, 120, 110), (150, 0, 44), (110, 26), 5, COLD)
    lamp((300, -80, 70), (150, 0, 31), (120, 70), 1.2, WARM)
    if 13 <= f < 17:
        GLINTS.append(((149.6 - MIDDLE, -3.4, 34.0), 0.10 * (1, 0.6, 0.3, 0.1)[int(f) - 13], "flash"))


def roar(f: float) -> None:
    """The engine. It pushes the car down on its wheels, and the air out over the water."""
    studio("roar", f, 0.8 + 0.45 * rev(f), 1.0)
    lamp((-120, -120, 60), (-20, -10, 14), (120, 40), 3.4, WHITE, only=True, hard=1)
    breath(f - 14)
    if f > 5:  # what comes out of the tail lights the mist and the wet floor behind it
        lamp((176, 0, 32), (420, 0, 6), (16, 16), 330 * rev(f), (1.0, 0.62, 0.30))


def breath(age: float) -> None:
    """A low roll of mist that runs outwards over the water, thick at its front and torn behind it."""
    if age <= 0:
        return
    look = bpy.data.materials.new("breath")
    tree = look.node_tree
    tree.nodes.clear()

    def node(kind_, *inputs, **settings):
        n = tree.nodes.new("ShaderNode" + kind_)
        for key, value in settings.items():
            setattr(n, key, value)
        for k, v in enumerate(inputs):
            if hasattr(v, "node"):
                tree.links.new(v, n.inputs[k])
            elif v is not None:
                n.inputs[k].default_value = v
        return n

    def math_(op, a, b=0.0):
        return node("Math", a, b, operation=op).outputs[0]

    front, thick = 60 + 23 * age - 0.24 * age * age, 34 + 4.4 * age
    place_ = node("NewGeometry").outputs["Position"]
    x, y, z = node("SeparateXYZ", place_).outputs
    x, y, z = (math_("DIVIDE", v, SCALE) for v in (x, y, z))
    far = math_("SQRT", math_("ADD", math_("POWER", math_("DIVIDE", x, 1.25), 2.0), math_("POWER", math_("DIVIDE", y, 0.85), 2.0)))
    # Large slow rolls; they travel outwards with the front.
    way = node("VectorMath", place_, operation="NORMALIZE").outputs[0]
    moved = node("VectorMath", place_, node("VectorMath", way, None, None, front * 0.55 * SCALE, operation="SCALE").outputs[0], operation="SUBTRACT").outputs[0]
    roll = node("TexNoise", moved)
    for word, value in (("Scale", 1.15), ("Detail", 5.0), ("Roughness", 0.6), ("Distortion", 0.7)):
        roll.inputs[word].default_value = value
    off = math_("ADD", math_("SUBTRACT", far, front), math_("MULTIPLY", math_("SUBTRACT", roll.outputs[0], 0.5), 95.0))
    ring = node("MapRange", math_("ABSOLUTE", off), 0.0, thick, 1.0, 0.0, interpolation_type="SMOOTHSTEP").outputs[0]
    behind = node("MapRange", off, -thick * 4.5, 0.0, 0.0, 0.35).outputs[0]
    behind = math_("MULTIPLY", behind, math_("LESS_THAN", off, 0.0))
    high = node("MapRange", z, 0.0, 14 + 1.1 * age, 1.0, 0.0, interpolation_type="SMOOTHSTEP").outputs[0]
    torn = node("MapRange", roll.outputs[0], 0.40, 0.66, 0.0, 1.0).outputs[0]
    dense = math_("MULTIPLY", math_("MULTIPLY", math_("MAXIMUM", ring, behind), high), math_("MULTIPLY", torn, 3.4 * math.exp(-age / 12)))
    body = node("VolumePrincipled")
    body.inputs["Color"].default_value, body.inputs["Anisotropy"].default_value = (0.86, 0.92, 1.0, 1), 0.35
    tree.links.new(dense, body.inputs["Density"])
    out = node("OutputMaterial")
    tree.links.new(body.outputs[0], out.inputs["Volume"])
    look.cycles.volume_sampling = "MULTIPLE_IMPORTANCE"
    bpy.ops.mesh.primitive_cube_add(size=1, location=kit.at(0, 0, 24.2))
    o = bpy.context.object
    o.scale = (1500 * SCALE, 1100 * SCALE, 48 * SCALE)
    o.data.materials.append(look)
    eye = Vector(EYE["roar"](14 + min(age, 21))[0])
    flat = Vector((eye.x - 50, eye.y, 0)).normalized()
    lamp(Vector((50, 0, 90)) - flat * 260, (50, 0, 6), (300, 40), 26, COLD).visible_glossy = False  # from behind: only so is mist seen


def leaf(f: float) -> None:
    """The dark behind the car was only gold leaf. It lets go, from the middle outwards. There stand five lights."""
    wave = 7 + 27 * max(0.0, f - 4)
    fade = max(0.0, 1 - f / 30)
    studio("leaf", f, 0.95 - 0.25 * (1 - fade), 0.0)
    breath(22 + f)
    eye, look, *_ = EYE["roar"](35)
    middle = Vector((50, 0, 30))
    flat = Vector((eye[0] - middle.x, eye[1] - middle.y, 0)).normalized()
    beside = Vector((-flat.y, flat.x, 0))
    wall = middle - flat * 900
    gold = bpy.data.materials.new("leaf")
    tree, body = gold.node_tree, gold.node_tree.nodes["Principled BSDF"]
    crease = tree.nodes.new("ShaderNodeTexNoise")
    crease.inputs["Scale"].default_value, crease.inputs["Detail"].default_value = 4.5, 7
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 1.0, 0.05
    folds = tree.nodes.new("ShaderNodeTexVoronoi")  # sharp folds, as in thin foil that was crumpled once
    folds.feature, folds.inputs["Scale"].default_value = "DISTANCE_TO_EDGE", 7.0
    tree.links.new(crease.outputs["Color"], folds.inputs["Vector"])
    fold = tree.nodes.new("ShaderNodeMapRange")
    for i, v in enumerate((0.0, 0.10, 0.0, 0.55), 1):
        fold.inputs[i].default_value = v
    tree.links.new(folds.outputs[0], fold.inputs[0])
    both = tree.nodes.new("ShaderNodeMath")
    tree.links.new(crease.outputs[0], both.inputs[0])
    tree.links.new(fold.outputs[0], both.inputs[1])
    tree.links.new(both.outputs[0], bump.inputs["Height"])
    tree.links.new(bump.outputs[0], body.inputs["Normal"])
    body.inputs["Base Color"].default_value, body.inputs["Metallic"].default_value = (1.0, 0.68, 0.27, 1), 1.0
    body.inputs["Roughness"].default_value = 0.21
    own = tree.nodes.new("ShaderNodeAttribute")
    own.attribute_name = "own"
    body.inputs["Emission Color"].default_value = (0.21, 0.32, 0.52, 1)
    tree.links.new(own.outputs["Fac"], body.inputs["Emission Strength"])
    pick, points, faces, glow = np.random.default_rng(5), [], [], []
    size, wide, tall = 25.0, 29, 14
    for i in range(-wide, wide):
        for k in range(tall):
            for part in range(3):  # each sheet, and two torn bits of it
                draws = pick.uniform(-1, 1, 12)
                u, z = (i + 0.5) * size, (k + 0.5) * size
                far = math.hypot(u, 1.6 * (z - 60))
                age = max(0.0, (wave - far) / 27 + 1.2 * draws[0]) if wave > 7 else 0.0
                if part and not age:
                    continue
                shine_ = max(0.0, 1 - math.hypot(u / 700, (z - 40) / 330)) ** 2 * 0.172 * max(0.0, 1 - age / 4)
                half = size / 2 * (1.0 if not part else 0.10 + 0.22 * abs(draws[1]))
                out = min(age, 40) * (13 + 9 * draws[2]) * (1 if not part else 1.4)
                centre = wall + flat * out + beside * (u + age * (0.026 * u + 3 * draws[3])) + Vector((0, 0, z + age * (3.0 + 2.8 * draws[4]) - 0.19 * age * age))
                spin = Euler([0.17 * age * v for v in draws[5:8]]).to_matrix() if age else Matrix.Identity(3)
                bend = min(1.0, age / 5) * 0.62
                first, n = len(points), 5 if not part else 3
                for a in range(n + 1):
                    for b in range(n + 1):
                        p, q = (2 * a / n - 1) * half, (2 * b / n - 1) * half
                        if age:  # torn, not cut
                            edge = 0.30 * min(1.0, age / 3) * half
                            p += edge * math.sin(5.1 * b + 9 * draws[8]) * (abs(p) > 0.9 * half) * -math.copysign(0.5 + 0.5 * math.sin(3 * b + 7 * draws[9]), p)
                            q += edge * math.sin(4.3 * a + 9 * draws[10]) * (abs(q) > 0.9 * half) * -math.copysign(0.5 + 0.5 * math.sin(4 * a + 7 * draws[11]), q)
                        curl = bend * half * (math.sin(1.9 * a / n + draws[8]) * draws[9] + math.sin(2.3 * b / n + draws[10]) * draws[11] + 0.45 * math.sin(4.4 * (a + b) / n + 6 * draws[9]) * draws[8])
                        place_ = centre + spin @ (beside * p + Vector((0, 0, q)) + flat * curl)
                        place_.z = max(0.4, place_.z)
                        points.append(kit.at(place_.x - MIDDLE, place_.y, place_.z)[:])
                        glow.append(shine_)
                faces += [(first + a * (n + 1) + b, first + (a + 1) * (n + 1) + b, first + (a + 1) * (n + 1) + b + 1, first + a * (n + 1) + b + 1)
                          for a in range(n) for b in range(n)]  # fmt: skip
    mesh = bpy.data.meshes.new("leaf")
    mesh.from_pydata(points, [], faces)
    mesh.shade_smooth()
    mesh.attributes.new("own", "FLOAT", "POINT").data.foreach_set("value", glow)
    mesh.materials.append(gold)
    bpy.context.collection.objects.link(bpy.data.objects.new("leaf", mesh))
    if f > 3:  # light comes through where it is gone, and lies on what flies
        rise = min(1.0, (f - 3) / 14)
        o = lamp(wall + Vector((0, 0, 260)) - flat * 60, middle + Vector((0, 0, 60)), (900, 120), 13 * rise, (1.0, 0.80, 0.55))
        o.visible_glossy = False
        lamp(wall + flat * 420 + beside * 420 + Vector((0, 0, 260)), wall + flat * 300 + Vector((0, 0, 120)), (300, 200), 12 * rise, WARM).visible_glossy = False
        # What flies must have something to mirror: a warm wall behind us, high, and one on each side.
        for way, high_, glow_ in ((0, 330, 5.5), (-520, 150, 8), (520, 150, 6)):
            lamp(middle + flat * 420 + beside * way + Vector((0, 0, high_)), wall + flat * 380 + Vector((0, 0, 110)), (420, 200), glow_ * rise, (1.0, 0.84, 0.62) if way <= 0 else (0.75, 0.86, 1.0))
        steel = plain("gantry", (0.012, 0.012, 0.014), 0.5)
        post = wall - flat * 120
        for k in range(-1, 2, 2):
            p = post + beside * 215 * k
            kit.tube((p.x - MIDDLE, p.y, 0), (p.x - MIDDLE, p.y, 210), 5, steel)
        p, q = post - beside * 220, post + beside * 220
        kit.tube((p.x - MIDDLE, p.y, 205), (q.x - MIDDLE, q.y, 205), 6, steel)
        red = plain("start light", (1.0, 0.035, 0.012), 0.4, glow=9 * rise)
        for k in range(5):
            c = post + beside * (k - 2) * 78
            for z in (150, 186):
                bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=13.5 * SCALE, location=kit.at(c.x - MIDDLE, c.y, z))
                bpy.context.object.data.materials.append(red)
            if rise > 0.5:
                GLINTS.append(((c.x - MIDDLE, c.y, 168), 0.022 * rise, "lamp"))


SHOTS = {"into": into, "open": open_, "close": close, "lock": lock, "roar": roar, "leaf": leaf}
SHUTTER = {"into": 0.75, "open": 0.75}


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
        wanted = [(f"{a.shot}-{round(t * 1000):04}", t * (COUNT[a.shot] - 1)) for t in a.at]
    for name, f in wanted:
        file = a.out.resolve() / f"{name}.png"
        if a.run and file.exists():
            continue
        begun = time.time()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        GLINTS.clear()
        kit.FALLEN[0] = 0.0
        metal.FAR[0] = True
        shoot.car(a.car, a.art, False)
        bpy.ops.mesh.primitive_plane_add(size=120)
        bpy.context.object.data.materials.append(metal.floor())
        shoot.plug()
        shoot.cartridge()
        for name_ in ("cartridge", "Cylinder"):
            o = bpy.data.objects[name_]
            for home in tuple(o.users_collection):
                home.objects.unlink(o)
            group("car").objects.link(o)
        if a.shot == "lock":  # a line on the bottle, a line on the car: they meet
            red = plain("sign", (0.75, 0.03, 0.02), 0.4)
            for word, inner, outer, x in (("notch", 1.2, 3.0, 149.35), ("sign", 11.6, 14.6, 148.9)):
                before = set(bpy.data.objects)
                kit.tube((x - MIDDLE, 0, kit.BORE + inner), (x - MIDDLE, 0, kit.BORE + outer), 0.22, red)
                o = (set(bpy.data.objects) - before).pop()
                bpy.context.collection.objects.unlink(o)
                group("car").objects.link(o)
                o.name = word
            bpy.context.view_layer.update()
        for o in group("car").objects:
            corners = [o.matrix_world @ Vector(c) for c in o.bound_box]
            o["middle"] = [(min(c[k] for c in corners) + max(c[k] for c in corners)) / 2 / SCALE for k in range(3)]
            o["home"] = list(o.location)
        eye, look, lens, stop, focus = EYE[a.shot](f)
        shift = Vector((-MIDDLE, 0, 0))
        camera = kit.camera(Vector(eye) + shift, Vector(look) + shift, lens, stop, Vector(focus) + shift)
        SHOTS[a.shot](f)
        shutter = SHUTTER.get(a.shot, 0.5)
        bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
        for part in (-0.5, -0.25, 0.0, 0.25, 0.5):
            now, key = f + part * shutter, 1 + part * shutter
            where, at_, *_ = EYE[a.shot](now)
            camera.location, turned = kit.place(Vector(where) + shift, Vector(at_) + shift, now / FPS, 9)
            turned.make_compatible(camera.rotation_quaternion)
            camera.rotation_quaternion = turned
            camera.keyframe_insert("location", frame=key)
            camera.keyframe_insert("rotation_quaternion", frame=key)
            for name_, (off, spin) in pose(a.shot, now).items():
                o = bpy.data.objects[name_]
                o.rotation_mode = "QUATERNION"
                home = Vector(o["home"])
                o.location = spin @ home + off * SCALE
                spin.make_compatible(o.rotation_quaternion)
                o.rotation_quaternion = spin
                o.keyframe_insert("location", frame=key)
                o.keyframe_insert("rotation_quaternion", frame=key)
        scene.render.use_motion_blur, scene.render.motion_blur_shutter = True, shutter
        scene.render.motion_blur_position = "CENTER"
        scene.frame_set(1)
        shoot.world(0.022)
        cycles(a.wide, a.samples, round(f * 997) % 9973)
        scene.render.filepath = str(file)
        built = time.time()
        bpy.ops.render.render()
        file.parent.mkdir(parents=True, exist_ok=True)
        file.with_suffix(".json").write_text(json.dumps([*shoot.burned_in(scene), [0, 0, 1, "raw"]]))
        glass.develop(file)
        print(f"{a.shot} at {f}: built in {built - begun:.1f} s, {time.time() - built:.1f} s")


if __name__ == "__main__":
    main()
