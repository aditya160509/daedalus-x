"""The race: our car against its seven earlier selves, on the real Silverstone, in the spray, until the sun goes down.

python apps/team/cinema/lap.py <car.npz> <art folder> <out folder> <shot> [--at .5 | --run COUNT FIRST LAST EVERY]

Where every car is, how it leans and how its wheels turn comes from `drive3.py`; where the water is from `spray3.py`.
"""

import math
import sys
from functools import cache
from pathlib import Path

import bpy
import cut
import drive3
import dusk
import kit
import land
import metal
import numpy as np
import shoot
import spray3
import take
from kit import SCALE, plain
from mathutils import Matrix, Vector
from take import lamp

SHOTS = ("race_0", "race_a", "race_b", "race_c", "race_d", "race_e", "race_f", "race_g", "race_h", "race_i", "race_j", "race_k", "dive", "race_m", "race_n", "race_q", "race_r", "race_s")
SHUTTER = {"race_q": 0.5, "race_r": 0.5, "race_s": 0.5, "race_n": 0.45, "race_m": 0.4, "race_k": 0.6, "race_e": 0.75, "race_c": 0.6, "race_b": 0.6, "race_f": 0.6, "race_g": 0.6, "race_i": 0.6, "race_j": 0.4, "race_d": 0.22}
MIDDLE = Matrix.Translation((-1.3475, 0, 0))


@cache
def spot(shot: str) -> land.Spot:
    """The origin of a shot lies under our car in the middle of it; the land is turned so that it drives to -x there."""
    if shot in ("dive", "race_k"):
        c = drive3.state("dive", 0, 400)
        return land.Spot(c["x"], c["y"], math.degrees(c["yaw"]))
    c = drive3.state(shot, 0, (take.LONG[shot] - 1) / 2 if shot not in ("race_a", "race_b") else 10)
    return land.Spot(c["x"], c["y"], math.degrees(c["yaw"]))


def stand(shot: str, k: int, f: float, leaning=True) -> Matrix:
    """Where car `k` is in the scene. Without `leaning` only its place on the road: that is what the wheels keep to."""
    c, here = drive3.state(shot, k, f), spot(shot)
    at = Matrix.Translation(here.local((c["x"], c["y"], c["z"] if leaning else c["ground"])).tolist())
    way = here.turn @ at @ Matrix.Rotation(-math.radians(90) - c["yaw"], 4, "Z")
    if leaning:
        way = way @ Matrix.Rotation(-c["pitch"], 4, "Y") @ Matrix.Rotation(-c["roll"], 4, "X")
    return way @ MIDDLE


def wheel(name: str, c: dict, flat: Matrix) -> Matrix:
    """A wheel on its axle: it steers in front, turns faster behind when the engine pulls."""
    front = "front" in name
    axle = Vector((0.0 if front else 121.0 * SCALE, 0, 14.15 * SCALE))
    y = (26.1 if front else 24.1) * SCALE * (1 if "left" in name else -1)
    about = axle + Vector((0, y, 0))
    turn = Matrix.Rotation(-c["steer"], 4, "Z") if front else Matrix.Identity(4)
    spin = Matrix.Rotation(-(c["spin"] if front else c["spin_rear"]) % math.tau, 4, "Y")
    return flat @ Matrix.Translation(about) @ turn @ spin @ Matrix.Translation(-about)


# --- the seven black cars ----------------------------------------------------------------------------


def primer():
    """Black primer over the marks of the cutter: a car that was never finished. Wet, and dirty from the road up."""
    p = metal.Paint("steel-primer")
    _, _, z = p.node("SeparateXYZ", p.place).outputs
    cut = p.node("TexWave", p.place, bands_direction="X")
    cut.inputs["Scale"].default_value, cut.inputs["Distortion"].default_value, cut.inputs["Detail"].default_value = 42, 0.6, 2
    cloud, drops = p.noise(0.10, detail=6), p.noise(0.012, detail=3)
    dirt = p.math("MULTIPLY", p.between(z, 0.15, 0.75, 1, 0), p.between(cloud, 0.35, 0.65, 0.2, 1))
    colour = p.mix(p.between(cloud, 0.3, 0.7, 0, 1), (0.009, 0.009, 0.010), (0.017, 0.017, 0.018))
    colour = p.mix(p.math("MULTIPLY", dirt, 0.7), colour, (0.055, 0.048, 0.040))
    rough = p.mix(dirt, p.between(drops, 0.35, 0.65, 0.16, 0.42), 0.62)
    return p.finish(Base_Color=colour, Roughness=rough, Normal=p.relief(drops, 0.003, 0.35, p.relief(cut.outputs[0], 0.0012, 0.25)))


def flawed(k: int, name: str, p: np.ndarray) -> np.ndarray | None:
    """The shape of a part on black car `k`, in mm. Every car carries one mistake, large enough to be seen in two seconds."""
    p = p.copy()
    x, y, z = p.T
    if name == "halo" and k == 3:
        return None
    if k == 7 and name == "nose":  # too long
        p[:, 0] = np.where(x < -8, -8 + (x + 8) * 1.45, x)
    if k == 6 and name == "body":  # square boxes at its sides
        side = np.clip((np.abs(y) - 11) / 6, 0, 1) * np.clip((x - 20) / 12, 0, 1) * np.clip((122 - x) / 10, 0, 1)
        p[:, 1] = y * (1 + 0.16 * side)
        p[:, 2] = z + (24 - z) * 0.75 * side * (z > 6)
    if k == 5 and name == "rearwing":  # half of it is gone, torn
        p = np.where((y > 2.5 + 1.3 * np.sin(1.9 * x))[:, None], np.nan, p)
    if k == 4 and name == "nose":  # flat
        p[:, 2] = 5.2 + (z - 5.2) * 0.45
    if k == 2 and name == "rearwing":  # too high
        p[:, 2] = np.where(z > 44, z + 9, z + 9 * np.clip((z - 38.7) / 5.3, 0, 1))
    if k == 1 and name == "body":  # a thick tail
        fat = np.clip((x - 62) / 40, 0, 1)
        p[:, 1] = y * (1 + 0.42 * fat)
        p[:, 2] = z + (z - 20) * 0.20 * fat * (z > 20)
    return p


def black_tyre():
    """The rubber of the others: the same, but a thing of its own, so that the mask of our car (`take.mark_gold`) is ours alone."""
    found = bpy.data.materials.get("other tyre")
    if not found:
        found = bpy.data.objects["wheel_front_left"].data.materials[0].copy()
        found.name = "other tyre"
    return found


