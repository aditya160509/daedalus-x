"""Film C, the race: a pin, a breath of gas, twenty metres. Then time almost stops, and the car's own wind becomes
its wings, and the wings the logo.

python apps/team/cinema/race.py <car.npz> <art folder> <out folder> <shot> [--at .5 | --run COUNT FIRST LAST EVERY]

Places are in millimetres of the car as its CAD has them: x from the front axle to the tail, y left, z up. The car
drives towards -x. `wind` is one take of 16 beats without a cut. The lines of wind are the solved air around our own
car (`apps/team/public/film/air.bin`), the lines of the logo those of `apps/team/tools/crest.py`.
"""

import argparse
import json
import math
import re
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import cut
import kit
import metal
import shoot
from kit import COLD, GLINTS, MIDDLE, SCALE, WARM, WHITE, group, plain
from works import cycles

FPS, BEAT = 24, 24 * 60 / 87.4
COUNT = cut.RACE
GOLD = (1.0, 0.62, 0.22)
# The one take: when each part of it begins.
SLOW, SWING, WINGS, LAST, TING = (round(k * BEAT) for k in (2, 4, 7, 11, 14))


def smooth(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


def settle(x: float) -> float:
    """From 0 to 1, a little too far, and back: what has weight and is let go."""
    if x <= 0:
        return 0.0
    return 1 - math.exp(-4.2 * x) * math.cos(5.2 * x)


def lamp(where, to, *rest, **more):
    return kit.lamp((where[0] - MIDDLE, *where[1:]), (to[0] - MIDDLE, *to[1:]), *rest, **more)


def spot(p) -> Vector:
    return kit.at(p[0] - MIDDLE, p[1], p[2])


def mesh_of(name: str, points, faces, look, values=None, home=None):
    """A mesh from places in mm. `values`: {attribute: one number for each point}."""
    mesh = bpy.data.meshes.new(name)
    p = np.asarray(points, float)
    p = np.c_[p[:, 0], p[:, 1], p[:, 2]] * SCALE
    mesh.from_pydata(p.tolist(), [], faces)
    mesh.shade_smooth()
    for key, v in (values or {}).items():
        mesh.attributes.new(key, "FLOAT", "POINT").data.foreach_set("value", np.asarray(v, np.float32))
    mesh.materials.append(look)
    o = bpy.data.objects.new(name, mesh)
    (home or bpy.context.collection).objects.link(o)
    return o


# --- the logo ---------------------------------------------------------------------------------------

UNIT = 0.1728  # mm for one unit of the drawing: its wheels stand where ours stand
FLOOR = 1.5


def onto(x: float, y: float) -> tuple[float, float]:
    """From the drawing to the plane of the front wheels: y and z in mm. We look from the front, so left is +y... of us."""
    return (351 - x) * UNIT, (524 - y) * UNIT + FLOOR


def outline(d: str, steps=14) -> list[tuple[list, bool]]:
    """The curves of an SVG path as rows of points, and whether each is closed."""
    parts, now, start, rows, kind = re.findall(r"[MLHVCQZ]|-?\d+\.?\d*", d), (0.0, 0.0), None, [], None
    k = 0
    while k < len(parts):
        if parts[k].isalpha():
            kind = parts[k]
            k += 1
            if kind == "Z":
                rows[-1][1] = True
                now = start
                continue
        take = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "Q": 4}[kind]
        v = [float(q) for q in parts[k : k + take]]
        k += take
        if kind == "M":
            now = start = (v[0], v[1])
            rows.append([[now], False])
            kind = "L"
            continue
        if kind == "H":
            v = [v[0], now[1]]
        if kind == "V":
            v = [now[0], v[0]]
        p = [now] + [(v[i], v[i + 1]) for i in range(0, len(v), 2)]
        for i in range(1, steps + 1) if len(p) > 2 else (1,):
            t = i / steps if len(p) > 2 else 1.0
            q = p
            while len(q) > 1:
                q = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(q[:-1], q[1:], strict=True)]
            rows[-1][0].append(q[0])
        now = p[-1]
    return [(r[0], r[1]) for r in rows]


LOGO = json.loads((HERE / "logo.json").read_text())
# The middle line of each feather of the right wing, from its root to its tip.
SPINES = (
    ((398, 372), (412, 349), (436, 336), (455, 318), (466, 284), (496, 257), (536, 224), (569, 180)),
    ((474, 301), (492, 280), (530, 254), (562, 234), (577, 210)),
    ((472, 315), (492, 299), (524, 285), (552, 268), (567, 248)),
    ((471, 329), (490, 316), (514, 308), (540, 299), (555, 281)),
    ((471, 344), (486, 334), (504, 330), (526, 325), (540, 312)),
    ((472, 355), (484, 351), (500, 349), (512, 345), (520, 340)),
)
MISSING = (-1, 2)  # side and feather: the one that comes down from film A and B
STEPS = 60


def _through(points, n: int) -> np.ndarray:
    """A smooth line through points (Catmull and Rom), at even distances."""
    p = np.array(points, float)
    p = np.vstack((2 * p[0] - p[1], p, 2 * p[-1] - p[-2]))
    fine = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, 24, endpoint=False):
            a, b, c, d = p[i - 1 : i + 3]
            fine.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3))
    fine = np.array([*fine, p[-2]])
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))]
    at = np.linspace(0, far[-1], n)
    return np.stack([np.interp(at, far, fine[:, k]) for k in range(fine.shape[1])], 1)


def _feathers() -> list[dict]:
    """For each feather its middle line and how far its edge lies to both sides, from the drawing itself."""
    out = []
    for k, line in enumerate(SPINES):
        mid = _through(line, STEPS)
        edge = np.array(outline(LOGO[k][1])[0][0])
        a, b = edge, np.roll(edge, -1, axis=0)
        along = np.gradient(mid, axis=0)
        along /= np.linalg.norm(along, axis=1)[:, None]
        reach = np.zeros((STEPS, 2))
        for i, (p, d) in enumerate(zip(mid, along, strict=True)):
            for j, side in enumerate((1, -1)):
                n, best = np.array((-d[1], d[0])) * side, 0.0
                for u, v in zip(a, b, strict=True):  # where a line across it leaves the drawing
                    e = v - u
                    det = n[0] * -e[1] + n[1] * e[0]
                    if abs(det) < 1e-9:
                        continue
                    w = u - p
                    s, t = (w[0] * -e[1] + w[1] * e[0]) / det, (n[0] * w[1] - n[1] * w[0]) / det
                    if 0 <= t <= 1 and 0 < s < 40 and (not best or s < best):
                        best = s
                reach[i, j] = best
        reach = np.stack([np.convolve(np.pad(reach[:, j], 2, "edge"), np.ones(5) / 5, "valid") for j in (0, 1)], 1)
        out.append({"mid": mid, "reach": np.clip(reach, 0.6, 15)})
    return out


FEATHERS = _feathers()


