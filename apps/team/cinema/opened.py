"""The car, opened: its 23 parts and the bottle of gas hang on one golden line, then five hits close it.

The five hits follow `shot_2B` of Leon Lin's Escapement (MIT, see licenses/), on the beat of our song.

python apps/team/cinema/opened.py <car.npz> <art folder> <out folder> <shot> [--at .5 | --run COUNT FIRST LAST EVERY]

The four shots are one take: `whole` counts through them. Places are in mm of the car, from its front axle.
"""

import math
from functools import cache

import bpy
import kit
import metal
import numpy as np
import shoot
import take
from kit import MIDDLE, SCALE, WHITE, plain
from mathutils import Matrix, Quaternion, Vector
from scipy.interpolate import PchipInterpolator
from take import LONG, about, lamp, smooth, turn

HIGH = 60.0  # the line hangs this high; there is no floor, so this only keeps numbers positive
LENS = 50.0  # one lens for the whole take: a zoom would be seen
SHOTS = ("open_back", "open_along", "open_still", "open_close")
STILL = LONG["open_back"] + LONG["open_along"]  # from here on nothing moves
CLOSE = STILL + LONG["open_still"]

# From nose to tail. Each row: parts that share one place, and how they are turned. "face" turns a disc or an axle so
# that the lens sees its end at this angle from straight on, wherever it hangs; the others are turned in degrees.
LINE = [
    (("nose",), {"x": 20, "y": -8, "z": 10}),
    (("tether_front",), {"x": 6, "z": 40}),
    (("bearing_4",), {"face": 48}),
    (("wheel_front_right",), {"face": 46}),
    (("bearing_3",), {"face": 48}),
    (("axle_front", "tube_front"), {"face": 38}),
    (("bearing_1",), {"face": 48}),
    (("wheel_front_left",), {"face": 46}),
    (("bearing_2",), {"face": 48}),
    (("body", "halo", "ballast"), {"x": 10, "z": -16}),
    (("bearing_8",), {"face": 46}),
    (("wheel_rear_right",), {"face": 44}),
    (("bearing_7",), {"face": 46}),
    (("axle_rear", "tube_rear"), {"face": 38}),
    (("bearing_5",), {"face": 46}),
    (("wheel_rear_left",), {"face": 44}),
    (("bearing_6",), {"face": 46}),
    (("tether_rear",), {"x": 6, "z": 20}),
    (("cartridge",), {"x": 0, "z": -24}),
    (("rearwing",), {"x": 0, "y": -34, "z": 14}),
]  # fmt: skip
SPREAD, GAP = 0.90, 0.0045  # shares of the width: the whole line in the still, and what stays free between two parts
LOOKS = (40.0, 11.0)  # the lens of the still looks along the line, so many degrees from square on, and down on it
ASIDE = {"halo": (-6, 0, 33), "ballast": (4, 0, -33), "tube_front": (0, 9, 0), "tube_rear": (0, 9, 0)}  # off the middle of their row
RIDES = {"crest": "body", "mark": "body", "number": "body", "Cylinder": "halo"}

# What each hit brings home, and the picture of `open_close` on which it lands. The axles go first: a wheel needs one.
HITS = (9, 18, 26, 34, 42)
HOME = {"axle": 0, "tube": 0, "ballast": 0, "tether": 0, "wheel": 1, "bearing": 1, "halo": 2, "nose": 2, "rearwing": 3, "cartridge": 4}
LATE = {"bearing_4": 0, "tether_front": 3, "nose": 7}  # and how many pictures after each other
FLY, DRAWN, BACK, OVER = 5, 3, 4.0, 1.5  # pictures it flies and draws back before; mm it draws back and goes too far


def whole(shot: str, f: float) -> float:
    """The picture within the take, whichever of its four shots it lies in."""
    return f + sum(LONG[s] for s in SHOTS[: SHOTS.index(shot)])


def owner(name: str) -> str:
    return RIDES.get(name.split(".")[0], name.split(".")[0])