def black_car(k: int, file: str, look, steel) -> dict:
    """Names of its things: those that lean with the body, and the four wheels."""
    data, made = np.load(file), {"body": [], "wheels": []}
    for name in ("body", "nose", "rearwing", "halo", "wheel_front_left", "wheel_front_right", "wheel_rear_left", "wheel_rear_right"):
        p = flawed(k, name, data[f"{name}/p"])
        if p is None:
            continue
        t = data[f"{name}/t"]
        t = t[~np.isnan(p[t]).any((1, 2))]
        mesh = bpy.data.meshes.new(f"black{k} {name}")
        mesh.vertices.add(len(p))
        mesh.vertices.foreach_set("co", (np.nan_to_num(p) * SCALE).astype(np.float32).ravel())
        mesh.loops.add(t.size)
        mesh.loops.foreach_set("vertex_index", t.astype(np.int32).ravel())
        mesh.polygons.add(len(t))
        mesh.polygons.foreach_set("loop_start", np.arange(0, t.size, 3, dtype=np.int32))
        mesh.update(calc_edges=True)
        mesh.shade_smooth()
        mesh.set_sharp_from_angle(angle=0.6)
        mesh.materials.append(black_tyre() if name.startswith("wheel") else look)
        o = bpy.data.objects.new(f"black{k} {name}", mesh)
        bpy.context.scene.collection.objects.link(o)
        made["wheels" if name.startswith("wheel") else "body"].append(o.name)
    lamp_ = tail_light(k)
    made["body"].append(lamp_)
    return made


def tail_light(k: int) -> str:
    """One red point, as the rules ask for in rain. Each blinks in its own time."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=2.6 * SCALE, location=(Vector((157.5, 0, 33)) * SCALE))
    o = bpy.context.object
    o.name = f"black{k} light"
    o.data.materials.append(plain(f"rain light {k}", (1.0, 0.015, 0.008), 0.4, glow=0.0))
    return o.name


def blinks(k: int, f: float, shot: str) -> float:
    seconds = float(drive3.when(shot, f)) + 0.137 * k
    return 1.0 if (seconds * 2.0 + 0.31 * k) % 1 < 0.62 else 0.10


# --- what the lens sees --------------------------------------------------------------------------------


def tremble(seconds: float, seed: int, much: float) -> Vector:
    """A bracket on a racing car: noise in gusts, never a wave. What is faster than the shutter only makes soup, so it stays small. After NVIDIA's `tremble.py`."""
    gust = 0.55 + 0.45 * float(drive3.hum(seconds, 400 + seed, 1.3))
    return Vector([much * gust * (0.30 * float(drive3.hum(seconds, 405 + seed + k, 6)) + 0.05 * float(drive3.hum(seconds, 410 + seed + k, 23))) for k in range(3)])


BOLTED = {  # eye and aim in mm of the car, lens, opening, how much the bracket shakes (mm at the aim, 400 mm away)
    "race_b": ((16, 0, 47), (-420, 0, 15), 13, 5.6, 7.0),
    "race_c": ((62, 50, 11.5), (-110, 20, 13), 17, 8.0, 3.0),
    "race_e": ((66, -41.5, 16), (-60, -40, 11), 21, 5.6, 2.6),
    "race_f": ((38.6, 0.5, 53.6), (-190, 0, 16), 19, 22.0, 5.0),
    "race_i": ((158, 0, 58), (620, 0, 26), 18, 5.6, 7.0),
}