def gold(name: str, glow=0.0, rough=0.24, reveal=None):
    """The gold of the wings: brushed along each barb, a little light of its own while it is still wind."""
    look = bpy.data.materials.new(name)
    tree = look.node_tree
    body = tree.nodes["Principled BSDF"]
    body.inputs["Base Color"].default_value, body.inputs["Metallic"].default_value = (1.0, 0.70, 0.30, 1), 1.0
    body.inputs["Emission Color"].default_value = (1.0, 0.50, 0.13, 1)
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 22, 5
    tree.links.new(tree.nodes.new("ShaderNodeTexCoord").outputs["Object"], noise.inputs["Vector"])
    span = tree.nodes.new("ShaderNodeMapRange")
    for i, v in enumerate((0.3, 0.7, rough - 0.03, rough + 0.04), 1):
        span.inputs[i].default_value = v
    tree.links.new(noise.outputs[0], span.inputs[0])
    tree.links.new(span.outputs[0], body.inputs["Roughness"])
    own = tree.nodes.new("ShaderNodeAttribute")
    own.attribute_name = "own"
    times = tree.nodes.new("ShaderNodeMath")
    times.operation, times.inputs[1].default_value = "MULTIPLY_ADD", 1.0
    times.inputs[2].default_value = glow
    tree.links.new(own.outputs["Fac"], times.inputs[0])
    tree.links.new(times.outputs[0], body.inputs["Emission Strength"])
    look.cycles.emission_sampling = "NONE"
    return look


def feather(k: int, side: int, open_: float, grown: float, place_, look, hot=0.0, relief=1.0) -> None:
    """One feather of the wing: a shaft, and barbs that spread from it until they fill its shape in the logo.

    `open_`: 0 the barbs lie along the shaft, 1 spread. `grown`: how far from the root it exists. `place_` puts a
    point of the drawing's plane (x towards us, y, z) where it belongs. `side` 1 is the right wing as we see it.
    """
    f = FEATHERS[k]
    mid, reach = f["mid"], f["reach"]
    along = np.gradient(mid, axis=0)
    step = np.linalg.norm(along, axis=1)
    along /= step[:, None]
    long = step.sum()
    count = int(long * 1.15)
    pick = np.random.default_rng((26, k))
    points, faces, own = [], [], []

    def put(p, high):  # from the drawing to the car
        y, z = onto(p[0], p[1])
        return place_(high, -side * y, z)

    lean0 = math.radians(33)
    for j, s in enumerate((1, -1)):
        gap = 0.0
        for i in range(count):
            u = (i + 0.5) / count
            if u > grown:
                break
            gap = gap * 0.78 + (pick.uniform(0.12, 0.3) if pick.random() < 0.035 else 0)  # it parts here and there
            at = u * (STEPS - 1)
            a = int(at)
            p = mid[a] + (mid[min(a + 1, STEPS - 1)] - mid[a]) * (at - a)
            d, wide = along[a], reach[a, j]
            n = np.array((-d[1], d[0])) * s
            young = min(1.0, max(0.0, (grown - u) * 5)) * open_
            angle = lean0 * (0.25 + 0.75 * young) + 0.05 * gap
            size = wide / math.sin(lean0) * (0.12 + 0.88 * young) * (1 - 0.05 * pick.random())
            thin = 0.5 * long / count * 0.86
            first = len(points)
            curl = pick.normal(0, 0.10)
            for q in range(6):
                v = q / 5
                way = d * math.cos(angle * (1 + 0.35 * v)) + n * math.sin(angle * (1 + 0.35 * v))
                w = thin * (1 - 0.72 * v**2)
                high = relief * (0.9 + 1.5 * math.sin(math.pi * u) ** 0.5 * (1 - v**1.6) - 0.55 * v + curl * v) + 0.35 * (i % 2) + 0.25 * pick.random()
                c = p + way * size * v
                points.append(put(c - d * w, high))
                points.append(put(c + d * w, high + 0.10 * relief))
                own += [hot * (1 - 0.5 * v)] * 2
            for q in range(5):
                b = first + 2 * q
                faces.append((b, b + 1, b + 3, b + 2))
    rows = max(2, int(STEPS * grown))
    first = len(points)
    for i in range(rows):  # the shaft
        n = np.array((-along[i][1], along[i][0]))
        r = (1.5 if k == 0 else 1.15) * (1 - 0.78 * i / STEPS)
        for q in range(8):
            c, s_ = math.cos(q * math.pi / 4), math.sin(q * math.pi / 4)
            points.append(put(mid[i] + n * r * c, relief * (1.4 + 1.5 * math.sin(math.pi * i / STEPS) ** 0.5) + r * 0.17 * s_ * 2))
            own.append(hot * 1.3)
        if i:
            b = first + 8 * i
            faces += [(b - 8 + q, b - 8 + (q + 1) % 8, b + (q + 1) % 8, b + q) for q in range(8)]
    o = mesh_of("feather", points, faces, look, {"own": own}, group("wings"))
    solid = o.modifiers.new("solid", "SOLIDIFY")
    solid.thickness = 0.05 * SCALE


def emblem(shown: float, place_, look, low=0.0) -> None:
    """The other lines of the logo, laid over the car. `shown` runs from the middle of its nose outwards."""
    if shown <= 0:
        return
    for k, (stroke, d) in enumerate(LOGO):
        if k < 6:
            continue
        for side in (1, -1):
            for row, closed in outline(d):
                p = np.array(row)
                if not stroke and closed:
                    curve = bpy.data.curves.new("line", "CURVE")
                    curve.dimensions, curve.fill_mode = "2D", "BOTH"
                    curve.extrude, curve.bevel_depth, curve.bevel_resolution = 0.35 * SCALE, 0.11 * SCALE, 2
                    s = curve.splines.new("POLY")
                    s.points.add(len(p) - 1)
                    for i, q in enumerate(p):
                        y, z = onto(*q)
                        s.points[i].co = (side * y * SCALE, z * SCALE, 0, 1)
                    s.use_cyclic_u = True
                    far = min(math.hypot(q[0] - 351, 0.8 * (q[1] - 440)) for q in p) / 190
                    here = smooth((shown - far) / 0.22)
                    if here <= 0:
                        continue
                    curve.materials.append(look)
                    o = bpy.data.objects.new("line", curve)
                    group("wings").objects.link(o)
                    # The curve lies in its own plane: x across, y up, z towards us (towards -x of the car).
                    base = Vector(place_(0.35, 0, 0))
                    ey, ez, ex = (Vector(place_(*v)) - Vector(place_(0, 0, 0)) for v in ((0, 1, 0), (0, 0, 1), (1, 0, 0)))
                    o.matrix_world = Matrix.Translation(base * SCALE) @ Matrix((ey, ez, ex)).transposed().to_4x4() @ Matrix.Diagonal((1, 1, max(0.05, here), 1))
                    continue
                # A drawn line: it is laid as wind is, from one end to the other.
                q = _through([tuple(v) for v in p], max(12, 6 * len(p))) if len(p) > 2 else np.linspace(p[0], p[1], 14)
                if stroke == 0:
                    continue
                far = min(math.hypot(v[0] - 351, 0.8 * (v[1] - 440)) for v in q) / 190
                here = smooth((shown - far) / 0.30)
                n = int(len(q) * here)
                if n < 2:
                    continue
                points, faces, own = [], [], []
                way = np.gradient(q, axis=0)
                way /= np.linalg.norm(way, axis=1)[:, None]
                for i in range(n):
                    across = np.array((-way[i][1], way[i][0]))
                    half = stroke / 2 * min(1.0, 0.35 + (n - i) / 5 if here < 1 else 1.0)
                    for e, high in ((-1, 0.0), (-0.82, 0.42), (0.82, 0.42), (1, 0.0)):
                        c = q[i] + across * half * e
                        y, z = onto(*c)
                        points.append(place_(0.2 + high, side * y, z))
                        own.append(low + (1.6 * max(0.0, 1 - (n - i) / 8) if here < 1 else 0.0))
                    if i:
                        b = 4 * i
                        faces += [(b - 4 + e, b - 3 + e, b + 1 + e, b + e) for e in range(3)]
                faces += [(0, 1, 2, 3), tuple(4 * (n - 1) + e for e in (3, 2, 1, 0))]
                o = mesh_of("line", points, faces, look, {"own": own}, group("wings"))
                o.data.set_sharp_from_angle(angle=0.5)