# --- where the parts hang ---------------------------------------------------------------------------


@cache
def sizes() -> dict:
    """Of every part its middle and a cloud of its points around that middle, in mm."""
    found = {}
    for o in kit.group("car").objects:
        if owner(o.name) != o.name or "." in o.name:
            continue
        p = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", p)
        step = max(1, len(o.data.vertices) // 1500)
        p = p.reshape(-1, 3)[::step] @ np.array(o.matrix_world.to_3x3()).T + np.array(o.matrix_world.translation)
        found[o.name] = (Vector(o["middle"]), p / SCALE - np.array(o["middle"]))
    return found


def seen(points, eye, ahead) -> tuple[np.ndarray, np.ndarray]:
    """Where points lie in the picture, as shares of its width from the middle: to the right, and up."""
    right = np.cross(ahead, (0, 0, 1))
    right /= np.linalg.norm(right)
    p = np.asarray(points, float) - eye
    deep = p @ ahead
    return p @ right / deep * LENS / 36, p @ np.cross(right, ahead) / deep * LENS / 36


@cache
def hung() -> dict:
    """For each part its place on the line and how it is turned, and the eye from which the whole line is seen.

    Every row is pushed along the line until the lens sees GAP between it and the one before: so no part hides another.
    The distance of the lens is then searched until the whole line fills SPREAD of the picture.
    """
    aside, down = (math.radians(v) for v in LOOKS)
    ahead = np.array((math.sin(aside) * math.cos(down), math.cos(aside) * math.cos(down), -math.sin(down)))
    near, far = 200.0, 2400.0
    for _ in range(18):
        away = (near + far) / 2
        eye = np.array((0, 0, HIGH)) - ahead * away
        place, edge = {}, -SPREAD / 2
        for names, how in LINE:
            low, high = -away * 1.2, away * 4
            for _ in range(22):
                x = (low + high) / 2
                rows = row(names, how, x, eye)
                left = min(seen(p, eye, ahead)[0].min() for *_, p in rows)
                low, high = (x, high) if left < edge else (low, x)
            place |= {name: (middle, turned) for name, middle, turned, _ in rows}
            edge = max(seen(p, eye, ahead)[0].max() for *_, p in rows) + GAP
        near, far = (away, far) if edge - GAP > SPREAD / 2 else (near, away)
    return place | {"eye": Vector(eye), "look": Vector((0, 0, HIGH)), "away": away}


def row(names, how: dict, x: float, eye) -> list:
    """The parts of one row, hung at `x`: name, middle, turn and a cloud of their points."""
    if "face" in how:
        angle = math.degrees(math.atan2(x - eye[0], -eye[1]))
        turned = turn(z=-angle - how["face"] + (180 if sizes()[names[0]][0].y > 0 else 0))
    else:
        turned = turn(how["x"], how.get("y", 0), how["z"])
    out = []
    for name in names:
        off = Vector(ASIDE.get(name, (0, 0, 0)))
        middle = Vector((x, 0, HIGH)) + (off if name in ("halo", "ballast") else turned @ off)
        out.append((name, middle, turned, sizes()[name][1] @ np.array(turned).T + np.array(middle)))
    return out


# --- how they come home -----------------------------------------------------------------------------


def flown(s: float) -> tuple[float, float]:
    """`s` pictures after its hit: which share of the way a part still has before it, and how many mm it is off besides."""
    if s <= -FLY - DRAWN:
        return 1.0, 0.0
    if s <= -FLY:
        return 1.0, -BACK * smooth(s, -FLY - DRAWN, -FLY)
    if s < 0:
        u = (s + FLY) / FLY
        return 1 - u**2.6, -BACK * (1 - u)
    return 0.0, OVER * math.sin(math.pi * min(1.0, (s + 0.6) / 4)) * (s < 3.4)


def pose(name: str, f: float) -> Matrix:
    """Where a part is at picture `f` of the take."""
    part = owner(name)
    middle, _ = sizes()[part]
    place, turned = hung()[part]
    body_middle, _ = sizes()["body"]
    body_place, body_turned = hung()["body"]
    if part in LATE:  # they would hide the wheel that was a gear until now, so they come down on the line behind it
        place = place + Vector((0, 0, 95 * (1 - smooth(f, 3 + LATE[part], 20 + LATE[part]))))
    s = f - CLOSE
    upright = 1 - smooth(s, 0, HITS[0])  # the body is what all others come to: it stays and only stands up straight
    body = Quaternion().slerp(body_turned.to_quaternion(), upright)
    kick = sum(0.7 * math.exp(-(s - h) / 1.5) for h in HITS if s >= h)
    if part == "body":
        return about(middle, body.to_matrix(), body_place - body_middle - Vector((0, 0, kick)))
    left, off = flown(s - HITS[HOME[part.split("_")[0]]])
    home = body_place + body @ (middle - body_middle)
    way = home - place
    at = place + way * (1 - left) + way.normalized() * off - Vector((0, 0, kick if left == 0 else 0))
    # They come in an arc towards the lens, so that nothing flies through the rest.
    at += Vector((0, -46 if part.startswith(("nose", "wheel")) and middle.y <= 0 else 40 if middle.y > 0 else 0, 0)) * math.sin(math.pi * left) * (left < 1)
    spin = (body if left == 0 else body.slerp(turned.to_quaternion(), left)).to_matrix()
    if "." in name:  # the balls of a bearing roll in it, slower and slower
        spin = spin @ Matrix.Rotation(rolled(name, f), 3, "Y")
    return about(middle, spin, at - middle)


def rolled(name: str, f: float) -> float:
    seed = int(name.split(".")[0][-1])
    return seed + (-1) ** seed * (0.9 + 0.13 * seed) * 2.2 * (1 - math.exp(-f / 70))


def moves(shot: str, f: float) -> dict:
    now = whole(shot, f)
    return {o.name: pose(o.name, now) for o in kit.group("car").objects}


# --- the camera -------------------------------------------------------------------------------------


def shaken(s: float, much: float) -> Vector:
    """Every hit goes through the camera: five pictures, each weaker and the other way."""
    out, pick = Vector((0, 0, 0)), np.random.default_rng(5)
    steps = (1.0, -0.6, 0.35, -0.15, 0.05, 0.0)
    for h in HITS:
        way = Vector(pick.uniform((-1, -1, -0.3), (1, 1, 1))).normalized()
        k = s - h
        if 0 <= k < 5:
            out += way * much * (steps[int(k)] + (steps[int(k) + 1] - steps[int(k)]) * (k % 1))
    return out


@cache
def way_along():
    """Where on the line the lens looks: quick over the small parts, slow where the name stands."""
    place = hung()
    stops = ((-2, "nose", 0), (26, "nose", 8), (44, "axle_front", 0), (60, "body", -50), (80, "body", 34), (94, "axle_rear", 0), (STILL, "rearwing", 0))
    return PchipInterpolator([f for f, *_ in stops], [place[name][0].x + more for _, name, more in stops])


def eye(shot: str, f: float):
    """One way: back from the wheel, along the whole line, far back until it all is seen, and in again as it closes."""
    now, place = whole(shot, f), hung()
    wheel, turned = place["wheel_front_right"]
    near = 28.3 * LENS / (1.22 * 36 / 2.35)  # as large as the last gear of the flight is
    first = wheel + turned @ Vector((0, -near - 7, 0))
    last, middle = place["eye"], place["look"]
    if now < STILL:
        x = float(way_along()(min(now, STILL)))
        home = smooth(now, 82, STILL - 1)
        # Along the line: near, and looking ahead at the same angle as in the still, so that the end is one long retreat.
        side = (last - middle).normalized()
        away = math.exp(math.log(165) * (1 - home) + math.log(place["away"]) * home)
        look = Vector((x, 0, HIGH)).lerp(middle, home)
        where = look + side * away
        leave = smooth(now, 2, 36)
        where, look = first.lerp(where, leave), wheel.lerp(look, smooth(now, 2, 30))
        where += side * 70 * math.sin(math.pi * leave)  # it draws back between the two
        return where, look, LENS, 5.6 + 8 * home, look
    u = 1 - (1 - smooth(now, CLOSE - 4, CLOSE + 40)) ** 1.7  # in at once, and a long braking
    car = place["body"][0] + Vector((-10, 0, -3))
    where = last.lerp(car + (last - middle).normalized() * 395 + Vector((0, 0, 8)), u)
    look = middle.lerp(car, smooth(now, CLOSE - 2, CLOSE + 20))
    s = now - CLOSE
    return where + shaken(s, 3.2), look + shaken(s, 1.6), LENS, 13.6, look


# --- light and matter -------------------------------------------------------------------------------


def dip(s: float) -> float:
    """The lamps fall to a third on every hit, as if it took their power."""
    for h in HITS:
        if 0 <= s - h < 3:
            return (0.34, 0.62, 0.86)[int(s - h)]
    return 1.0


def light(now: float) -> None:
    """A black room. One wide sheet warm from the left, one cold from the right, one thin edge from behind: no more."""
    s = now - CLOSE
    power = dip(s) * (0.25 + 0.75 * smooth(now, 0, 26))
    warm, cold = (1.0, 0.80, 0.56), (0.62, 0.79, 1.0)
    place = hung()
    left, right = place["nose"][0].x, place["rearwing"][0].x
    middle, long = (left + right) / 2, right - left
    # It hangs over the lens and is hard below: every side gets a bright upper half and a dark lower one.
    lamp((middle + 60, -300, HIGH + 200), (middle, 0, HIGH), (long * 1.5, 240), 2.6 * power, warm, hard=1)
    lamp((left - 330, -60, HIGH + 70), (middle - 100, 0, HIGH), (260, 340), 5.0 * power, warm)
    lamp((right + 120, -330, HIGH + 10), (middle + 120, 0, HIGH), (320, 200), 2.4 * power, cold)
    lamp((middle, 190, HIGH + 200), (middle, 0, HIGH), (long * 1.3, 30), 20 * power, (0.86, 0.92, 1.0))
    # Rubber and moulded black answer to no mirror: they need light that only matte things see.
    # From nearly straight above, and narrow: a tyre is bright on its crown and runs out into the dark below.
    for x, wide, glow, colour in (((left + middle) / 2, long * 0.55, 95, (1.0, 0.90, 0.78)), ((middle + right) / 2, long * 0.55, 105, (0.74, 0.86, 1.0))):
        lamp((x, -48, HIGH + 190), (x, 0, HIGH), (wide, 26), glow * power, colour).visible_glossy = False
    lamp((left - 200, -240, HIGH + 30), (left + 120, 0, HIGH), (60, 160), 46 * power, (1.0, 0.86, 0.70)).visible_glossy = False
    awake = smooth(now, 8, 34)  # before that only the wheel has light: it was a gear a picture ago
    first_wheel(1 - smooth(now, 6, 30))
    power *= awake
    answer("body", (118, -12.6, 35), (0, -0.95, 0.31), (230, 150), 1.5 * power, warm, now)  # GARUDA lies in this sheet, dark on bright
    answer("body", (87, -13, 29), (-0.18, -0.93, 0.32), (110, 90), 1.3 * power, warm, now)  # and the crest in this one
    for part, size, glow, colour in (("rearwing", (190, 120), 2.0, warm), ("nose", (120, 60), 1.0, cold)):
        answer(part, sizes()[part][0], broad(part, now), size, glow * power, colour, now)
    answer("ballast", sizes()["ballast"][0], (0, -1, 0), (150, 110), 1.5 * power, cold, now)  # flat ground faces: the side and the top
    answer("ballast", sizes()["ballast"][0], (0, 0, 1), (150, 110), 0.8 * power, warm, now)
    behind(power)


def first_wheel(left: float) -> None:
    """The light the last gear of the flight had: two slivers from the sides, and a warm glow round the rim."""
    if left <= 0:
        return
    hub, turned = hung()["wheel_front_right"]
    for off, size, glow, colour in (((-60, -42, 34), (12, 50), 110, WHITE), ((60, -42, 34), (12, 50), 90, WHITE), ((0, -100, 56), (50, 20), 24, kit.COLD)):
        lamp(hub + turned @ Vector(off), hub, size, glow * left, colour, car_only=True)
    for k in range(6):
        a = math.tau * (k + 0.5) / 6
        out = Vector((math.cos(a), 0, math.sin(a)))
        lamp(hub + turned @ (out * 24 + Vector((0, 11, 0))), hub + turned @ (out * 13 - Vector((0, 6, 0))), (7, 7), 150 * left, (1.0, 0.56, 0.22), car_only=True)


def lens_at(now: float) -> Vector:
    shot = next(s for s in reversed(SHOTS) if whole(s, 0) <= now + 1e-6)
    return Vector(eye(shot, now - whole(shot, 0))[0])


def broad(part: str, now: float) -> Vector:
    """The way most of a part's surface faces that the lens can see, told as on the closed car."""
    o = bpy.data.objects[part]
    way = (pose(part, now).to_3x3() @ o.matrix_world.to_3x3()).inverted()
    ray = way @ (pose(part, now) @ take.spot(sizes()[part][0]) / SCALE - lens_at(now)).normalized()
    normals, areas = np.empty(len(o.data.polygons) * 3), np.empty(len(o.data.polygons))
    o.data.polygons.foreach_get("normal", normals)
    o.data.polygons.foreach_get("area", areas)
    normals = normals.reshape(-1, 3)
    facing = np.clip(-(normals @ np.array(ray)), 0, None)
    return (o.matrix_world.to_3x3() @ Vector((normals * (areas * facing**2)[:, None]).sum(0))).normalized()


def answer(part: str, seen_, normal, size, glow: float, colour, now: float) -> None:
    """`take.answer` for a place on the closed car, wherever its part hangs now."""
    way = pose(part, now)
    take.answer(lens_at(now), way @ take.spot(seen_) / SCALE, way.to_3x3() @ Vector(normal), size, glow, colour)


def behind(power: float) -> None:
    """Not quite black behind it, so that black rubber has an edge: a breath of blue, lost towards the corners."""
    look = bpy.data.materials.new("behind")
    tree = look.node_tree
    near = tree.nodes.new("ShaderNodeTexGradient")
    near.gradient_type = "QUADRATIC_SPHERE"
    tree.links.new(tree.nodes.new("ShaderNodeTexCoord").outputs["Object"], near.inputs[0])
    times = tree.nodes.new("ShaderNodeMath")
    times.operation, times.inputs[1].default_value = "MULTIPLY", 0.06 * power * smooth(power, 0.25, 1)
    tree.links.new(near.outputs["Fac"], times.inputs[0])
    glow = tree.nodes.new("ShaderNodeEmission")
    glow.inputs[0].default_value = (0.30, 0.42, 0.62, 1)
    tree.links.new(times.outputs[0], glow.inputs[1])
    tree.links.new(glow.outputs[0], tree.nodes["Material Output"].inputs[0])
    place = hung()
    ahead = (place["look"] - place["eye"]).normalized()
    bpy.ops.mesh.primitive_plane_add(size=2, location=take.spot(place["look"] + ahead * 900))
    o = bpy.context.object
    o.scale, o.rotation_euler = (1000 * SCALE, 480 * SCALE, 1), (-ahead).to_track_quat("Z", "Y").to_euler()
    o.data.materials.append(look)
    o.visible_glossy = o.visible_diffuse = False


def line(now: float) -> None:
    """The golden line itself. It goes out with the last hit."""
    left = smooth(now, 2, 18) * (1 - smooth(now, CLOSE + HITS[4] - 1, CLOSE + HITS[4] + 4))
    if left <= 0:
        return
    look = plain("line", (1.0, 0.62, 0.22), 0.4, glow=1.7 * left)
    take.tube((-1500, 0, HIGH), (3000, 0, HIGH), 0.3, look)


def tungsten():
    """Pressed from powder and ground: grey, heavy, dull, with the lines of the wheel across it and broken corners."""
    t = metal.Paint("steel-tungsten")
    lines, grain = t.noise(0.0022, (1, 0.04, 1), detail=2), t.noise(0.0045, detail=5)
    hand = t.noise(0.09, detail=5, warp=0.8)
    edge = t.rounded(0.008)
    colour = t.mix(t.between(hand, 0.38, 0.68, 0, 1), (0.235, 0.228, 0.222), (0.165, 0.160, 0.158))
    colour = t.mix(t.edges(edge), colour, (0.40, 0.39, 0.385))
    rough = t.math("ADD", t.between(grain, 0.3, 0.7, 0.30, 0.46), t.between(hand, 0.5, 0.7, 0, 0.14))
    normal = t.relief(lines, 0.0012, 0.35, t.relief(grain, 0.0012, 0.3, edge))
    return t.finish(Base_Color=colour, Metallic=1.0, Roughness=rough, Normal=normal)


def ring(middle, inner: float, outer: float, wide: float, groove: float, at: float) -> tuple[list, list]:
    """A ring of a bearing round the y axis, its edges broken, with the hollow the balls run in at radius `at`."""
    half, e = wide / 2, 0.09
    rows = [(inner, half - e), (inner + e, half), (outer - e, half), (outer, half - e), (outer, -half + e), (outer - e, -half), (inner + e, -half), (inner, -half + e)]
    hollow = [(at + math.copysign(groove, at - outer) * math.cos(a), groove * math.sin(a)) for a in np.linspace(-1.1, 1.1, 9)]
    cut = [(r, y) for r, y in hollow if inner < r < outer]
    if at > outer:  # the inner ring: the hollow is outside
        rows[4:4] = sorted(cut, key=lambda p: -p[1])
    else:
        rows += sorted(cut, key=lambda p: p[1])
    n, m = 72, len(rows)
    points = [(middle.x + r * math.cos(a), middle.y + y, middle.z + r * math.sin(a)) for a in np.linspace(0, math.tau, n, endpoint=False) for r, y in rows]
    faces = [(i * m + j, i * m + (j + 1) % m, (i + 1) % n * m + (j + 1) % m, (i + 1) % n * m + j) for i in range(n) for j in range(m)]
    return points, faces


def bearings() -> None:
    """The CAD has bare rings. Two rings, a brass cage and nine balls stand in their place, in the same size."""
    brass = plain("cage", (0.52, 0.33, 0.12), 0.34, metallic=1.0)
    for o in [o for o in kit.group("car").objects if o.name.startswith("bearing")]:
        middle = Vector(o["middle"])
        steel = o.data.materials[0]
        points, faces = [], []
        for inner, outer in ((1.5, 1.92), (2.58, 3.0)):
            p, q = ring(middle, inner, outer, 2.5, 0.47, 2.25)
            faces += [tuple(k + len(points) for k in face) for face in q]
            points += p
        old = o.data
        new = take.mesh(f"{o.name} rings", points, faces, steel)
        o.data = new.data
        bpy.data.objects.remove(new)
        bpy.data.meshes.remove(old)
        o.data.shade_smooth()
        o.data.set_sharp_from_angle(angle=0.5)
        balls(o, middle, steel, brass)


def balls(o, middle: Vector, steel, brass) -> None:
    """What rolls in a bearing, as one thing of its own, so that it can turn while the rings hang still."""
    points, faces, n, m = [], [], 18, 10
    for k in range(9):
        a, first = math.tau * k / 9, len(points)
        c = middle + Vector((2.25 * math.cos(a), 0, 2.25 * math.sin(a)))
        for j in range(m + 1):
            b = math.pi * j / m
            points += [(c.x + 0.42 * math.sin(b) * math.cos(t), c.y + 0.42 * math.cos(b), c.z + 0.42 * math.sin(b) * math.sin(t)) for t in np.linspace(0, math.tau, n, endpoint=False)]
        faces += [(first + j * n + i, first + j * n + (i + 1) % n, first + (j + 1) * n + (i + 1) % n, first + (j + 1) * n + i) for j in range(m) for i in range(n)]
    of_steel = len(faces)
    for side in (-1, 1):  # the cage: a thin band that waves round the balls
        first, count = len(points), 144
        for i in range(count):
            a = math.tau * i / count
            y = side * (0.16 + 0.34 * max(0.0, math.cos(9 * a)) ** 0.7)
            points += [(middle.x + r * math.cos(a), middle.y + y, middle.z + r * math.sin(a)) for r in (2.08, 2.42)]
        faces += [(first + 2 * i, first + 2 * i + 1, first + (2 * i + 3) % (2 * count), first + (2 * i + 2) % (2 * count)) for i in range(count)]
    rolls = take.mesh(f"{o.name}.balls", points, faces, steel, "car")
    rolls.data.materials.append(brass)
    rolls.data.polygons.foreach_set("material_index", [0] * of_steel + [1] * (len(faces) - of_steel))
    rolls.data.shade_smooth()
    rolls["middle"] = list(middle)


def crumbs(s: float) -> None:
    """What a hit shakes off the line and the parts: dust, and a few bright grains. It falls, and is gone."""
    body = hung()["body"][0]
    grey, bright = plain("crumb", (0.34, 0.30, 0.25), 0.8), plain("filing", (1.0, 0.72, 0.36), 0.25, metallic=1.0)
    points, faces, kinds = [], [], []
    for k, h in enumerate(HITS):
        age = s - h
        if not 0 < age < 22:
            continue
        pick = np.random.default_rng((77, k))
        for _ in range(170):
            start = np.array(body) + pick.uniform((-80, -26, -18), (80, 26, 16))
            slow = (1 - math.exp(-0.22 * age)) / 0.22
            p = start + pick.normal(0, 1, 3) * (1.5, 1.5, 0.9) * slow
            p[2] -= 0.085 * age * age
            r = 0.055 * pick.lognormal(0, 0.5) * (1 - age / 22)
            if k < 0 or r < 0.01:
                continue
            first = len(points)
            points += [p + r * np.array(c) for c in ((1, 0, 0), (-0.5, 0.9, 0), (-0.5, -0.9, 0), (0, 0, 1.3))]
            faces += [(first, first + 1, first + 3), (first + 1, first + 2, first + 3), (first + 2, first, first + 3), (first + 2, first + 1, first)]
            kinds += [int(pick.random() < 0.25)] * 4
    if points:
        o = take.mesh("crumbs", points, faces, grey)
        o.data.materials.append(bright)
        o.data.polygons.foreach_set("material_index", kinds)


def build(shot: str, f: float) -> None:
    now = whole(shot, f)
    for o in kit.group("car").objects:
        if o.name.startswith("ballast"):
            o.data.materials[0] = tungsten()
    sizes.cache_clear()
    hung.cache_clear()
    way_along.cache_clear()
    hung()
    bearings()
    light(now)
    line(now)
    crumbs(now - CLOSE)
    where, look, *_ = eye(shot, f)
    if now < STILL - 30:  # only near the metal is dust dust; far away in the black it would be stars
        kit.dust((where.x - MIDDLE, where.y, where.z), (look.x - MIDDLE, look.y, look.z), now / 60, 60, 0.35, 1.15, 0.045)
    shoot.world(0.012)


if __name__ == "__main__":
    take.run(build, eye, moves, lambda shot: 0.5, lambda shot: 0.0 if shot == "open_still" else 0.0005)