def eye(shot: str, f: float):
    if shot == "dive":
        import dive

        return dive.eye(f)
    here, second = spot(shot), float(drive3.when(shot, f))
    if shot in BOLTED:
        at, aim, lens, stop, loose = BOLTED[shot]
        way = stand(shot, 0, f)
        strong = min(1.0, drive3.state(shot, 0, f)["v"] / 80) ** 1.5
        where, look = way @ (Vector(at) * SCALE), way @ ((Vector(aim) + tremble(second, len(shot), loose * strong)) * SCALE)
        sharp = way @ (Vector((-40, -45, 14) if shot == "race_e" else aim) * SCALE)
        return where / SCALE, look / SCALE, lens, stop, sharp / SCALE
    if shot == "race_k":  # the eye of the last picture of the tunnel, over the halo: same height, same lens, other world
        import tunnel

        at, aim, lens, *_ = tunnel.eye("tunnel", tunnel.SHOUT)
        way = stand(shot, 0, f)
        aim = Vector(aim) + tremble(second, 8, 5.0) * min(1.0, second * 3)
        return way @ (Vector(at) * SCALE) / SCALE, way @ (aim * SCALE) / SCALE, lens, 11.0, way @ (Vector((-300, 0, 30)) * SCALE) / SCALE
    if shot == "race_m":  # the long lens at Stowe stands where the road would go on if it did not turn
        s = 3925.0
        at, way, _ = land.track(np.array(s))
        home = here.place((*(at[:2] + way * 80 + np.array((way[1], -way[0])) * 4.5), at[2] + 1.25))
        late = f - 0.7
        car_ = stand(shot, 0, late) @ Vector((0.2, 0.0, 0.40))
        far = (car_ - home).length
        # Its width in the picture is what the hand on the zoom keeps in mind: a ghost, then nearly half of it, and let go in the bend
        share = 0.085 + 0.36 * float(drive3.blend(f, 0, 44)) - 0.16 * float(drive3.blend(f, 44, 62))
        lens = min(900.0, share * 36 * far / 1.9)
        sway = far * 0.0011 * Vector([float(drive3.hum(second, 490 + k, 1.3)) for k in range(3)])
        return home / SCALE, (car_ + sway + Vector((0, 0, 0.12 * far / 60))) / SCALE, lens, 5.6, car_ / SCALE
    if shot == "race_n":  # somebody stands at the edge and swings round with us: first the nose, then the flank, then the red lamp
        s = drive3.state(shot, 0, 13.5)["s"]
        at, way, wide = land.track(np.array(s))
        right = np.array((way[1], -way[0]))
        home = here.place((*(at[:2] + right * (wide[0] - 1.2)), at[2] + 0.75))
        late = f - 0.8 * math.sin(math.pi * min(1.0, f / 29))  # the hand is a little late where it goes fastest
        car_ = stand(shot, 0, late) @ Vector((0.2, 0, 0.50))
        return home / SCALE, car_ / SCALE, 33, 5.6, car_ / SCALE
    if shot == "race_q":  # inside the bend, on the grass, as high as their wings: it turns with them, and the third comes nearer and nearer
        s = 5652.0
        at, way, wide = land.track(np.array(s))
        home = here.place((*(at[:2] + np.array((way[1], -way[0])) * (wide[0] + 13.0)), at[2] + 1.35))
        late = f - 1.6 * math.sin(math.pi * min(1.0, f / 81))
        pair = (stand(shot, 2, late) @ Vector((1.3, 0, 0.45)) + stand(shot, 5, late) @ Vector((1.3, 0, 0.45))) / 2
        gold = stand(shot, 0, late) @ Vector((1.3, 0, 0.45))
        ours = 0.30 + 0.45 * float(drive3.blend(f, 24, 70))
        car_ = pair.lerp(gold, ours)
        far, size = (car_ - home).length, 10.5 - 3.4 * float(drive3.blend(f, 10, 64))
        lens = max(26.0, 0.47 * 36 * far / size)
        sway = far * 0.0016 * Vector([float(drive3.hum(second, 520 + k, 1.5)) for k in range(3)])
        return home / SCALE, (car_ + sway + Vector((0, 0, 0.25))) / SCALE, lens, 5.6, gold / SCALE
    if shot == "race_r":  # from high on the other side of the fence, a fast swing with them, and they come out of the bend: we are first
        s = 5842.0
        at, way, wide = land.track(np.array(s))
        home = here.place((*(at[:2] + np.array((way[1], -way[0])) * (wide[0] + 27.0)), at[2] + 8.5))
        late = f - 1.4 * (1 - float(drive3.blend(f, 0, 50)))
        gold = stand(shot, 0, late) @ Vector((1.3, 0, 0.45))
        pair = stand(shot, 2, late) @ Vector((1.3, 0, 0.45))
        car_ = gold.lerp(pair, 0.40 - 0.22 * float(drive3.blend(f, 20, 60)))
        far = (car_ - home).length
        lens = max(30.0, 0.34 * 36 * far / 6.6)
        sway = far * 0.0014 * Vector([float(drive3.hum(second, 530 + k, 1.6)) for k in range(3)])
        return home / SCALE, (car_ + sway) / SCALE, lens, 5.6, gold / SCALE
    if shot == "race_s":  # low behind the two, they drive into the storm: two thirds of the picture are sky
        calm = stand(shot, 0, f, leaning=False)
        drift = Vector([float(drive3.hum(second, 540 + k, 0.7)) for k in range(3)])
        near = 300 - 14 * float(drive3.blend(f, 0, 72))
        where = calm @ ((Vector((near, -50, 15)) + 3 * drift) * SCALE)
        look = calm @ ((Vector((near - 1000, -50, 15 + 334)) + 9 * drift + tremble(second, 6, 3.0)) * SCALE)
        return where / SCALE, look / SCALE, 15, 8.0, (calm @ (Vector((60, -50, 18)) * SCALE)) / SCALE
    if shot == "race_0":  # where the lens of `tunnel.py` stands, to the millimetre: the same car in the same place of the picture
        import tunnel

        where, look, lens, stop, sharp = tunnel.eye("rage", f + 40)
        way = stand(shot, 0, f, leaning=False)
        return *(way @ (Vector(p) * SCALE) / SCALE for p in (where, look)), lens, stop, way @ (Vector(sharp) * SCALE) / SCALE
    if shot == "race_a":  # on the ground behind it, and it goes
        way = stand(shot, 0, 0, leaning=False)
        where = way @ (Vector((196, -25, 7)) * SCALE)
        car_ = stand(shot, 0, f) @ (Vector((60, 0, 20)) * SCALE)
        ahead = way @ (Vector((-200, 0, 22)) * SCALE)
        look = ahead.lerp(car_, 0.35) + 0.02 * tremble(second, 3, 1.0)
        return where / SCALE, look / SCALE, 16, 5.6, car_ / SCALE
    if shot == "race_d":  # a helicopter: far away, a long lens, it sways
        late = f - 3
        car_ = stand(shot, 0, late) @ Vector((-9.5, 0, 0.3))
        post, _, _ = land.track(np.array(3790.0))
        home = here.place((post[0] + 150, post[1] - 40, post[2] + 78))
        sway = 1.2 * Vector([float(drive3.hum(second, 430 + k, 0.22)) for k in range(3)])
        look = car_ + 0.55 * Vector([float(drive3.hum(second, 440 + k, 0.8)) for k in range(3)])
        return (home + sway) / SCALE, look / SCALE, 290, 5.6, look / SCALE
    if shot == "race_g":  # a second car beside it, close over the ground
        drift = Vector([float(drive3.hum(second, 450 + k, 0.7)) for k in range(3)])
        calm = stand(shot, 0, f, leaning=False)
        where = calm @ ((Vector((-118 + 0.5 * f, 128, 11)) + 4 * drift) * SCALE)
        look = calm @ ((Vector((34 + 0.3 * f, -12, 19)) + 2.5 * drift + tremble(second, 5, 1.5)) * SCALE)
        return where / SCALE, look / SCALE, 24, 5.6, (calm @ (Vector((20, 0, 20)) * SCALE)) / SCALE
    if shot == "race_h":  # somebody with a long lens behind the fence, who is late
        post, way, _ = land.track(np.array(4905.0))
        home = here.place((post[0] + way[0] * 176 + way[1] * -16, post[1] + way[1] * 176 + way[0] * 16, post[2] + 6.5))
        late = f - 5 * (1 - 0.6 * min(1.0, f / 25))
        car_ = stand(shot, 0, late) @ Vector((0.6, 0.3, 0.55))
        look = car_ + 0.16 * Vector([float(drive3.hum(second, 460 + k, 1.9)) for k in range(3)])
        sharp = stand(shot, 0, min(f, 16) if f < 16 else f) @ Vector((0, 0, 0.5))
        return home / SCALE, look / SCALE, 230, 4.0, sharp / SCALE
    calm = stand(shot, 0, f - 1.0, leaning=False)  # race_j: behind it, into the sun
    drift = Vector([float(drive3.hum(second, 470 + k, 0.6)) for k in range(3)])
    where = calm @ ((Vector((330, 24, 15)) + 5 * drift) * SCALE)
    look = calm @ ((Vector((-60, -10, 24)) + 3 * drift) * SCALE)
    return where / SCALE, look / SCALE, 42, 5.6, (calm @ (Vector((100, 0, 25)) * SCALE)) / SCALE


PARTS: dict = {}


def moves(shot: str, f: float) -> dict:
    """Every thing that moves, at a picture of the shot."""
    out = {}
    for k in drive3.cars(shot):
        c, leaning, flat = drive3.state(shot, k, f), stand(shot, k, f), stand(shot, k, f, leaning=False)
        for name in PARTS[k]["body"]:
            out[name] = leaning
        for name in PARTS[k]["wheels"]:
            out[name] = wheel(name, c, flat)
    return out


# --- what stands beside the road, and the water ----------------------------------------------------------


def club(s0: float, s1: float, out: float, deep=15.0, side=-1) -> np.ndarray:
    """The outline of a stand beside the track between two places, `out` metres from its edge."""
    (a, _, wide), (b, _, _) = land.track(np.array(s0)), land.track(np.array(s1))
    along = (b - a)[:2] / np.hypot(*(b - a)[:2])
    right = np.array((along[1], -along[0])) * side
    bulge = max(0.0, max(float((land.track(np.array(s))[0][:2] - a[:2]) @ right) for s in np.linspace(s0, s1, 9)))  # the track bends towards it
    first = bulge + wide[0 if side > 0 else 1] + out
    return np.array([a[:2] + right * first, b[:2] + right * first, b[:2] + right * (first + deep), a[:2] + right * (first + deep)])