# --- the wind ---------------------------------------------------------------------------------------


def streams(count: int, seed=5) -> tuple[np.ndarray, np.ndarray]:
    """Lines of the solved air, those nearest to the car and well apart: places in mm, and how fast it is there."""
    file = next(p for p in (HERE.parent / "public" / "film" / "air.bin", HERE / "air.bin") if p.exists())
    raw = np.fromfile(file, np.int16).reshape(-1, 64, 4) / 4096
    x, y, z, v = raw[..., 0] * 100 - 48.2, -raw[..., 2] * 100, raw[..., 1] * 100, raw[..., 3]
    p = np.stack((x, y, z), -1)
    for i in range(len(p)):  # where the air turns back behind the car a line is only a tangle: it ends there
        back = np.nonzero((np.diff(p[i, :, 0]) < 0.6) & (p[i, 1:, 0] > 60))[0]
        if len(back) and back[0] > 20:
            fine = np.linspace(0, back[0], 64)
            p[i] = np.stack([np.interp(fine, np.arange(64), p[i, :, c]) for c in range(3)], 1)
            v[i] = np.interp(fine, np.arange(64), v[i])
    pick, chosen = np.random.default_rng(seed), []
    near = np.abs(p[:, 12:40, 1]).min(1) + 0.35 * p[:, 12:40, 2].min(1) + pick.uniform(0, 14, len(p))
    for i in np.argsort(near):
        q = p[i, ::6]
        if all(np.linalg.norm(q - p[j, ::6], axis=1).mean() > 7.5 for j in chosen):
            chosen.append(i)
        if len(chosen) == count:
            break
    return p[chosen], v[chosen] / v.max()


LIGHT = None


def shining(power: float):
    look = bpy.data.materials.new("wind")
    tree = look.node_tree
    tree.nodes.clear()
    own = tree.nodes.new("ShaderNodeAttribute")
    own.attribute_name = "own"
    times = tree.nodes.new("ShaderNodeMath")
    times.operation, times.inputs[1].default_value = "MULTIPLY", power
    tree.links.new(own.outputs["Fac"], times.inputs[0])
    light = tree.nodes.new("ShaderNodeEmission")
    light.inputs[0].default_value = (*GOLD, 1)
    tree.links.new(times.outputs[0], light.inputs[1])
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(light.outputs[0], out.inputs[0])
    look.cycles.emission_sampling = "NONE"  # lamps carry its light; what is polished still mirrors the lines
    return look


def ribbon(line: np.ndarray, lit: np.ndarray, thick: float, points, faces, own) -> None:
    """A thin round thread along a line."""
    way = np.gradient(line, axis=0)
    way /= np.maximum(1e-6, np.linalg.norm(way, axis=1))[:, None]
    side = np.cross(way, (0.1, 0.2, 1.0))
    side /= np.maximum(1e-6, np.linalg.norm(side, axis=1))[:, None]
    up = np.cross(side, way)
    first, n = len(points), len(line)
    for i in range(n):
        r = thick * (0.25 + 0.75 * min(1.0, lit[i])) * min(1.0, 6 * i / n, 6 * (n - 1 - i) / n + 0.05)
        for q in range(5):
            a = q * math.tau / 5
            points.append(line[i] + side[i] * r * math.cos(a) + up[i] * r * math.sin(a))
            own.append(lit[i])
        if i:
            b = first + 5 * i
            faces += [(b - 5 + q, b - 5 + (q + 1) % 5, b + (q + 1) % 5, b + q) for q in range(5)]


# --- the one take -----------------------------------------------------------------------------------


def speed(f: float) -> float:
    """mm of the car in a frame: twenty metres in a second, and then the last hand's breadth takes for ever."""
    return 64 / (1 + math.exp((f - 40) / 3.4)) + 0.9 * math.exp(-max(0.0, f - 40) / 26) * (1 - math.exp(-max(0.0, f) / 30))


GO = np.cumsum([speed(k / 8) / 8 for k in range(-80, 264 * 8 + 80)])


def driven(f: float) -> float:
    return float(np.interp(f, np.arange(-80, 264 * 8 + 80) / 8, GO))


END = driven(300)  # it stands a hair before the line
LINE = END + 48.2 + 9


def rising(f: float) -> float:
    return 7.5 * smooth((f - WINGS + 4) / 52) + 0.35 * math.sin((f - LAST) / 21) * smooth((f - LAST) / 20)


def eye_wind(f):
    x = -driven(f)
    late = 330 * (1 - smooth((f + 7) / 34)) - 26 * smooth((f - 18) / 16) * (1 - smooth((f - 34) / 30))  # it is late, runs past it, comes back
    u = smooth((f - SWING + 6) / 52)
    a = math.radians(-90 - 90 * u)
    middle = Vector((54 * (1 - u), 0, 21 + 11 * u))
    far = 318 + (205 - 318) * u + 46 * smooth((f - WINGS) / 40) * (1 - smooth((f - LAST - 6) / 60))
    high = 15 + 9 * u
    seen = middle + Vector((x + late * 0.8, 0, 0.75 * rising(f)))
    eye = middle + Vector((x + late + far * math.cos(a), far * math.sin(a), high - middle.z + 0.5 * rising(f)))
    return eye, seen, 35, 4 + 2 * u, (x + 6 * u, -30 * (1 - u), 18)


def take(f: float) -> dict:
    """Where everything stands in the one take."""
    fold = smooth((f - TING + 34) / 30)  # large wings draw together into the logo
    return {
        "x": -driven(f), "up": rising(f), "dark": smooth((f - SLOW + 4) / 20),
        "wide": 1.0 + 0.45 * (1 - fold) * smooth((f - WINGS) / 30),
        "flat": fold,
    }  # fmt: skip


def wing_place(t: dict, k: int, side: int, raised: float, extra=None):
    """Puts the drawing's plane before the front wheels, larger, folded back and turned about its shoulder at first."""
    root = np.array(onto(*SPINES[k][0]))
    root[0] *= -side
    c, s = math.cos(side * raised), math.sin(side * raised)
    back = (1 - t["flat"]) * (10 + 5 * k)

    def place_(high, y, z):
        y, z = (y - root[0]), (z - root[1])
        y, z = c * y - s * z, s * y + c * z
        far = math.hypot(y, z)
        w = t["wide"]
        p = np.array((-14.4 - high + (1 - t["flat"]) * (0.0042 * (far * w) ** 1.7) + back * 0.25, root[0] * (1 + 0.12 * (w - 1)) + y * w, root[1] * (1 + 0.05 * (w - 1)) + z * w))
        if extra is not None:
            p = extra(p)
        return p[0] + t["x"], p[1], p[2] + t["up"]

    return place_


