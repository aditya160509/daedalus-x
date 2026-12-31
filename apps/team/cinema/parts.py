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
import kit
import metal
import shoot
from kit import COLD, GLINTS, MIDDLE, SCALE, WARM, WHITE, dust, group, mix, plain, shine
from works import cycles

FPS, BEAT = 24, 24 * 60 / 87.4
COUNT = {"into": 24, "open": 30, "close": 88, "lock": 12, "roar": 36}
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


def share(hit: int, f: float) -> float:
    """1 while a part waits, 0 when it is home, a little below 0 when it has gone too far."""
    s = f - HITS[hit]
    if s <= -7:
        return 1.0 - 0.06 * max(0.0, f) / (HITS[hit] - 7)
    if s < 0:  # drawn in faster and faster
        return 0.94 * (1 - 2 ** (10 * ((s + 7) / 7 - 1)))
    way = {0: -0.016, 1: 0.005, 2: 0.002}
    return way.get(int(s), 0.0) + (way.get(int(s) + 1, 0.0) - way.get(int(s), 0.0)) * (s % 1) if s < 3 else 0.0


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


def eye_into(f):
    far = 330 + (shoot.HEAD_ON - 330) * (1 - (1 - min(1.0, max(0.0, f / 23))) ** 2.2)
    return (0, -33 - far, 14.15), (0, 0, 14.15), 50, 8, (0, -33, 14.15)


def eye_open(f):
    near = 28.3 * 28 / (0.95 * 36 / 2.35)
    u = min(1.0, max(0.0, (f - 6) / 23))
    u = 1 - (1 - u) ** 3 if u > 0.5 else 3.5 * u * u  # leaves softly, brakes long
    first, last = Vector((0, HUB.y - near, 14.15)), Vector((-118, -292, 80))
    eye = first.lerp(last, u) + Vector((-40, -30, 0)) * math.sin(math.pi * u)
    look = Vector((0, HUB.y, 14.15)).lerp(Vector((54, 0, 51)), min(1.0, u * 1.1))
    return eye, look, 28, 2.8 + 6 * u, Vector((0, HUB.y, 14.15)).lerp(Vector((20, -20, 40)), u)


def eye_close(f):
    u = min(1.0, max(0.0, f / 87))
    ease = u**1.5 / (u**1.5 + (1 - u) ** 1.5)
    a, far = math.radians(-64 + 122 * ease), 318 - 88 * u
    high = 24 + 30 * math.sin(math.pi * min(1.0, u * 1.15)) - 8 * u
    middle = Vector((54, 0, 50 - 27 * ease))
    eye = middle + Vector((-far * math.sin(a), -far * math.cos(a), high - middle.z)) + shaken(f, 4.0)
    return eye, middle + shaken(f, 2.2), 28, 4, (20, -14, 26)


def eye_lock(f):
    return (212 - 0.5 * f, -34, 44), (146, -1, 31.4), 85, 5.6, (149, -3, 32)


def eye_roar(f):
    return (-214 + 0.5 * f, -150, 15), (24, -4, 20 + 0.04 * f), 35, 4, (-20, -22, 16)


EYE = {k[4:]: v for k, v in list(globals().items()) if k.startswith("eye_")}


# --- where every part is ---------------------------------------------------------------------------