def mast(here: land.Spot, lens: Vector) -> None:
    """A lattice mast just before the lens: the fast swing passes it once, out of focus. That is what makes such a picture real."""
    middle = stand("race_r", 0, 30).translation
    way = (middle - lens).normalized()
    foot = lens + way * 9.0
    steel, rows, faces = plain("mast", (0.33, 0.34, 0.35), 0.45), [], []

    def bar(a, b, r=0.03):
        a, b = Vector(a), Vector(b)
        up = (b - a).normalized()
        one = up.cross(Vector((0.3, 0.9, 0.2))).normalized() * r
        two, first = up.cross(one), len(rows)
        rows.extend(tuple(p + one * x + two * y) for p in (a, b) for x, y in ((1, 1), (-1, 1), (-1, -1), (1, -1)))
        faces.extend((first + j, first + (j + 1) % 4, first + 4 + (j + 1) % 4, first + 4 + j) for j in range(4))

    w, low, high = 0.30, foot.z - 9.0, foot.z + 8.0
    legs = [(foot.x + x * w, foot.y + y * w) for x, y in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    for j, (x, y) in enumerate(legs):
        bar((x, y, low), (x, y, high), 0.045)
        u, v = legs[(j + 1) % 4]
        for i, z in enumerate(np.arange(low, high, 0.6)):
            bar((x, y, z) if i % 2 else (u, v, z), (u, v, z + 0.6) if i % 2 else (x, y, z + 0.6), 0.022)
    o = bpy.data.objects.new("mast", bpy.data.meshes.new("mast"))
    o.data.from_pydata(rows, [], faces)
    o.data.materials.append(steel)
    bpy.context.scene.collection.objects.link(o)


def rails(here: land.Spot, s0: float, s1: float, sides=(-1, 1)) -> None:
    """Three steel beams on posts, farther out where cars slide. Behind them a fence of wire with its own posts."""
    steel, dark = land.worn("rail", (0.30, 0.30, 0.31)), plain("rail post", (0.05, 0.05, 0.05), 0.6)
    _, bend = land.bends()
    s = np.arange(s0, s1, 2.0)
    at, way, wide = land.track(s)
    right = np.stack([way[:, 1], -way[:, 0]], -1)
    k = (s / land.STEP).astype(int) % len(bend)
    for side in sides:
        out = np.clip(-side * bend[k] * 2400, 0, 20)
        out = np.convolve(np.pad(out, 30, "edge"), np.hanning(61) / np.hanning(61).sum(), "valid") + 7.5
        d = (wide[:, 0] if side > 0 else wide[:, 1]) + out
        foot = at[:, :2] + right * (side * d)[:, None]
        ground = land.height(foot[:, 0], foot[:, 1])
        rows, faces = [], []
        for low in (0.22, 0.54, 0.86):
            for u, z in ((0.0, 0), (-0.07, 0.07), (0.0, 0.15), (-0.07, 0.23), (0.0, 0.30)):
                rows.append(np.c_[foot + right * (side * u), ground + low + z])
            first = (len(rows) - 5) * len(s)
            for j in range(4):
                i = np.arange(len(s) - 1)
                faces.append(np.stack([first + j * len(s) + i, first + j * len(s) + i + 1, first + (j + 1) * len(s) + i + 1, first + (j + 1) * len(s) + i], -1))
        land.solid("rail", np.concatenate(rows), np.concatenate(faces), steel, here)
        posts, quads = [], []
        pick = np.random.default_rng((abs(int(s0)), side + 1))
        for q in range(0, len(s), 2):
            lean = pick.normal(0, 0.02, 2)
            x, y = foot[q] + right[q] * side * 0.12
            first = len(posts)
            posts += [(x + a, y + b, ground[q] + z) for z in (0, 1.25) for a, b in ((0.05, 0.05), (-0.05, 0.05), (-0.05, -0.05), (0.05, -0.05))]
            quads += [(first + j, first + (j + 1) % 4, first + 4 + (j + 1) % 4, first + 4 + j) for j in range(4)]
            if q % 4 == 0:  # the tall posts of the fence, bent to the track at their top
                x, y = foot[q] + right[q] * side * 1.3
                first = len(posts)
                for z, lean_in in ((0, 0), (2.9, 0.0), (3.7, -0.7)):
                    u, w = (x, y) + right[q] * side * lean_in + lean * z
                    posts += [(u + a, w + b, ground[q] + z) for a, b in ((0.04, 0.04), (-0.04, 0.04), (-0.04, -0.04), (0.04, -0.04))]
                quads += [(first + 4 * r + j, first + 4 * r + (j + 1) % 4, first + 4 * r + 4 + (j + 1) % 4, first + 4 * r + 4 + j) for r in (0, 1) for j in range(4)]
        land.solid("posts", np.array(posts), quads, dark, here)
        wire(here, foot + right * (side * 1.3), ground)


def wire(here: land.Spot, foot: np.ndarray, ground: np.ndarray) -> None:
    """The net of a fence as a thin sheet that is mostly holes."""
    look = bpy.data.materials.get("wire")
    if not look:
        p = metal.Paint("wire")
        look = p.mat
        uv = p.node("Attribute", attribute_name="net").outputs["Vector"]
        u, v, _ = p.node("SeparateXYZ", uv).outputs
        near = 0.0
        for a, step in ((u, 0.10), (v, 0.10)):
            cell = p.math("ABSOLUTE", p.math("SUBTRACT", p.math("FRACT", p.math("DIVIDE", a, step)), 0.5))
            near = p.math("MAXIMUM", near, p.math("GREATER_THAN", cell, 0.47))
        p.finish(Base_Color=(0.16, 0.16, 0.165), Roughness=0.5, Metallic=0.6, Alpha=near)
    n = len(foot)
    way = np.r_[0, np.cumsum(np.hypot(*np.diff(foot, axis=0).T))]
    rows = np.concatenate([np.c_[foot, ground + z] for z in (0.9, 2.9)])
    net = np.concatenate([np.c_[way, np.full(n, z), np.zeros(n)] for z in (0.9, 2.9)])
    i = np.arange(n - 1)
    o = land.solid("wire", rows, np.stack([i, i + 1, n + i + 1, n + i], -1), look, here, net=net)
    o.visible_shadow = False


def drop_look(white: float, boost: float):
    """A drop far smaller than a pixel: some glass, some white. Against the sun it throws light forwards (RallyBench)."""
    p = metal.Paint("water drops")
    tree = p.mat.node_tree
    glass_, clear = p.nodes.new("ShaderNodeBsdfGlass"), p.nodes.new("ShaderNodeBsdfTransparent")
    glass_.inputs["IOR"].default_value, glass_.inputs["Roughness"].default_value = 1.33, 0.0
    through, back = p.nodes.new("ShaderNodeBsdfTranslucent"), p.nodes.new("ShaderNodeBsdfDiffuse")
    for n in (through, back):
        n.inputs[0].default_value = (0.93 * boost, 0.93 * boost, 0.92 * boost, 1)
    ray = p.nodes.new("ShaderNodeLightPath")

    def mix(share, a, b):
        m = p.nodes.new("ShaderNodeMixShader")
        p.feed(m.inputs[0], share)
        tree.links.new(a.outputs[0], m.inputs[1])
        tree.links.new(b.outputs[0], m.inputs[2])
        return m

    body = mix(white, glass_, mix(0.4, through, back))
    last = mix(p.math("MAXIMUM", ray.outputs["Is Shadow Ray"], ray.outputs["Is Diffuse Ray"]), body, clear)
    tree.links.new(last.outputs[0], p.nodes["Material Output"].inputs[0])
    tree.nodes.remove(p.body)
    return p.mat


RAIN = {"race_q": 0.7, "race_r": 0.7, "race_s": 0.9, "dive": 0.55, "race_j": 0.35, "race_h": 0.8, "race_f": 0.7, "race_k": 0.9}  # how hard it falls; a driver said of the film: half of it
NEAR = {"race_e": 0.9, "race_c": 0.9, "race_f": 0.5, "race_b": 0.4}  # no drop nearer to the lens than this, in metres: it would be a grey stripe


def water(shot: str, f: float) -> None:
    here = spot(shot)
    home, lens = tuple(here.at), np.array(Vector(eye(shot, f)[0]) * SCALE)
    turn = np.array(here.turn.to_3x3())
    drops, mist = [], []
    for k in drive3.cars(shot):
        if shot in ("race_a", "race_b") and k > 5:
            continue
        (p, u, r), (q, w, age) = spray3.water(shot, k, f, home, thin=1.0 if k == 0 or shot not in ("race_a", "race_b") else 0.35)
        if k == 0 and len(p):  # what the front wheel throws would hide our rear wheel: there only every seventh drop stays
            c = drive3.state(shot, 0, f)
            ahead = np.array((math.sin(c["yaw"]), math.cos(c["yaw"])))
            rel = p[:, :2] - (np.array((c["x"], c["y"])) - np.asarray(home)[:2])
            back, out = 1.3475 - rel @ ahead, rel @ np.array((ahead[1], -ahead[0]))
            before = (back > 1.1) & (back < 4.2) & (np.abs(out) > 0.55) & (np.abs(out) < 4.0)
            stays = ~before | (np.random.default_rng(6).random(len(p)) < 0.012)
            p, u, r = p[stays], u[stays], r[stays]
        drops.append((p @ turn.T, u @ turn.T, r))
        size = 0.16 + 0.42 * np.sqrt(age)
        if k == 0 and len(q):  # its own mist stays behind it: nothing hangs before the flank that the lens looks at
            c = drive3.state(shot, 0, f)
            ahead = np.array((math.sin(c["yaw"]), math.cos(c["yaw"])))
            back = 1.3475 - (q[:, :2] - (np.array((c["x"], c["y"])) - np.asarray(home)[:2])) @ ahead
            w = w * np.clip((back - 3.9) / 2.5, 0.06, 1)
        if shot == "race_i" and k == 0:  # we look through our own spray: whom we left behind must be seen in it
            w, r = w * 0.10, r * 0.6
        mist.append(np.c_[q @ turn.T, size, w])
    p, u, r = (np.concatenate(v) for v in zip(*drops, strict=True))
    ahead = np.array((Vector(eye(shot, f)[1]) * SCALE - Vector(lens)).normalized())
    way = p - lens
    deep = way @ ahead
    seen = (deep > NEAR.get(shot, 0.35)) & (deep < 140) & (np.abs(np.linalg.norm(way, axis=1)) < deep * 2.2) & (p[:, 2] > -0.5)
    p, u, r = p[seen], u[seen], r[seen]
    if len(p) > 260000:  # the rest would only cost time
        keep = np.random.default_rng(1).permutation(len(p))[:260000]
        r = r * math.sqrt(len(p) / 260000)
        p, u, r = p[keep], u[keep], r[keep]
    if len(p):
        cloud = bpy.data.pointclouds.new("spray")
        cloud.resize(len(p))
        slow = float(np.gradient(drive3.when(shot, np.array([f - 0.1, f, f + 0.1])))[1] / 0.1 * 24)
        for name, kind, key, value in (("position", "FLOAT_VECTOR", "vector", p), ("radius", "FLOAT", "value", r * (1.5 if slow >= 0.1 else 1.15)), ("velocity", "FLOAT_VECTOR", "vector", u * slow)):
            (cloud.attributes.get(name) or cloud.attributes.new(name, kind, "POINT")).data.foreach_set(key, np.asarray(value, np.float32).ravel())
        if slow < 0.1:  # time stands: now each is a lens of water, and no longer a bright streak
            kit.drops((0, 0, 0), 0, (0, 0, 0))
            cloud.materials.append(bpy.data.materials["drop"])
        else:
            cloud.materials.append(drop_look(0.72, 2.2))
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("spray", cloud))
    mist = np.concatenate(mist).astype(np.float32)
    if shot == "dive":  # from far away their water is a low veil and no ball of cotton
        mist[:, 4] *= 0.02 + 0.98 * float(drive3.blend(f, 142, 200))
        mist = mist[mist[:, 2] < 0.9 + 2.2 * float(drive3.blend(f, 142, 200))]
    take.BESIDE["mist"] = mist