def falling(f: float):
    """The feather of films A and B. It rocks as real ones do: wide and slow at first, then it finds its place."""
    u = min(1.0, max(0.0, (f - LAST - 3) / (TING - LAST - 3)))
    left = (1 - u) ** 1.35
    swing = math.sin(9.2 * (1 - u) ** 1.2) * left
    middle = np.array((-14.4, 0, 0))
    side, k = MISSING
    y, z = onto(*FEATHERS[k]["mid"][STEPS // 2])
    middle[1:] = -side * y, z
    turn = Matrix.Rotation(1.5 * swing + 0.5 * left, 3, "X") @ Matrix.Rotation(1.15 * left * math.cos(7 * u), 3, "Y") @ Matrix.Rotation(0.9 * swing, 3, "Z")

    def extra(p):
        q = turn @ Vector(p - middle) + Vector(middle) + Vector((-34 * left, 26 * swing, 74 * left))
        return np.array(q)

    return extra


def wind(f: float) -> None:
    t = take(f)
    x = t["x"]
    dark = t["dark"]
    track(f, 1 - dark, x)
    made = smooth((f - WINGS) / 46)
    # The lines of air. Each turns into the shaft of one feather, root first, and is gone when the feather is there.
    lines, fast = streams(42)
    seen = smooth((f + 4) / 12)
    points, faces, own = [], [], []
    pick = np.random.default_rng(3)
    clock = driven(f) * 0.9 + 3.2 * f  # the light on them runs on even when the car hardly moves
    left_first = np.argsort(lines[:, 30, 1])
    for n, i in enumerate(left_first):
        # seen from the front, +y lies on our left... so the right wing takes what flows at -y
        side = 1 if lines[i, 30, 1] < 0 else -1
        k = (0, 1, 0, 2, 3, 0, 4, 1, 5, 2)[n % 10]
        line = lines[i]
        bright, late = pick.uniform(0.35, 1.0), pick.uniform(0, 14) + 3 * k
        s = np.linspace(0, 1, 150)
        fine = np.stack([np.interp(s, np.linspace(0, 1, 64), line[:, c]) for c in range(3)], 1)
        v = np.interp(s, np.linspace(0, 1, 64), fast[i])
        far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))]
        beat = 0.5 + 0.5 * np.sin((far - clock * (0.8 + 0.4 * bright)) / (17 + 9 * bright) + 6 * i)
        lit = (0.10 + 0.9 * beat**5) * bright * (0.4 + 0.9 * v) * seen
        fine = fine + np.array((x, 0, t["up"] * 0.5))
        m = (f - WINGS + 16 - late) / 30
        if m > 0:
            place_ = wing_place(t, k, side, raised(f, k))
            mid = FEATHERS[k]["mid"]
            goal = []
            for w in s:
                a = min(STEPS - 2, int(w * (STEPS - 1)))
                q = mid[a] + (mid[a + 1] - mid[a]) * (w * (STEPS - 1) - a)
                y, z = onto(*q)
                goal.append(place_(2.6 + pick.uniform(-0.3, 0.3), -side * y, z))
            goal = np.array(goal)
            go = np.array([smooth(m * 1.5 - 0.5 * w) for w in s])[:, None]  # the root arrives first
            bow = np.sin(np.pi * go) * np.array((0, -side * 16.0, 10.0))
            fine = fine * (1 - go) + goal * go + bow
            lit = lit * (1 - 0.0 * go[:, 0]) + 0.5 * go[:, 0]
            lit *= 1 - smooth((m - 1.15) / 0.7)
        if lit.max() > 0.02:
            lit = lit * (1 - 0.85 * np.array([smooth((q - 168) / 60) for q in (fine[:, 0] - x)]) * (1 if m <= 0 else 0))
            ribbon(fine, lit, 0.42 - 0.16 * min(1.0, max(0.0, m)), points, faces, own)
    if points:
        mesh_of("wind", points, faces, shining(9), {"own": own}, group("wings"))
    # The feathers grow around their lines.
    look = gold("feather gold", 0.0)
    for side in (1, -1):
        for k in range(6):
            begin = WINGS + 2 + 5.0 * k + (2 if side < 0 else 0)
            age = (f - begin) / 24
            lost = (side, k) == MISSING
            if age <= 0 and not lost:
                continue
            if lost:
                if f < LAST + 3:
                    continue
                place_ = wing_place(t, k, side, 0.0, falling(f) if f < TING else None)
                feather(k, side, 1.0, 1.0, place_, look, 0.10 * (1 - smooth((f - TING) / 8)))
                continue
            open_ = settle(max(0.0, age - 0.35) * 0.9)
            feather(k, side, open_, min(1.0, 1.25 * smooth(age * 0.95)), wing_place(t, k, side, raised(f, k)), look,
                    1.1 * (1 - smooth((age - 0.35) / 0.7)), 1 - 0.45 * t["flat"])
    flash = math.exp(-max(0.0, f - TING) / 5) if f >= TING else 0.0
    flat = wing_place({**t, "wide": 1.0, "flat": 1.0}, 0, 1, 0.0)
    emblem(smooth((f - TING + 5) / 17) * 1.4, flat, gold("logo gold", 0.05 + 0.5 * flash, 0.2), 0.0)
    light(f, t, made, flash)


def raised(f: float, k: int) -> float:
    """How far the wing still hangs: it comes up from below, the outer feathers a little later, and too far."""
    u = settle((f - WINGS - 6 - 3.2 * k) / 40)
    once = math.sin(math.pi * min(1.0, max(0.0, (f - TING - 4) / 28)))  # the wings breathe
    return (1 - u) * -1.25 + 0.035 * once


def light(f: float, t: dict, made: float, flash: float) -> None:
    """Until time slows: the lamps of the track. After that only what the wind gives."""
    x, dark = t["x"], t["dark"]
    u = smooth((f - SWING + 6) / 52)
    glow = 0.55 + 0.45 * math.sin(f / 9.0)
    own = (0.35 + 0.65 * smooth((f - SLOW) / 24)) * (1 - 0.35 * smooth((f - TING + 20) / 24))
    # From the side: a warm line along the flank, a cold one behind, as the lines of air lie there.
    if u < 1:
        lamp((x + 40, -190, 95), (x + 45, -14, 24), (260, 34), 5.5 * own * (1 - u), (1.0, 0.70, 0.36), car_only=True, hard=1)
        lamp((x + 60, -150, 14), (x + 60, -16, 16), (220, 6), 11 * own * (1 - u) * (0.8 + 0.2 * glow), (1.0, 0.66, 0.30), only=True)
        lamp((x + 60, 130, 120), (x + 60, 0, 40), (260, 16), 9 * own * (1 - u), COLD, only=True)
        lamp((x + 0, -90, 40), (x, -33, 14), (30, 20), 26 * own * (1 - u), (1.0, 0.72, 0.4), car_only=True)
    # From the front: the wings are the light. Edges from behind, a soft warm sheet from each side.
    if u > 0:
        still = 1 - 0.90 * smooth((f - TING + 14) / 22)  # the car sinks into the dark, the logo stays
        for s in (-1, 1):
            lamp((x + 90, s * 120, 90), (x + 30, s * 10, 26), (60, 90), 15 * u * own * still, (1.0, 0.66, 0.32), car_only=True)
            lamp((x - 120, s * 150, 60), (x - 10, s * 20, 20), (40, 120), 3.6 * u * own * still, (1.0, 0.72, 0.42) if s < 0 else (0.62, 0.78, 1.0), car_only=True)
        lamp((x + 170, 0, 130), (x + 60, 0, 44), (150, 12), 16 * u * still, COLD, only=True)
        lamp((x - 90, 0, 6), (x - 20, 0, 10), (120, 5), 8 * u * own * still, (1.0, 0.70, 0.36), only=True)
        # The gold of the wings has large things to mirror: warm above us, cold below, and a line that wanders.
        both = [((x - 260, -110, 190), (230, 90), 9.5, (1.0, 0.84, 0.60)), ((x - 230, 190, 40), (60, 170), 9.0, (0.60, 0.77, 1.0)),
                ((x - 210, -60 + 1.1 * (f - WINGS), 120), (14, 190), 9.0 + 14 * flash, WHITE), ((x + 60, 0, 140), (190, 60), 9.0, (1.0, 0.7, 0.4))]  # fmt: skip
        both.append(((x - 330, 0, 78), (300, 190), 1.5 + 0.35 * smooth((f - TING + 16) / 16), (1.0, 0.74, 0.42)))  # what faces us mirrors what is behind us
        for where, size, power, colour in both:
            o = lamp(where, (x - 14, 0, 36), size, power * max(made, 0.15 if u > 0.8 else 0), colour)
            o.light_linking.receiver_collection = group("wings")
    if made > 0 or f > SLOW:  # what the shining air throws on the floor
        o = lamp((x + 10 - 40 * u, 0, 70), (x + 10 - 60 * u, 0, 0), (150, 120), (0.7 + 2.0 * made * (1 - 0.6 * t["flat"])) * dark, (1.0, 0.60, 0.24))
        o.visible_glossy = False
    if flash > 0.02:
        GLINTS.append(((x - 14.9 - MIDDLE, 0, onto(351, 400)[1] + t["up"]), 0.55 * flash, "star"))
    kit.dust(tuple(Vector(eye_wind(f)[0]) - Vector((MIDDLE, 0, 0))), (x - MIDDLE, 0, 30), f / 60, 60, 0.35, 1.4, 0.04)