def pose(shot: str, f: float) -> dict:
    out = {}
    for o in group("car").objects:
        middle = Vector(o["middle"])
        hit, off, turn = waiting(o.name)
        part = {"into": 0.0, "open": 1.0, "close": share(hit, f)}.get(shot, 0.0)
        off, turn = off * part, [math.radians(v) * max(0.0, part) for v in turn]
        if part > 0.5:  # it hangs, and breathes
            seed = sum(map(ord, kind(o.name)))
            slow = (f + (0 if shot == "open" else 30)) / FPS
            off += Vector([1.1 * kit.sway(slow, seed + k) for k in (0, 1, 2)]) * (part - 0.5) * 2
        up = 0.0
        if shot == "close":  # the ones that are home feel each hit
            up = -sum(0.35 * math.exp(-(f - s) / 1.6) for s in HITS if f >= s and s != HITS[hit])
        if shot == "roar" and not o.name.startswith(("wheel", "axle", "bearing")):
            up = -1.1 * rev(f)  # the engine pushes the car down on its wheels
        if shot == "lock" and o.name in ("cartridge", "notch"):
            q = min(1.0, max(0.0, (f - 2) / 5))
            q = q * q * (3 - 2 * q)
            off, turn = Vector((1.6 * (1 - q), 0, 0)), [math.radians(-90) * (1 - q), 0, 0]
        spin = 0.0
        if o.name.startswith(("wheel", "axle")):
            if shot == "into":
                spin = math.radians(0.5 * 11.5 * (max(0.0, f) / 23) ** 1.6 * f)
            elif shot == "open":  # 26 degrees a frame at the cut, as the gear had; then it runs out
                spin = math.radians(26) * 9 * (1 - math.exp(-max(-1.0, f) / 9))
            elif shot == "close":
                spin = math.radians(26) * 9 + 0.02 * f * max(0.0, 1 - f / HITS[1])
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
    """A black hall with a wet floor. Slim lamps stand far behind, and their mirrors hang in the gold."""
    eye, look, *_ = EYE[shot](f)
    eye, look = Vector(eye), Vector(look)
    middle = Vector((50, 0, 36))
    lamp((50, -20, 230), (50, 0, 40), (320, 60), 4.2 * power, WHITE, car_only=True, hard=1)
    lamp((50, 190, 120), (50, 0, 40), (330, 24), 9 * power, COLD, only=True)
    lamp((250, 40, 90), (60, 0, 40), (24, 150), 8 * power, COLD, only=True)
    lamp((-190, 60, 80), (-20, 0, 30), (24, 120), 7 * power, WARM, only=True)
    # One sheet goes with the camera: what it looks at always has something warm to mirror.
    side = (eye - middle).normalized()
    across = Vector((-side.y, side.x, 0))
    lamp(middle + side * 200 + across * 170 + Vector((0, 0, 120)), middle, (180, 90), 2.6 * power, WARM, only=True, hard=1)
    lamp(middle + side * 190 - across * 190 + Vector((0, 0, 20)), middle, (12, 150), 9 * power, WHITE, only=True)
    # Rubber and black parts mirror nothing: these are for them.
    lamp(middle + side * 150 + across * 210 + Vector((0, 0, 60)), (50, 0, 14), (60, 90), 15 * power, WHITE, car_only=True)
    lamp(middle - side * 170 - across * 130 + Vector((0, 0, 110)), (50, 0, 20), (150, 40), 34 * power, COLD, car_only=True)
    lamp(middle - side * 170 + across * 150 + Vector((0, 0, 70)), (50, 0, 14), (40, 90), 24 * power, WARM, car_only=True)
    if seen:
        for k in range(-4, 5):  # they are seen, and light the water under them
            a = math.atan2(-side.y, -side.x) + 0.24 * k + 0.05 * math.sin(7 * k)
            far = 760 + 90 * math.cos(5 * k)
            x, y = 50 + far * math.cos(a), far * math.sin(a)
            shine((x - MIDDLE - 1.1, y - 1.1, 4), (x - MIDDLE + 1.1, y + 1.1, 150 + 40 * ((k * 7) % 3)), 2.6 * power * seen, 1.0, (1.0, 0.80, 0.56) if k % 3 else COLD)
    lamp((50, 0, 420), (50, 0, 0), (420, 300), 0.12 * power, COLD).visible_glossy = False
    dust((eye.x - MIDDLE, eye.y, eye.z), (look.x - MIDDLE, look.y, look.z), f / 60, 60, 0.3, 1.5, 0.05)


SPARKS = [  # where iron meets, for each hit; rubber gives none
    [(0, -20, 14), (121, 17, 14)], [], [(149, 0, 31)], [(12, -8, 30), (142, -14, 39)], [(-9, -13, 12), (-9, 13, 12)],
]  # fmt: skip