def winged(f: float) -> None:
    """For a second the shadow of our car has wings. They stand over it in the sun and no lens can see them."""
    grown = float(drive3.blend(f, 36, 44) * (1 - drive3.blend(f, 56, 64)))
    if grown <= 0:
        return
    rows, faces = [], []
    for side in (-1, 1):
        for k in range(7):
            a = math.radians(74 - 13 * k)
            long, first = (70 - 5 * k) * grown, len(rows)
            for u in np.linspace(0, 1, 8):
                wide = 4.6 * math.sin(math.pi * min(1, 0.12 + 0.88 * u)) ** 0.7
                y, z = 9 + 2.2 * k + math.cos(a) * long * u + 9 * u * u, 30 - 1.4 * k + math.sin(a) * long * u
                rows += [(66 + 0.3 * k, side * (y - wide * math.sin(a)), z + wide * math.cos(a)), (66 + 0.3 * k, side * (y + wide * math.sin(a)), z - wide * math.cos(a))]
            faces += [(first + 2 * j, first + 2 * j + 1, first + 2 * j + 3, first + 2 * j + 2) for j in range(7)]
    o = take.mesh("wings of the shadow", rows, faces, plain("unseen", (0, 0, 0), 1.0))
    o.visible_camera = o.visible_glossy = o.visible_diffuse = False
    PARTS[0]["body"].append(o.name)


HEAD = (43.0, 0.0, 30.5)  # seen from outside: sunk into the seat, so that eyes and crown look over the rim and nothing floats
COCKPIT = ("race_q", "race_r", "race_s", "race_g", "race_h", "race_m", "race_n", "dive")
HOLE = (39.0, 15.5, 6.6, 15.0)  # of the seat in our gold: middle, half length, half width, how deep its floor lies
EYES = (40.0, 0.0, 53.0)  # of the one who drives, in mm of the car