# --- the track --------------------------------------------------------------------------------------


def track(f: float, power: float, x: float) -> None:
    """Twenty metres of plain dark track with a thread along its middle, thin lamps over it, and one white line."""
    line = plain("track line", (0.5, 0.5, 0.48), 0.5)
    thread = plain("thread", (0.6, 0.6, 0.6), 0.3, metallic=0.6)
    side = plain("kerb", (0.02, 0.022, 0.026), 0.42)
    first, last = x - 2600, x + 1500
    for s in (-1, 1):
        kit.box((first - MIDDLE, s * 86 - 1.2, 0), (last - MIDDLE, s * 86 + 1.2, 0.15), line)
        kit.box((first - MIDDLE, s * 118 - 7, 0), (last - MIDDLE, s * 118 + 7, 11), side)
    kit.box((first - MIDDLE, -0.12, 1.9), (last - MIDDLE, 0.12, 2.1), thread)
    for k in range(-14, 16):  # a mark every so often, so that one sees how fast
        a = 420 * k - (420 * math.floor(-x / 420))
        kit.box((a - 1.5 - MIDDLE, -118, 0), (a + 1.5 - MIDDLE, -100, 0.14), line)
        kit.box((a - 1.5 - MIDDLE, 100, 0), (a + 1.5 - MIDDLE, 118, 0.14), line)
        if power > 0.01:
            for s in (-1, 1):
                kit.shine((a - 60 - MIDDLE, s * 150 - 1.5, 172), (a + 60 - MIDDLE, s * 150 + 1.5, 176), 22 * power, 1.0, (0.86, 0.94, 1.0))
                o = lamp((a, s * 150, 170), (a, 0, 0), (120, 6), 34 * power, (0.8, 0.9, 1.0))
                o.data.cycles.max_bounces = 1
    if -x > END - 900:  # the finish: a thin light that lies across the track
        near = 0.25 + 0.75 * power + 0.8 * math.exp(-max(0.0, f - SLOW) / 20)
        near *= 1 - smooth((f - SWING - 10) / 40)
        if near > 0.01:
            kit.shine((-LINE - 0.5 - MIDDLE, -118, 0.1), (-LINE + 0.5 - MIDDLE, 118, 0.7), 14 * near, 1.0, (0.95, 0.98, 1.0))


# --- the start --------------------------------------------------------------------------------------


def cloud(where, radius: float, dense: float, age: float, flat=0.7, seed=0.0, torn=0.45) -> None:
    """Cold white gas: a ball of slow rolls, thick in the middle, torn at its edge. It is drawn, not solved."""
    look = bpy.data.materials.new("gas")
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

    here = node("TexCoord").outputs["Object"]  # from -1 to 1 inside the ball
    far = node("VectorMath", here, operation="LENGTH").outputs["Value"]
    roll = node("TexNoise", node("VectorMath", here, (seed, seed * 0.7, -0.05 * age), operation="ADD").outputs[0], noise_dimensions="3D")
    for word, value in (("Scale", 1.7), ("Detail", 6.0), ("Roughness", 0.58), ("Distortion", 0.5)):
        roll.inputs[word].default_value = value
    edge = node("Math", far, node("Math", roll.outputs[0], 1.25, operation="MULTIPLY").outputs[0], operation="ADD").outputs[0]
    body_ = node("MapRange", edge, 1.0 + torn, 1.0 - 0.1, 0.0, 1.0, interpolation_type="SMOOTHSTEP").outputs[0]
    much = node("Math", body_, dense, operation="MULTIPLY").outputs[0]
    gas = node("VolumePrincipled")
    gas.inputs["Color"].default_value, gas.inputs["Anisotropy"].default_value = (0.92, 0.96, 1.0, 1), 0.3
    tree.links.new(much, gas.inputs["Density"])
    out = node("OutputMaterial")
    tree.links.new(gas.outputs[0], out.inputs["Volume"])
    bpy.ops.mesh.primitive_cube_add(size=2, location=spot(where))
    o = bpy.context.object
    o.scale = (radius * SCALE, radius * SCALE, radius * flat * SCALE)
    o.data.materials.append(look)


STRIKE = round(BEAT)  # the pin falls on the first beat


def kicked(f: float) -> Vector:
    """The blow goes through the camera: five frames, each weaker and the other way."""
    k = f - STRIKE
    if not 0 <= k < 6:
        return Vector((0, 0, 0))
    steps = (1.0, -0.6, 0.35, -0.15, 0.05, 0.0, 0.0)
    return Vector((2.0, -1.1, 0.8)) * (steps[int(k)] + (steps[int(k) + 1] - steps[int(k)]) * (k % 1))


def eye_pin(f):
    k = kicked(f)
    return Vector((187 - 0.12 * f, -46, 41)) + k, Vector((153.4, 0, 31.2)) + k * 0.6, 85, 9, (150.5, -1, 31.4)


def pin(f: float) -> None:
    """A steel point, a hair from the foil. It trembles, draws back, strikes."""
    if f < STRIKE - 5:
        tip = 151.2 + 0.05 * kit.sway(f / FPS * 9, 5)
    elif f < STRIKE - 1:
        tip = 151.2 + 2.6 * smooth((f - STRIKE + 5) / 3.4)
    else:
        tip = 153.8 - 7.6 * min(1.0, max(0.0, f - STRIKE + 1))
    bright, dark = metal.steel(), plain("gate", (0.018, 0.019, 0.022), 0.35, metallic=0.7)
    b = kit.BORE
    kit.tube((tip + 5 - MIDDLE, 0, b), (tip + 60 - MIDDLE, 0, b), 1.15, bright)
    points, faces = [], []
    for i, (x, r) in enumerate(((0, 0.05), (0.5, 0.24), (5.2, 1.15))):
        points += [(tip + x, r * math.cos(q * math.tau / 32), b + r * math.sin(q * math.tau / 32)) for q in range(32)]
        if i:
            faces += [(32 * i - 32 + q, 32 * i - 32 + (q + 1) % 32, 32 * i + (q + 1) % 32, 32 * i + q) for q in range(32)]
    mesh_of("point", points, faces, bright)
    kit.tube((172 - MIDDLE, 0, b), (196 - MIDDLE, 0, b), 6.5, bright)
    kit.tube((169 - MIDDLE, 0, b), (172.5 - MIDDLE, 0, b), 3.4, bright)
    kit.box((178 - MIDDLE, -32, 0), (212 - MIDDLE, 32, 58), dark)
    lamp((150, -60, 92), (155, 0, 31), (70, 10), 26, WHITE)
    lamp((205, -80, 60), (160, 0, 31), (10, 60), 22, COLD)
    lamp((95, -60, 52), (150, 0, 31), (30, 50), 9, WARM)
    lamp((185, 70, 80), (158, 0, 33), (60, 8), 40, (0.7, 0.85, 1.0))
    k = f - STRIKE
    if k >= 0:  # out of the hole: first a needle of white, then everything
        lamp((168, 30, 62), (154, 0, 31), (30, 30), 420, (0.88, 0.94, 1.0))
        lamp((150, -40, 70), (154, 0, 31), (40, 20), 160, (0.95, 0.97, 1.0))
        for n in range(3):
            r = (2.2 + 1.6 * n) * (1 + 0.95 * k)
            cloud((151 + 0.75 * r * (0.6 + 0.4 * n), (-1) ** n * 0.25 * r, b + 0.22 * r * n), r, 22 / (1 + 0.5 * k), k, 0.95, 3.7 * n, 0.55)
        GLINTS.append(((0, 0, 0), 0.94 * smooth((k - 2.2) / 5.5), "white"))