def sparks(f: float) -> None:
    look = plain("spark", (1.0, 0.45, 0.1), 0.5, glow=70)
    for k, places in enumerate(SPARKS):
        age = f - HITS[k]
        if not -0.5 <= age < 9:
            continue
        for j, place_ in enumerate(places):
            pick = np.random.default_rng((k, j))
            for _ in range(9 if k == 4 else 6):
                way = pick.normal(0, 1, 3)
                way[2] = abs(way[2]) * 0.8 + 0.2
                speed, life = pick.uniform(5, 16), pick.uniform(3, 8)
                if age > life:
                    continue
                a, b = max(0.0, age - 0.35), age + 0.35
                way *= speed / np.linalg.norm(way)
                p, q = (np.array(place_) + way * s + (0, 0, -0.55 * s * s) for s in (a, b))
                p[2], q[2] = max(0.4, abs(p[2])), max(0.4, abs(q[2]))
                kit.tube((p[0] - MIDDLE, p[1], p[2]), (q[0] - MIDDLE, q[1], q[2] + 0.01), 0.16 * (1 - age / life) + 0.05, look)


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
    for side in (-1, 1):  # the same light as before the cut, for the three rings
        lamp((side * 60, HUB.y - 9, 48), HUB, (12, 50), 90 * (1 - 0.7 * grown), WHITE, car_only=True)
    lamp((0, HUB.y - 80, 70), HUB, (50, 20), 22 * (1 - 0.7 * grown), COLD, car_only=True)
    lamp((0, HUB.y + 20, 14.15), (0, HUB.y - 10, 14.15), (26, 26), 9 * (1 - grown), WARM, car_only=True)  # through the hub


def close(f: float) -> None:
    """Five hits. After each a part belongs to the others."""
    studio("close", f, lamps(f), 1.0)
    sparks(f)


def lock(f: float) -> None:
    """A quarter turn, from very near. Now it is tight."""
    a = math.radians(-70 + 11 * f)
    lamp((330, -20, 60), (149, 0, 31), (90, 60), 5, WHITE, only=True, hard=1)
    lamp((230, -150, 90), (149, -10, 34), (70, 30), 14, WARM, car_only=True)
    lamp((236, 84 * math.sin(a), 36 + 80 * math.cos(a)), (150, 0, 31), (100, 22), 24, WHITE)
    lamp((250, 60 * math.sin(a), 36 + 60 * math.cos(a)), (150, 0, 31), (40, 4), 40, WHITE, only=True)
    lamp((94, 120, 110), (150, 0, 44), (110, 26), 5, COLD)
    lamp((300, -80, 70), (150, 0, 31), (120, 70), 1.2, WARM)
    if 7 <= f < 11:
        GLINTS.append(((149.6 - MIDDLE, -3.4, 34.0), 0.10 * (1, 0.6, 0.3, 0.1)[int(f) - 7], "flash"))


def roar(f: float) -> None:
    """The engine. It pushes the car down on its wheels, and the air out over the water."""
    studio("roar", f, 0.75 + 0.35 * rev(f), 1.0)
    lamp((-120, -120, 60), (-20, -10, 14), (120, 40), 3.4, WHITE, only=True, hard=1)
    age = f - 14
    if age > 0:  # a ring of torn-off water runs outwards, low over the floor
        pick, far = np.random.default_rng(12), 40 + 26 * age - 0.28 * age * age
        kit.drops((900, 0, 0), 1, (1, 1, 1))  # makes the drop
        drop = bpy.data.meshes["drop"].copy()
        drop.materials.clear()  # so small and so fast it is white, not clear
        drop.materials.append(plain("foam", (0.75, 0.85, 1.0), 0.4, glow=0.35 * max(0.0, 1 - age / 26)))
        for _ in range(1500):
            a, r = pick.uniform(0, math.tau), far * pick.normal(1, 0.07) + pick.uniform(-6, 10)
            o = bpy.data.objects.new("spray", drop)
            o.location = kit.at(50 + 1.25 * r * math.cos(a) - MIDDLE, 0.85 * r * math.sin(a), abs(pick.normal(0, 3.4)) * min(1, age / 6) + 0.4)
            o.rotation_euler = (0, math.pi / 2, a)
            size = 0.17 * pick.lognormal(0, 0.55) * max(0.2, 1 - age / 34) * SCALE
            o.scale = (size, size, size * 7)  # torn long by its speed
            bpy.context.collection.objects.link(o)


SHOTS = {"into": into, "open": open_, "close": close, "lock": lock, "roar": roar}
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
        bpy.ops.render.render(write_still=True)
        file.with_suffix(".json").write_text(json.dumps(shoot.burned_in(scene)))
        print(f"{a.shot} at {f}: built in {built - begun:.1f} s, {time.time() - built:.1f} s")


if __name__ == "__main__":
    main()