def seated(what: str, at=EYES) -> list[str]:
    """NVIDIA's driver (`driver_bake.py`) in our car: `pilot` is what he sees of himself, `helmet` what others see of him.

    His gloves are sewn black with gold seams (`driver_build.py`), as the hand at the desk has them. Gives the names of the things.
    """
    file = Path(sys.argv[1]).resolve().parent / "driver.blend"
    if not file.exists():
        return []
    with bpy.data.libraries.load(str(file)) as (_, here):
        here.collections = [what]
    place, names = Matrix.Translation(Vector(at) * SCALE) @ Matrix.Rotation(math.pi, 4, "Z"), []
    for o in list(here.collections[0].objects):
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world = place
        names.append(o.name)
    return names


def cockpit() -> list[str]:
    """A seat where the model of the car is solid: the gold is opened along a rim, in it a dark tub, a padded edge, a headrest."""
    middle, long, wide, floor = HOLE
    for name in ("body",):
        look = bpy.data.objects[name].data.materials[0].copy()
        bpy.data.objects[name].data.materials[0] = look
        tree = look.node_tree
        out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
        p = metal.Paint.__new__(metal.Paint)
        p.mat, p.nodes = look, tree.nodes
        x, y, z = p.node("SeparateXYZ", p.nodes.new("ShaderNodeTexCoord").outputs["Object"]).outputs
        a = p.math("POWER", p.math("ABSOLUTE", p.math("DIVIDE", p.math("SUBTRACT", x, (middle - kit.MIDDLE) * SCALE if bpy.data.objects[name].get("home_shifted") else middle * SCALE), long * SCALE)), 2.6)
        b = p.math("POWER", p.math("ABSOLUTE", p.math("DIVIDE", y, wide * SCALE)), 2.6)
        open_ = p.math("MULTIPLY", p.math("LESS_THAN", p.math("ADD", a, b), 1.0), p.math("GREATER_THAN", z, 17 * SCALE))
        both, clear = tree.nodes.new("ShaderNodeMixShader"), tree.nodes.new("ShaderNodeBsdfTransparent")
        old = out.inputs["Surface"].links[0].from_socket
        p.feed(both.inputs[0], open_)
        tree.links.new(old, both.inputs[1])
        tree.links.new(clear.outputs[0], both.inputs[2])
        tree.links.new(both.outputs[0], out.inputs["Surface"])
    n, rows, faces, kinds = 64, [], [], []
    ring = lambda grow, z: [(middle + (long + grow) * math.copysign(abs(math.cos(t)) ** (2 / 2.6), math.cos(t)), (wide + grow) * math.copysign(abs(math.sin(t)) ** (2 / 2.6), math.sin(t)), z + 1.6 * ((long * math.cos(t)) / long) ** 2) for t in np.linspace(0, math.tau, n, endpoint=False)]  # noqa: E731
    top = 24.2
    for grow, z, kind in ((0.9, top - 0.9, 0), (1.1, top + 0.3, 0), (0.7, top + 1.0, 0), (0.0, top + 1.05, 0), (-0.6, top + 0.5, 0), (-0.8, top - 0.6, 0), (-0.9, top - 3, 1), (-1.6, floor + 1, 1), (-4.5, floor, 1)):
        rows += ring(grow, z)
        kinds.append(kind)
    rings = len(kinds)
    for j in range(rings - 1):
        faces += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
    faces.append(tuple((rings - 1) * n + i for i in range(n)))
    leather = metal.Paint("cockpit edge")
    grain = leather.noise(0.006, detail=4)
    edge = leather.finish(Base_Color=(0.012, 0.012, 0.013), Roughness=leather.between(grain, 0.3, 0.7, 0.34, 0.55), Normal=leather.relief(grain, 0.0015, 0.5))
    tub = take.mesh("cockpit", rows, faces, edge)
    tub.data.materials.append(plain("tub", (0.010, 0.010, 0.011), 0.7))
    tub.data.polygons.foreach_set("material_index", [0 if k < n * 5 else 1 for k in range(len(faces))])
    tub.data.shade_smooth()
    rest, lid = [], []
    for j, (x, w, h) in enumerate(((52.5, 4.6, 25.0), (52.9, 5.0, 30.0), (54.0, 4.6, 33.2), (56.5, 3.6, 33.8), (60.5, 2.4, 31.0))):
        rest += [(x, w * math.copysign(abs(math.sin(t)) ** 0.7, math.sin(t)), 22 + (h - 22) * (0.5 + 0.5 * math.cos(t)) ** 0.5) for t in np.linspace(0, math.tau, 24, endpoint=False)]
        if j:
            lid += [((j - 1) * 24 + i, (j - 1) * 24 + (i + 1) % 24, j * 24 + (i + 1) % 24, j * 24 + i) for i in range(24)]
    lid += [tuple(range(24)), tuple(range(96, 120))]
    head = take.mesh("headrest", rest, lid, edge)
    head.data.shade_smooth()
    return [tub.name, head.name]


def brakes(shot: str, f: float) -> None:
    """When they brake, the gap between cover and rubber glows, and the road under it. How hot comes from the drive itself: what
    was braked away in the last second, and it cools slowly. Dim on purpose: brighter, it reads as a strip of light on the wheel."""
    r = drive3.run(shot, 0)
    now = float(drive3.when(shot, f))
    past = (r["t"] < now) & (r["t"] > now - 2.0)
    hot = float(np.clip((np.clip(-r["ax"][past], 0, None) * np.exp((r["t"][past] - now) / 0.9)).sum() / 240 / 14, 0, 1))
    if hot < 0.03:
        return
    for where, axle, share in (("front", 0.0, 1.0), ("rear", 121.0, 0.55)):  # the front does most of the work
        for side, word in ((-1, "left"), (1, "right")):
            n, rows, faces = 72, [], []
            for face in (33.10, 18.5 if where == "front" else 14.6):
                first = len(rows)
                for rad in ((9.32, 9.62) if face > 30 else (8.1, 8.9)):
                    rows += [(axle + rad * math.cos(t), side * face, 14.15 + rad * math.sin(t)) for t in np.linspace(0, math.tau, n, endpoint=False)]
                faces += [(first + i, first + (i + 1) % n, first + n + (i + 1) % n, first + n + i) for i in range(n)]
            p = metal.Paint(f"brake {where} {word}")
            cloud = p.between(p.noise(0.055, detail=6), 0.38, 0.66, 0.06, 1.0)
            warm = hot * share
            look = p.finish(Base_Color=(0.02, 0.01, 0.01), Emission_Color=(1.0, 0.11 + 0.13 * warm, 0.010 + 0.02 * warm), Emission_Strength=p.math("MULTIPLY", cloud, 0.28 * warm**1.5))
            o = take.mesh(f"wheel_{where}_{word} brake", rows, faces, look)
            PARTS[0]["wheels"].append(o.name)