def gone_by(f: float) -> float:
    return 26 + 7 * f + 1.55 * f * f


def eye_gone(f):
    return (330, -21, 12.5 + 0.05 * f), (60 - 0.6 * gone_by(f), -4, 23), 35, 5, (156 - gone_by(f), 0, 25)


def gone(f: float) -> None:
    """Behind it. The white thins out, and in it the car is already small."""
    track(f, 1.0, -gone_by(f))
    for n, side in enumerate((-1, 1, -1)):  # it rolls away to both sides and leaves the middle free
        cloud((130 - 60 * n, side * (34 + 3.6 * f), 16 + 4 * n + 0.6 * f), 44 + 12 * n + 3.0 * f, 1.5 * math.exp(-f / 14), f, 0.6, 1.3 * n, 0.6)
    lamp((-30 - gone_by(f), 0, 90), (150 - gone_by(f), 0, 20), (120, 60), 26, (0.8, 0.9, 1.0), car_only=True)
    lamp((240 - gone_by(f), 0, 90), (150 - gone_by(f), 0, 30), (110, 50), 14, (0.95, 0.97, 1.0), car_only=True)
    lamp((-40, 60, 190), (110, 0, 10), (200, 90), 85, (0.78, 0.89, 1.0)).visible_glossy = False
    lamp((300 - gone_by(f), -60, 60), (150 - gone_by(f), 0, 28), (40, 60), 12, WARM, car_only=True)
    GLINTS.append(((0, 0, 0), 0.92 * (1 - smooth((f + 2) / 17)) ** 1.6, "white"))


def ridden(f: float) -> float:
    return 24 * f + 0.62 * f * f


def eye_beside(f):
    x = -ridden(f)
    return (x - 82 + 0.12 * f, -86, 18), (x + 40, -16, 19), 22, 5, (x - 6, -33, 15)


def beside(f: float) -> None:
    """Bolted to the car. What passes over the gold tells how fast it is, not the wheel."""
    x = -ridden(f)
    track(f, 1.0, x)
    lamp((x - 20, -170, 60), (x + 30, -16, 20), (160, 14), 9, COLD, only=True)
    lamp((x + 40, -120, 8), (x + 40, -20, 14), (200, 6), 9, WARM, only=True)
    lamp((x - 60, -90, 46), (x, -33, 14), (26, 30), 22, (0.8, 0.9, 1.0), car_only=True)


def over_at(f: float) -> float:
    return -330 + 66 * f


def eye_over(f):
    return (0, -9.5, 1.75), (-240, -6, 26), 21, 13, (min(-60, 150 - over_at(f)), 0, 20)


def over(f: float) -> None:
    """We lie on the track. It goes over us, and is gone."""
    x = -over_at(f)
    track(f, 1.0, 0.0)
    lamp((x - 60, -80, 4), (x + 60, 0, 12), (200, 5), 10, WARM, only=True)
    lamp((x + 220, 30, 60), (x + 150, 0, 30), (60, 60), 14, WARM, car_only=True)
    if x < 0:  # what it leaves behind
        for n in range(3):
            cloud((x + 190 + 90 * n, 0, 24 + 4 * n), 20 + 16 * n, 1.6 / (1 + n), f, 0.7, 2.1 * n + 0.1 * f)


# --- five names -------------------------------------------------------------------------------------

TEAM = ("JAINAM", "SIDDHANT", "VEVAAN", "ANSHUL", "ADITYA")
HOLD = COUNT["wind"] - 1


def eye_five(f):
    eye, look, lens, stop, focus = eye_wind(HOLD + min(f, 6) * 0.3)
    u = smooth(f / 34)
    move = Vector((0, 25 * u, 2.5 * u))
    return Vector(eye) + move, Vector(look) + move, lens, stop, focus


def five(f: float) -> None:
    """Each name lies beside one feather of the left wing. Its twin on the right glows with it."""
    from works import letters

    t = take(HOLD)
    t["up"], g = rising(HOLD), HOLD + 1 + f
    look, bright = gold("feather gold"), gold("logo gold", 0.05, 0.2)
    when = [k * 0.75 * BEAT for k in range(5)]
    for side in (1, -1):
        for k in range(6):
            hot = 0.0
            if k:
                age = f - when[k - 1]
                hot = 0.9 * math.exp(-age / 13) * min(1.0, age / 2 + 0.3) + 0.10 if age >= 0 else 0.0
            feather(k, side, 1.0, 1.0, wing_place(t, k, side, 0.0), look, hot, 0.55)
    flat = wing_place({**t, "wide": 1.0, "flat": 1.0}, 0, 1, 0.0)
    emblem(1.4, flat, bright)
    chars, tall = letters(), 3.7
    for k, name in enumerate(TEAM):
        done = (f - when[k]) / 13
        if done <= 0:
            continue
        done = 1 - (1 - min(1.0, done)) ** 1.4
        tip = FEATHERS[k + 1]["mid"][-1]
        y0, z0 = onto(*tip)
        right = abs(y0) + 6.5  # it ends a little before the feather
        width = (sum(chars[c][0] + 24 for c in name) - 24) * tall / 100
        cursor, points, faces, own = 0.0, [], [], []
        strokes = []
        for c in name:
            wide, parts = chars[c]
            strokes += [(w * tall, [((x + cursor) * tall / 100, y * tall / 100) for x, y in way]) for w, way in parts]
            cursor += wide + 24
        left = done * len(strokes)
        for n, (w, way) in enumerate(strokes):
            part = min(1.0, left - n)
            if part <= 0:
                break
            q = np.array(way, float)
            if len(q) == 2:
                q = np.linspace(q[0], q[1], 8)
            q = q[: max(2, math.ceil(len(q) * part))]
            along = np.gradient(q, axis=0)
            along /= np.maximum(1e-6, np.linalg.norm(along, axis=1))[:, None]
            first = len(points)
            for i, (p, d) in enumerate(zip(q, along, strict=True)):
                half = max(0.10, 0.55 * w)
                for e, high in ((-1, 0.0), (0, 0.20 + 0.3 * half), (1, 0.0)):
                    a, b = p[0] - d[1] * half * e, p[1] + d[0] * half * e
                    points.append(flat(0.35 + high, right + width - a, z0 - tall / 2 + b))
                    own.append(1.7 * math.exp(-(f - when[k]) / 16) + 0.06)
                if i:
                    b = first + 3 * i
                    faces += [(b - 3 + e, b - 2 + e, b + 1 + e, b + e) for e in range(2)]
        mesh_of("name", points, faces, bright, {"own": own}, group("wings"))
    light(HOLD, t, 1.0, 0.0)
    track(HOLD, 0.0, t["x"])
    if f > 55:
        GLINTS.append(((0, 0, 0), 1 - 0.9 * smooth((f - 55) / 10), "level"))