def build(shot: str, f: float) -> None:
    here = spot(shot)
    PARTS.clear()
    ours = [o.name for o in kit.group("car").objects]
    PARTS[0] = {"body": [n for n in ours if not n.startswith("wheel")], "wheels": [n for n in ours if n.startswith("wheel")]}
    look = primer()
    for k in drive3.cars(shot)[1:]:
        PARTS[k] = black_car(k, sys.argv[1], look, None)
        on = blinks(k, f, shot)
        bpy.data.materials[f"rain light {k}"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 70 * on
    c = drive3.state(shot, 0, f)
    sun = dusk.sky(shot, here, 40 + f / 24, mirrored=True)
    land.ground(here)
    if shot == "dive":
        land.LINE[0], land.SHINE[0] = 0.0, 0.45 + 0.55 * float(drive3.blend(f, 80, 136))
    s0, s1 = (c["s"] - 260, c["s"] + 420) if shot != "race_i" else (c["s"] - 420, c["s"] + 120)
    long = drive3.state(shot, 0, cut.V3[shot][1])["s"], drive3.state(shot, 0, 0)["s"]
    near = (min(long) - 25, max(long) + 75) if shot != "race_i" else (min(long) - 75, max(long) + 10)
    if shot in ("dive", "race_k"):
        s0, s1, near = (3760, 4640, (4130.0, 4500.0)) if shot == "dive" else (4330, 4900, (4395.0, 4560.0))
    land.road(here, min(s0, near[0] - 2), max(s1, near[1] + 2), 1.0, near, shot)
    land.LINE[0], land.SHINE[0] = 0.0, 1.0
    land.kerbs(here, 0.62 if shot == "race_c" else 1.0)
    land.CLOSE[:] = [here.back(Vector(eye(shot, f)[0]) * SCALE)[:2], 60.0]  # all of it is streaks
    land.EMPTY.clear()
    if shot == "dive":
        import dive

        land.CLOSE[1] = 90.0
        land.ROOF[:] = [dive.long_roof()]
        land.EMPTY[:] = dive.low_way(here)
        dusk.lights_come_on(120, here, 3.2, here.back(Vector(eye(shot, f)[0]) * SCALE), 420.0)
        dive.hang(f)
        if f < 190:
            land.parked(here)
            import country

            country.farms(here)
            country.camps(here)
    if shot == "race_h":
        a, b = (here.back(Vector(v) * SCALE)[:2] for v in eye(shot, f)[:2])
        land.EMPTY[:] = [(*(a + (b - a) * u), 34) for u in np.linspace(0, 1, 8)]
    if shot in ("race_q", "race_r"):  # the stand of Club, which the map has forgotten, and a free view for both lenses
        land.MORE[:] = [club(5600.0, 5690.0, 27.0), club(5735.0, 5800.0, 24.0)]
        a = here.back(Vector(eye(shot, f)[0]) * SCALE)[:2]
        for g in np.linspace(0, cut.V3[shot][1], 7):
            b = here.back(stand(shot, 0, g).translation)[:2]
            land.EMPTY += [(*(a + (b - a) * u), 7 + 15 * (1 - u)) for u in np.linspace(0, 0.9, 7)]
    if shot == "race_g":  # never an empty horizon: people sit on the other side
        land.MORE[:] = [club(4500.0, 4610.0, 24.0), club(4650.0, 4770.0, 24.0)]
    land.NOW[0] = 40 + f / 24
    land.houses(here)
    lens_ = here.back(Vector(eye(shot, f)[0]) * SCALE)
    land.verge(here, s0 if shot != "dive" else 4000, s1, lens_, mown=shot == "race_q")
    land.treeline(here, s0 - 120, s1 + 200, lens_, land.EMPTY)
    land.crumbs(here, *near, lens_)
    land.woods(here, Vector(eye(shot, f)[0]) * SCALE, 2600 if shot != "dive" or f > 190 else 5200)
    rails(here, s0 if shot != "race_m" else 3952, s1, (-1,) if shot == "race_q" else (-1, 1))
    if shot == "race_r":
        mast(here, eye(shot, 0)[0] * SCALE)
    import country

    country.beside_the_road(here, s0 if shot != "race_m" else 3952, s1, lens_)
    water(shot, f)
    if shot == "race_d":
        winged(f)
    if shot == "race_f":
        import pov

        hands, cabin = seated("pilot"), pov.built(EYES, c, f)
        # the road is wet and the car dances: small corrections, never still, never a wave
        angle = 3.2 * c["steer"] + math.radians(3.2) * float(drive3.hum(f / 24, 311, 1.5)) + math.radians(1.6) * float(drive3.hum(f / 24, 317, 4.2))
        hub, axis = Vector((26.0, 0, 46.0)) * SCALE, Vector((0.94, 0, 0.34)).normalized()
        held = Matrix.Translation(hub) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Translation(-hub)
        bpy.context.view_layer.update()
        for name in (*hands, "display"):
            bpy.data.objects[name].matrix_world = held @ bpy.data.objects[name].matrix_world
        PARTS[0]["body"] += hands + cabin
    elif shot in COCKPIT:
        PARTS[0]["body"] += seated("helmet", HEAD)
    if shot in COCKPIT:
        PARTS[0]["body"] += cockpit()
    if shot in ("dive", "race_m", "race_n", "race_g", "race_h", "race_c", "race_e", "race_q", "race_r", "race_s"):
        import worn

        worn.raced([bpy.data.objects.get(n) for n in PARTS[0]["body"] if n in ("body", "nose", "rearwing", "halo")], 0.55)
    gold_light(shot, f, sun)
    if shot == "race_m":  # rain in the air has no colour of its own; only towards the sun a little warmth
        dusk.AIR["near"], dusk.AIR["far"] = (0.62, 0.40, 0.22), (0.44, 0.27, 0.15)  # the haze at the horizon has the colour of the sky over it, or one sees a stripe
    dusk.haze(sun, thick=0.00010 if shot == "race_d" else {"race_m": 0.0005}.get(shot, 0.0009) if shot != "dive" else 0.00011 + 0.0006 * float(drive3.blend(f, 136, 246)), most={"race_m": 0.97}.get(shot, 0.9))
    brakes(shot, f)
    a, b = (np.array(Vector(eye(shot, f + k)[0]) * SCALE) for k in (-0.5, 0.5))
    pace = float(drive3.when(shot, f + 0.5) - drive3.when(shot, f - 0.5)) * 24  # when time stands, rain stands
    take.BESIDE |= {"rain": np.array((*((b - a) * 24), pace, float(drive3.when(shot, f)), RAIN.get(shot, 0.8)))}
    take.BESIDE |= {"sun": np.array(sun), "lights": np.array([[*(stand(shot, k, f) @ (Vector((158, 0, 33)) * SCALE)), blinks(k, f, shot)] for k in drive3.cars(shot)[1:]] or np.zeros((0, 4)))}


def fill(way, where, to, size, glow: float, colour) -> None:
    """Light for everything near the lens, rubber and black cars too; no mirror shows it."""
    o = lamp(where, to, size, glow, colour)
    o.visible_glossy = False
    o.matrix_world = way @ Matrix.LocRotScale(o.location, o.rotation_euler, None)


def gold_light(shot: str, f: float, sun: Vector) -> None:
    """Outside the gold lives from the sky. Only where it turns its dark side to us does it get one large soft sheet."""
    way = stand(shot, 0, f)
    if shot in ("race_e", "race_c"):  # the sky from before, the last sun from behind: so a tyre is round and its tread is seen
        fill(way, (-150, -20, 150), (0, -44, 20), (160, 150), 16, (0.62, 0.78, 1.0))
        fill(way, (190, 110 if shot == "race_c" else -40, 80), (0, 30 if shot == "race_c" else -44, 16), (120, 60), 4.5, (1.0, 0.84, 0.68))
    side = {"dive": -1, "race_m": -1, "race_g": 1, "race_n": 1, "race_h": -1, "race_q": 1, "race_r": 1}.get(shot)
    if side:  # the rear wheel stands in the shade of the body: a soft sheet on its face, an edge from behind on its tread
        fill(way, (150, side * 190, 70), (121, side * 33, 14), (110, 60), 24.0, (1.0, 0.86, 0.70))
        fill(way, (230, side * 90, 70), (124, side * 26, 20), (30, 70), 60.0, (0.72, 0.84, 1.0))
        fill(way, (121, side * 110, 3), (121, side * 33, 10), (80, 10), 24.0, (1.0, 0.74, 0.46))
    if shot == "dive":  # the side of the wheel that we go for must be read, though the sun stands behind it
        near = float(drive3.blend(f, 216, 292))
        fill(way, (-50, -170, 110), (0, -33, 14), (90, 60), 2.0 + 8.0 * near, (1.0, 0.86, 0.70))
        fill(way, (70, -120, 50), (0, -33, 14), (20, 70), 9.0 * near, (0.62, 0.78, 1.0))
    if shot == "race_f":  # the sky through the halo on his hands, and a little of the red before him
        fill(way, (-60, -46, 120), (22, 0, 40), (70, 60), 46.0, (0.70, 0.84, 1.0))
        fill(way, (60, 70, 92), (22, 0, 40), (30, 50), 44.0, (1.0, 0.70, 0.40))
        red = blinks(1, f, shot)
        fill(way, (-70, 0, 44), (20, 0, 42), (10, 8), 14.0 * red, (1.0, 0.08, 0.04))
    for where, size, glow, colour in {
        "race_a": (((240, -120, 90), (160, 110), 1.6, (0.62, 0.78, 1.0)),),
        # under a blue sky gold turns green: each of these mirrors a warm sheet over it in place of the zenith
        "race_m": (((-360, 30, 150), (460, 240), 20.0, (1.0, 0.76, 0.46)), ((-420, 0, 36), (420, 50), 16.0, (1.0, 0.84, 0.60)), ((-90, -300, 90), (520, 280), 4.5, (1.0, 0.74, 0.44))),
        "race_n": (((-60, 190, 120), (300, 130), 4.2, (1.0, 0.76, 0.48)),),
        "dive": (((20, -190, 130), (340, 120), 4.2, (1.0, 0.76, 0.46)), ((-30, -260, 50), (190, 70), 2.6, (1.0, 0.84, 0.62)), ((90, -230, 24), (200, 26), 3.0, (1.0, 0.90, 0.74))),
        "race_k": (((60, 0, 190), (320, 200), 3.6, (1.0, 0.72, 0.42)), ((-150, -240, 45), (260, 60), 14.0, (1.0, 0.64, 0.30)), ((-60, 240, 70), (200, 60), 5.0, (0.52, 0.70, 1.0))),  # the slit of sun on one side, the sky on the other
        "race_q": (((-60, 210, 110), (360, 150), 4.6, (1.0, 0.76, 0.46)), ((120, 260, 40), (300, 70), 4.0, (1.0, 0.84, 0.62))),
        "race_r": (((40, 120, 260), (360, 220), 4.2, (1.0, 0.76, 0.46)), ((-200, 240, 90), (300, 110), 3.6, (1.0, 0.82, 0.58))),
        "race_s": (((470, 90, 230), (300, 200), 6.5, (1.0, 0.74, 0.44)), ((60, 40, 260), (300, 160), 5.0, (1.0, 0.76, 0.48)), ((-300, 0, 160), (500, 160), 16.0 * max(dusk.bolt(f / 24)[:2]) + 1.0, (0.86, 0.90, 1.0))),
        "race_0": (((40, -150, 150), (320, 110), 1.5, (1.0, 0.76, 0.48)),),
        "race_c": (((40, 90, 150), (300, 150), 4.6, (1.0, 0.70, 0.38)), ((-270, 210, 60), (420, 240), 5.0, (1.0, 0.74, 0.44))),
        "race_e": (((40, -20, 170), (300, 160), 4.2, (1.0, 0.70, 0.38)), ((-270, -210, 60), (420, 240), 5.0, (1.0, 0.74, 0.44))),
        "race_i": (((120, 0, 170), (300, 160), 1.2, (1.0, 0.72, 0.42)),),
        "race_g": (((-120, 190, 70), (220, 120), 4.6, (1.0, 0.72, 0.42)), ((250, 270, 80), (420, 240), 4.5, (1.0, 0.74, 0.44))),
        "race_h": (((-260, 40, 80), (240, 120), 4.0, (1.0, 0.76, 0.48)), ((30, 0, 200), (300, 140), 2.5, (1.0, 0.70, 0.40))),
        "race_f": (((-420, 0, 96), (900, 150), 7.5, (1.0, 0.64, 0.28)), ((-330, 0, 250), (460, 210), 5.0, (1.0, 0.66, 0.30)), ((-230, -330, 70), (560, 190), 6.0, (1.0, 0.60, 0.25)), ((-230, 330, 70), (560, 190), 4.6, (1.0, 0.68, 0.34))),
        # against the sun gold would be a black shape: the back of it looks at us, so what it mirrors stands behind the lens, warm on one side and cold on the other
        "race_j": (((460, -150, 70), (150, 190), 15.0, (1.0, 0.60, 0.24)), ((440, 190, 60), (60, 190), 3.0, (0.50, 0.68, 1.0)), ((-180, 0, 210), (520, 150), 16.0, (1.0, 0.58, 0.22)), ((110, -210, 60), (230, 70), 11.0, (1.0, 0.62, 0.26)), ((110, 230, 40), (200, 40), 5.0, (1.0, 0.56, 0.24))),
    }.get(shot, ()):  # fmt: skip
        o = lamp(where, (50, 0, 22), size, glow, colour, only=True, hard=1)
        o.matrix_world = way @ o.matrix_world.copy() if o.matrix_world.translation.length else way @ Matrix.LocRotScale(o.location, o.rotation_euler, None)


if __name__ == "__main__":
    land.FOLDER[0] = Path(sys.argv[1]).resolve().parent
    take.run(build, eye, moves, lambda shot: SHUTTER.get(shot, 0.5), lambda shot: 0.0)