# --- the desk ---------------------------------------------------------------------------------------

GRIP = (88.0, 0.0, 24.0)  # where the hand holds it: the back behind the halo
DESK, REACH = 0.27, (0.05, 0.46)  # in the figure's own metres: how high the desk is, and where that place lies on it
DOWN, FREE = 1.30, 2.05  # seconds: it stands, and the hand lets go


def carried(seconds: float) -> tuple[float, float]:
    """How high the car still hangs (mm) and how far its nose points down (radians)."""
    u = min(1.0, max(0.0, seconds / DOWN))
    u = u * u * u * (u * (6 * u - 15) + 10)
    return 92 * (1 - u), math.radians(6.5) * (1 - smooth((seconds - 0.55) / (DOWN - 0.45)))


def eye_desk(f):
    u = f / 98
    return (4 + 14 * u, -352 + 26 * u, 146 - 14 * u), (60, 6, 25 + 38 * (1 - smooth(f / 40))), 38, 4.5, (40, -26, 22)


def desk(f: float) -> None:
    """It was never five metres long. A gloved hand puts it down on its own drawing, and lets go."""
    sys.path[:0] = [str(HERE / "nvidia"), str(HERE / "leon")]
    import desk as leons
    import operate
    from operate import Bar, Body, Plan, Target, mount

    big = bpy.data.objects.new("real size", None)  # everything here is made in metres; our car is 25 times as large
    bpy.context.scene.collection.objects.link(big)
    big.scale = (25, 25, 25)
    big.location = spot((0, 0, 0))
    things = bpy.data.collections.new("desk")
    bpy.context.scene.collection.children.link(things)

    # --- the person: NVIDIA's operator, in our black and gold
    rate, seconds = 48, COUNT["desk"] / FPS
    n = int(seconds * rate) + 1
    person = Body(stature=1.78, build=-0.1, recline=-3, cover="gloves")
    mounts = []
    for i in range(n):
        high, nose = carried(i / rate)
        c, s_ = math.cos(nose), math.sin(nose)
        x, z = GRIP[0] * c + GRIP[2] * s_, -GRIP[0] * -s_ + GRIP[2] * c  # it turns about its front axle
        mounts.append(mount((REACH[0] - (x - GRIP[0]) / 1000, REACH[1], DESK + (z + high) / 1000), (c, 0, -s_)))
    held = Target("car", Bar(0.0225, 0.055), np.stack(mounts))
    away = Target("away", Bar(0.020, 0.06), mount((0.27, 0.36, DESK + 0.25), (1, 0.25, 0.1)))
    rest = Target("rest", Bar(0.020, 0.05), mount((-0.34, 0.20, DESK + 0.05), (1, 0, 0)))
    plan = Plan(person, rate, steps=n)
    plan.hold("R", held)
    plan.hold("R", away, t=FREE, seconds=1.5)
    plan.hold("L", rest)
    motion = plan.solve(hands="allow", strict=False)
    man = operate.figure("man", body=person, head="cap", harness=False, leather=True, glove=(0.010, 0.010, 0.011), palm=(0.009, 0.009, 0.010),
                         thread=(0.55, 0.33, 0.09), suit=(0.012, 0.013, 0.016), second=(0.42, 0.24, 0.06), worn=0.5, seed=4,
                         detail={"suit": 0.5, "gloves": 1.0, "head": 0.25}, patches=False)  # fmt: skip
    man.bake(motion, fps=FPS, first_frame=1, quiet=True)
    # From the figure's metres to ours: it sits on the other side and looks at us.
    man.root.parent = big
    man.root.rotation_mode = "XYZ"
    man.root.rotation_euler = (0, 0, math.pi)
    man.root.location = ((GRIP[0] + REACH[0] * 1000) / 1000, REACH[1], -DESK)
    for part in man.parts.values():  # one rounding is enough at this distance, and saves gigabytes
        for m in part.modifiers:
            if m.type == "SUBSURF":
                m.render_levels = m.levels = 1

    # --- the desk: Leon's walnut and pencils, our drawing
    top = leons.box("top", (1.7, 0.95, 0.045), loc=(0.10, 0.12, -0.0232), coll=things, bev=0.004, seg=3)
    leons.set_mat(top, leons.mat_walnut())
    top.parent = big
    points, faces, uv, nx, ny = [], [], [], 42, 30
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            corner = max(0.0, u - 0.86) / 0.14 * max(0.0, v - 0.80) / 0.20  # one corner does not lie flat
            points.append(((u * 420 - 108) / 1000, (118 - 297 * (1 - v)) / 1000, 0.00012 + 0.016 * corner**1.5))
            uv.append((u, v))
            if i and j:
                k = j * (nx + 1) + i
                faces.append((k - nx - 2, k - nx - 1, k, k - 1))
    mesh = bpy.data.meshes.new("sheet")
    mesh.from_pydata(points, [], faces)
    mesh.shade_smooth()
    layer = mesh.uv_layers.new(name="uv")
    for loop in mesh.loops:
        layer.data[loop.index].uv = uv[loop.vertex_index]
    paper = bpy.data.materials.new("blueprint")
    tree, body = paper.node_tree, paper.node_tree.nodes["Principled BSDF"]
    image = tree.nodes.new("ShaderNodeTexImage")
    image.image = bpy.data.images.load(str(HERE / "blueprint.png"))
    image.image.colorspace_settings.name = "Non-Color"
    stain = tree.nodes.new("ShaderNodeTexNoise")
    stain.inputs["Scale"].default_value, stain.inputs["Detail"].default_value = 9, 6
    tree.links.new(tree.nodes.new("ShaderNodeTexCoord").outputs["Object"], stain.inputs["Vector"])
    ground = tree.nodes.new("ShaderNodeMixRGB")
    ground.inputs[1].default_value, ground.inputs[2].default_value = (0.0035, 0.014, 0.055, 1), (0.007, 0.024, 0.082, 1)
    tree.links.new(stain.outputs[0], ground.inputs[0])
    ink = tree.nodes.new("ShaderNodeMixRGB")
    ink.inputs[2].default_value = (0.50, 0.58, 0.68, 1)
    tree.links.new(image.outputs[0], ink.inputs[0])
    tree.links.new(ground.outputs[0], ink.inputs[1])
    tree.links.new(ink.outputs[0], body.inputs["Base Color"])
    body.inputs["Roughness"].default_value, body.inputs["Specular IOR Level"].default_value = 0.72, 0.25
    mesh.materials.append(paper)
    sheet = bpy.data.objects.new("sheet", mesh)
    things.objects.link(sheet)
    sheet.parent = big
    mats = (leons.mat_cedar(), leons.mat_graphite(), metal.steel(), plain("eraser", (0.5, 0.2, 0.18), 0.85))
    for k, (x, y, turn, colour) in enumerate(((0.262, -0.105, 0.42, (0.62, 0.36, 0.04)), (0.300, -0.062, 0.62, (0.02, 0.02, 0.022)))):
        pencil = leons.make_pencil(f"pencil{k}", colour, 0.150 - 0.022 * k, things, k == 0, True, mats)
        pencil.parent = big
        pencil.location, pencil.rotation_euler = (x, y, 0.0036), (0.3 * k, 0, turn + math.pi)

    # --- one lamp over the desk, a cold window far away
    main = lamp((-150, -90, 420), (60, -20, 0), (80, 80), 150, (1.0, 0.78, 0.52))
    main.data.spread = math.radians(62)
    main.visible_glossy = False
    # The gold mirrors a warm sheet over us, a line along the shoulder, and a cold window at the nose.
    lamp((50, -260, 210), (60, 0, 24), (300, 130), 2.6, (1.0, 0.82, 0.58), car_only=True, hard=1)
    lamp((20, -40, 330), (60, 0, 30), (260, 60), 6.0, (1.0, 0.82, 0.58), only=True, hard=1)
    lamp((-260, -130, 80), (0, 0, 20), (50, 150), 5.0, (0.55, 0.74, 1.0), only=True)
    lamp((60, -230, 24), (60, -20, 14), (240, 8), 5.0, WARM, only=True)
    lamp((-60, -220, 60), (40, -33, 14), (60, 60), 7, (1.0, 0.86, 0.68), car_only=True)
    rim = lamp((120, 300, 300), (80, 60, 60), (200, 50), 30, (0.62, 0.78, 1.0))  # the edge of the hand
    rim.visible_glossy = False
    window = lamp((560, 460, 420), (120, 160, 120), (260, 300), 3.2, (0.40, 0.58, 1.0))
    window.visible_glossy = False
    lamp((-420, 420, 330), (60, 220, 150), (160, 200), 1.6, (0.45, 0.62, 1.0)).visible_glossy = False
    if f < 9:
        GLINTS.append(((0, 0, 0), 0.1 + 0.9 * smooth((f + 1) / 9), "level"))


# --- running it -------------------------------------------------------------------------------------

EYE = {"pin": eye_pin, "gone": eye_gone, "beside": eye_beside, "over": eye_over, "wind": eye_wind, "five": eye_five, "desk": eye_desk}
SHOTS = {"pin": pin, "gone": gone, "beside": beside, "over": over, "wind": wind, "five": five, "desk": desk}
SHUTTER = {"wind": 0.6, "gone": 0.6, "beside": 0.9, "over": 0.8, "pin": 0.4}


def car_at(shot: str, f: float) -> tuple[Vector, tuple, float]:
    """Where the car is (mm), how it is turned, and how far its wheels have rolled."""
    if shot == "wind":
        x = -driven(f)
        nod = math.radians(0.5) * math.exp(-(((f - 41) / 7) ** 2))
        return Vector((x, 0, rising(f) + shoot.SINKS)), (0, -nod, 0), x / 14.15
    if shot == "five":
        return Vector((-driven(HOLD), 0, rising(HOLD) + shoot.SINKS)), (0, 0, 0), -driven(HOLD) / 14.15
    if shot == "desk":
        high, nose = carried(f / FPS)
        return Vector((0, 0, high)), (0, -nose, 0), 0.4
    if shot in ("gone", "beside", "over"):
        x = -{"gone": gone_by, "beside": ridden, "over": over_at}[shot](f)
        up = 0.14 * kit.sway(f / FPS * 3, 61) if shot != "over" else 0.0
        return Vector((x, 0, up + shoot.SINKS)), (0, math.radians(0.4) * (shot == "gone"), 0), x / 14.15
    push = min(1.0, max(0.0, f - STRIKE)) * 0.5 * max(0.0, f - STRIKE) ** 1.6
    return Vector((-push, 0, shoot.SINKS)), (0, 0, 0), 0.0


def scene_of(shot: str, f: float, data: str, art: Path) -> None:
    """Builds one frame: the car, its places just before and after, the camera, and what the shot adds."""
    GLINTS.clear()
    MOVED.clear()
    kit.FALLEN[0] = 0.0
    metal.FAR[0] = True
    shoot.car(data, art, False)
    if shot != "desk":
        bpy.ops.mesh.primitive_plane_add(size=900)
        bpy.context.object.data.materials.append(metal.floor())
    shoot.plug()
    shoot.cartridge()
    for name in ("cartridge", "Cylinder"):
        o = bpy.data.objects[name]
        for home in tuple(o.users_collection):
            home.objects.unlink(o)
        group("car").objects.link(o)
    root, axles = shoot.rigged()
    shift = Vector((MIDDLE, 0, 0))
    eye, look, lens, stop, focus = EYE[shot](f)
    camera = kit.camera(Vector(eye) - shift, Vector(look) - shift, lens, stop, Vector(focus) - shift)
    SHOTS[shot](f)
    shutter = SHUTTER.get(shot, 0.5)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    riders = [o for o in group("wings").objects] if shot == "wind" else []
    homes = [(o, o.location.copy()) for o in riders]
    for part in (-0.5, -0.25, 0.0, 0.25, 0.5):
        now, key = f + part * shutter, 1 + part * shutter
        where, at_, *_ = EYE[shot](now)
        loose, tilt = LOOSE(shot, now)
        camera.location, turned = kit.place(Vector(where) - shift, Vector(at_) - shift, now / FPS, 9, loose, tilt)
        turned.make_compatible(camera.rotation_quaternion)
        camera.rotation_quaternion = turned
        camera.keyframe_insert("location", frame=key)
        camera.keyframe_insert("rotation_quaternion", frame=key)
        spot_, turn, rolled = car_at(shot, now)
        root.location, root.rotation_euler = spot_ * SCALE, turn
        root.keyframe_insert("location", frame=key)
        root.keyframe_insert("rotation_euler", frame=key)
        for axle in axles.values():
            axle.rotation_euler = (0, rolled, 0)
            axle.keyframe_insert("rotation_euler", frame=key)
        for o, home in homes:  # the wind travels with the car, or it would be a smear
            o.location = home + (spot_ - car_at(shot, f)[0]) * SCALE
            o.keyframe_insert("location", frame=key)
    if shot == "desk":  # the person is baked over the whole shot: here its curves are moved to our one frame
        for o in bpy.data.objects:
            data = o.animation_data
            if data and data.action and (o.name.startswith("man") or o.type == "ARMATURE"):
                shift_keys(data.action, -f)
        for block in (*bpy.data.shape_keys, *bpy.data.armatures):
            if block.animation_data and block.animation_data.action:
                shift_keys(block.animation_data.action, -f)
    for o in group("car").objects:
        o.cycles.motion_steps = 3
    scene = bpy.context.scene
    scene.render.use_motion_blur, scene.render.motion_blur_shutter = True, shutter
    scene.render.motion_blur_position = "CENTER"
    scene.frame_set(1)


MOVED: set[str] = set()


def shift_keys(action, by: float) -> None:
    if action.name in MOVED:
        return
    MOVED.add(action.name)
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.co.x += by
                        key.handle_left.x += by
                        key.handle_right.x += by
                    curve.update()


def LOOSE(shot: str, f: float) -> tuple[float, float]:
    """How the camera trembles: carried by a car at first, on a rail when time stands."""
    if shot == "wind":
        return 0.0022 * (1 - smooth((f - 30) / 14)) + 0.0004, 0.4 * (1 - smooth((f - 30) / 14))
    return {"beside": (0.0042, 0.9), "gone": (0.0014, 0.3), "over": (0.002, 0.3), "desk": (0.0009, 0.05), "five": (0.0004, 0.0)}.get(shot, (0.0006, 0.0))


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
        scene_of(a.shot, f, a.car, a.art)
        shoot.world(0.03)
        cycles(a.wide, a.samples, round(f * 997) % 9973)
        scene = bpy.context.scene
        scene.render.filepath = str(file)
        built = time.time()
        bpy.ops.render.render(write_still=True)
        file.with_suffix(".json").write_text(json.dumps(shoot.burned_in(scene)))
        print(f"{a.shot} at {f}: built in {built - begun:.1f} s, {time.time() - built:.1f} s")


if __name__ == "__main__":
    main()
