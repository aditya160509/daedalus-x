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
from mathutils import Matrix, Vector

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import cut
import kit
import lens as glass
import metal
import shoot
from kit import COLD, GLINTS, MIDDLE, SCALE, WARM, WHITE, group, plain
from works import cycles

FPS, BEAT = 24, 24 * 60 / 87.4
COUNT = cut.RACE | cut.EXTRA
GOLD = (1.0, 0.62, 0.22)
# The one take: when each part of it begins.
SLOW, SWING, WINGS, LAST, TING = (round(k * BEAT) for k in (2, 4, 7, 10, 12))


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
    for i, v in enumerate((0.3, 0.7, rough - 0.05, rough + 0.06), 1):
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
    count = int(long * 1.9)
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
            size = wide / math.sin(lean0) * (0.12 + 0.88 * young) * (1 - 0.07 * pick.random())
            thin = 0.5 * long / count * 0.86
            first = len(points)
            curl = pick.normal(0, 0.10)
            for q in range(6):
                v = q / 5
                way = d * math.cos(angle * (1 + 0.35 * v)) + n * math.sin(angle * (1 + 0.35 * v))
                w = thin * (1 - 0.72 * v**2)
                high = relief * (0.9 + 1.5 * math.sin(math.pi * u) ** 0.5 * (1 - v**1.6) - 0.55 * v + curl * v) + 0.22 * (i % 2) + 0.16 * pick.random()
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


def streams(count: int, seed=5, wake=False) -> tuple[np.ndarray, np.ndarray]:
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
    # Only lines that leave the car cleanly: those that wander behind it make a tangle.
    past = p[:, 1:, 0] > 95
    behind = np.where(past, np.linalg.norm(np.diff(p[..., 1:], axis=1), axis=2), 0).sum(1)
    if wake:  # those that go on behind it
        behind = behind / np.maximum(3, past.sum(1)) * 12 + 30 * (p[..., 0].max(1) < 185)
    turned = np.abs(np.diff(p[..., 2], 2, axis=1)).sum(1) + np.abs(np.diff(p[..., 1], 2, axis=1)).sum(1)
    near += 1.1 * behind + 1.4 * turned
    for i in np.argsort(near):
        q = p[i, ::6]
        if all(np.linalg.norm(q - p[j, ::6], axis=1).mean() > 6.0 for j in chosen):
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
    track(f, max(1 - dark, 0.13 * (1 - smooth((f - WINGS - 10) / 40))), x)
    made = smooth((f - WINGS) / 46)
    # The lines of air. Each turns into the shaft of one feather, root first, and is gone when the feather is there.
    lines, fast = streams(26)
    calm = smooth((f - SWING - 4) / 34)  # while we go round, each line becomes one long curve
    seen = smooth((f + 4) / 12)
    points, faces, own = [], [], []
    pick = np.random.default_rng(3)
    clock = driven(f) * 0.9 + 3.2 * f  # the light on them runs on even when the car hardly moves
    # Half of them flow on each side of the car, and each goes to the wing of its own side: the highest to the first
    # feather, the lowest to the last. So no line has to cross another.
    order = np.argsort(lines[:, 24:44, 1].mean(1))
    places_ = {}
    for side, ours in ((1, order[: len(order) // 2]), (-1, order[len(order) // 2 :])):
        for n, i in enumerate(sorted(ours, key=lambda i: -lines[i, 24:44, 2].mean())):
            places_[int(i)] = (side, min(5, n * 6 // len(ours)))
    for i in order:
        side, k = places_[int(i)]
        line = lines[i]
        bright, late = pick.uniform(0.35, 1.0), pick.uniform(0, 3) + 4 * k
        s = np.linspace(0, 1, 150)
        fine = np.stack([np.interp(s, np.linspace(0, 1, 64), line[:, c]) for c in range(3)], 1)
        v = np.interp(s, np.linspace(0, 1, 64), fast[i])
        if calm > 0:
            long = np.stack([np.polyval(np.polyfit(s, fine[:, c], 3), s) for c in range(3)], 1)
            long[:, 1] = side * -np.maximum(2.0, np.abs(long[:, 1]))  # and stays on its side
            long[:, 2] = np.maximum(3.0, long[:, 2])
            fine = fine * (1 - calm) + long * calm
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
            bow = np.sin(np.pi * go) * np.array((0, -side * 9.0, 4.0))
            fine = fine * (1 - go) + goal * go + bow
            lit = lit * (1 - 0.0 * go[:, 0]) + 0.5 * go[:, 0]
            lit *= 1 - smooth((m - 1.15) / 0.7)
        if lit.max() > 0.02:
            lit = lit * (1 - 0.85 * np.array([smooth((q - 168) / 60) for q in (fine[:, 0] - x)]) * (1 if m <= 0 else 0))
            ribbon(fine, lit, 0.42 - 0.16 * min(1.0, max(0.0, m)), points, faces, own)
    # A few more go on behind the car. They belong to its speed, and are gone before we stand in front of it.
    trail, quick = streams(12, 9, True)
    for i in range(len(trail)):
        if calm > 0.98:
            break
        s = np.linspace(0, 1, 150)
        fine = np.stack([np.interp(s, np.linspace(0, 1, 64), trail[i, :, c]) for c in range(3)], 1)
        far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))]
        beat = 0.5 + 0.5 * np.sin((far - clock) / 22 + 5 * i)
        lit = (0.10 + 0.8 * beat**5) * (0.4 + 0.8 * np.interp(s, np.linspace(0, 1, 64), quick[i])) * seen * (1 - calm)
        ribbon(fine + np.array((x, 0, t["up"] * 0.5)), lit, 0.36, points, faces, own)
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
        needle(k)
        GLINTS.append(((0, 0, 0), 0.94 * smooth((k - 3.0) / 5.0), "white"))


def needle(k: float) -> None:
    """Gas under pressure: for a moment it is as thin and hard as glass. Bits of ice fly in it."""
    b, points, faces = kit.BORE, [], []
    long = min(46.0, 16.0 * (k + 0.6))
    for i in range(12):
        u = i / 11
        r = (0.55 + 5.2 * u**1.5) * (1 + 0.10 * math.sin(9 * u + 2.7 * k)) * (1 if i < 11 else 0.02)
        points += [(150.4 + long * u, r * math.cos(q * math.tau / 20), b + r * math.sin(q * math.tau / 20)) for q in range(20)]
        if i:
            faces += [(20 * i - 20 + q, 20 * i - 20 + (q + 1) % 20, 20 * i + (q + 1) % 20, 20 * i + q) for q in range(20)]
    look = plain("needle", (0.9, 0.95, 1.0), 0.6, glow=5.0 * math.exp(-k / 5))
    look.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.62
    mesh_of("needle", points, faces, look)
    ice(np.array((151.0, 0, b)), np.array((1.0, 0, 0.05)), k, 220, 21, 0.33)


def ice(start, way, age: float, count: int, fast: float, wide: float, size=0.16) -> None:
    pick, points, faces = np.random.default_rng(12), [], []
    for _ in range(count):
        go = (way + pick.normal(0, wide, 3)) * fast * pick.uniform(0.25, 1.0)
        p = start + go * age * (0.6 + 0.4 * math.exp(-age / 8)) - (0, 0, 0.035 * age * age)
        if p[2] < 0.3:
            continue
        r, first = size * pick.uniform(0.4, 1.7), len(points)
        points += [p + np.array(q) * r for q in ((1, 0, 0), (-0.5, 0.9, 0), (-0.5, -0.9, 0.1), (0, 0, 1.3))]
        faces += [(first, first + 1, first + 3), (first + 1, first + 2, first + 3), (first + 2, first, first + 3), (first, first + 2, first + 1)]
    if points:
        mesh_of("ice", points, faces, plain("ice", (0.85, 0.93, 1.0), 0.12, glow=0.4)).data.shade_flat()


def gone_by(f: float) -> float:
    return 26 + 7 * f + 1.55 * f * f


def eye_gone(f):
    return (330, -21, 12.5 + 0.05 * f), (60 - 0.6 * gone_by(f), -4, 23), 35, 5, (156 - gone_by(f), 0, 25)


def gone(f: float) -> None:
    """Behind it. The white thins out, and in it the car is already small."""
    track(f, 1.0, -gone_by(f))
    for n, side in enumerate((-1, 1, -1)):  # it rolls away to both sides and leaves the middle free
        cloud((130 - 60 * n, side * (34 + 3.6 * f), 16 + 4 * n + 0.6 * f), 44 + 12 * n + 3.0 * f, 1.5 * math.exp(-f / 14), f, 0.6, 1.3 * n, 0.6)
    ice(np.array((150.0, 0, 26)), np.array((0.8, 0, 0.16)), f + 7, 260, 13, 0.42, 0.20)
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
WHEN: list = []  # pictures on which the five names come; version 3 lets them come together
FROM_LEFT = [False]  # the five lamps: as on a real gantry, version 3 begins at the left


def eye_five(f):
    eye, look, lens, stop, focus = eye_wind(HOLD + min(f, 6) * 0.3)
    u = smooth(f / 34)
    move = Vector((0, 27 * u, 1.0 * u))
    return Vector(eye) + move, Vector(look) + move, lens, stop, focus


def five(f: float) -> None:
    """Each name lies beside one feather of the left wing. Its twin on the right glows with it."""
    t = signed(f)
    light(HOLD, t, 1.0, 0.0)
    for o in list(group("car").objects):  # the car has done its part: what one sees is the logo
        o.hide_render = True
    track(HOLD, 0.0, t["x"])


def signed(f: float) -> dict:
    """The logo and the five names, as far as they are written."""
    from works import letters

    t = take(HOLD)
    t["up"] = rising(HOLD)
    look, bright = gold("feather gold"), gold("logo gold", 0.05, 0.2)
    when = WHEN or [k * 0.75 * BEAT for k in range(5)]
    for side in (1, -1):
        for k in range(6):
            hot = 0.0
            if k:
                age = f - when[k - 1]
                hot = 0.9 * math.exp(-age / 13) * min(1.0, age / 2 + 0.3) + 0.10 if age >= 0 else 0.0
            feather(k, side, 1.0, 1.0, wing_place(t, k, side, 0.0), look, hot, 0.55)
    flat = wing_place({**t, "wide": 1.0, "flat": 1.0}, 0, 1, 0.0)
    emblem(1.4, flat, bright)
    chars, tall = letters(), 5.6
    for k, name in enumerate(TEAM):
        done = (f - when[k]) / 13
        if done <= 0:
            continue
        done = 1 - (1 - min(1.0, done)) ** 1.4
        right, z0 = 47.0, 51.0 - 8.6 * k  # a column of its own, as high as the wings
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
                half = max(0.13, 0.70 * w)
                for e, high in ((-1, 0.0), (0, 0.20 + 0.3 * half), (1, 0.0)):
                    a, b = p[0] - d[1] * half * e, p[1] + d[0] * half * e
                    points.append(flat(0.35 + high, right + width - a, z0 - tall / 2 + b))
                    own.append(1.7 * math.exp(-(f - when[k]) / 16) + 0.06)
                if i:
                    b = first + 3 * i
                    faces += [(b - 3 + e, b - 2 + e, b + 1 + e, b + e) for e in range(2)]
        mesh_of("name", points, faces, bright, {"own": own}, group("wings"))
    return t


# --- the desk ---------------------------------------------------------------------------------------

GRIP = (88.0, 0.0, 24.0)  # where the hand holds it: the back behind the halo
DESK, REACH = 0.27, (0.05, 0.46)  # in the figure's own metres: how high the desk is, and where that place lies on it
DOWN, FREE = 1.30, 2.05  # seconds: it stands, and the hand lets go


def carried(seconds: float) -> tuple[float, float]:
    """How high the car still hangs (mm) and how far its nose points down (radians)."""
    u = min(1.0, max(0.0, seconds / DOWN))
    u = u * u * u * (u * (6 * u - 15) + 10)
    return 92 * (1 - u), math.radians(6.5) * (1 - smooth((seconds - 0.55) / (DOWN - 0.45)))


TOLD = {"card": 0, "desk": 0, "low": COUNT["desk"], "off": COUNT["desk"] + COUNT["low"]}  # where each begins in the story of the hand
CARD, SMALL = (-52.0, 96.0), 0.40  # where the card lies, and how large the picture of the logo is on it
CLICK = round(BEAT / 2)  # frame of `off` in which the lamp goes out
LAMP = (232.0, 196.0)


def on_card(p) -> Vector:
    """From the plane of the logo (as the camera of `five` sees it at its end) to the card on the desk."""
    eye, look, *_ = eye_five(COUNT["five"] - 1)
    return Vector((CARD[0] - (p[1] - eye.y) * SMALL, CARD[1] + (p[2] - eye.z) * SMALL, 0.45 + max(0.0, (-driven(HOLD) - 14.4 - p[0])) * SMALL * 0.35))


def eye_card(f):
    """The logo is printed. We fall back from it, and there is the whole desk."""
    u = f / (COUNT["card"] - 1)
    u = 1 - (1 - min(1.0, max(0.0, (u - 0.10) / 0.90))) ** 3.2
    eye, look, lens, *_ = eye_five(COUNT["five"] - 1)
    high = (eye - Vector((-driven(HOLD) - 14.4, eye.y, eye.z))).length * SMALL
    first, last = Vector((CARD[0], CARD[1] - 0.6, high)), Vector((34, -330, 236))
    where = first.lerp(last, u) + Vector((0, 0, 74)) * math.sin(math.pi * min(1.0, u)) * (1 - u)
    return where, Vector((CARD[0], CARD[1], 0)).lerp(Vector((52, 26, 4)), smooth(u * 1.05)), lens + (30 - lens) * u, 6 + 3 * u, Vector((CARD[0], CARD[1], 0)).lerp(Vector((20, 40, 0)), u)


def eye_desk(f):
    u = f / 98
    return (4 + 14 * u, -352 + 26 * u, 146 - 14 * u), (60, 6, 25 + 38 * (1 - smooth(f / 40))), 38, 4.5, (40, -26, 22)


def eye_low(f):
    """A hand's breadth over the desk. The lines run away under us like a track, and the car is as large as in the dream."""
    u = min(1.0, max(0.0, f / (COUNT["low"] - 1)))
    u = 1 - (1 - u) ** 2.6
    x = -560 + (-139 + 560) * u
    eye = Vector((x, -92 + 38 * smooth(u) + 14 * math.sin(3.1 * u), 13.5 + 5 * math.sin(math.pi * u)))
    look = Vector((x + 220, -70 * (1 - u), 11)).lerp(Vector((44, 3, 22)), smooth((u - 0.25) / 0.75))
    return eye, look, 26, 9, Vector((max(x + 150, -44), -20, 14))


def eye_off(f):
    eye, look, lens, stop, focus = eye_low(COUNT["low"] - 1)
    return Vector(eye) + Vector((0.10 * f, 0.03 * f, 0.01 * f)), look, lens, stop, focus


def desk(f: float, shot="desk") -> None:
    """It was never five metres long. A gloved hand puts it down on its own drawing, and lets go."""
    sys.path[:0] = [str(HERE / "nvidia"), str(HERE / "leon")]
    import desk as leons

    told = f + TOLD[shot]
    lit = 1.0 if shot != "off" or f < CLICK else 0.0
    big = bpy.data.objects.new("real size", None)  # everything here is made in metres; our car is 25 times as large
    bpy.context.scene.collection.objects.link(big)
    big.scale = (25, 25, 25)
    big.location = spot((0, 0, 0))
    things = bpy.data.collections.new("desk")
    bpy.context.scene.collection.children.link(things)
    if shot != "card":
        seated(big)
    laid(leons, big, things, lit)
    printed()
    if shot == "card":
        for o in group("car").objects:  # the hand brings it only after this
            o.hide_render = True
    glow(shot, f, told, lit)


def seated(big) -> None:
    import operate
    from operate import Bar, Body, Plan, Target, mount

    # --- the person: NVIDIA's operator, in our black and gold
    operate.plan.OPEN_S = 0.36  # it lets go of something small and precious, not of a tool
    rate, seconds = 48, (COUNT["desk"] + COUNT["low"] + COUNT["off"]) / FPS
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
    switch = Target("switch", Bar(0.020, 0.06), mount((REACH[0] - (LAMP[0] - 6 - GRIP[0]) / 1000, REACH[1] - (LAMP[1] - 14) / 1000, DESK + 0.176), (1, 0.25, 0.1)))
    plan.hold("R", switch, t=(COUNT["desk"] - 4) / FPS, seconds=1.7)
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


def laid(leons, big, things, lit: float) -> None:
    """The desk: walnut, cutting mat, pencils, books, magnifier, calipers and lamp of Leon Lin's Escapement, our drawing,
    and what lies about where a car like ours is built."""
    import random

    import desk_more as more

    def put(o, x, y, turn=0.0, z=0.0):  # mm of our car, degrees
        o.parent = big
        o.location, o.rotation_euler = (x / 1000, y / 1000, z / 1000), (o.rotation_euler.x, o.rotation_euler.y, math.radians(turn))
        return o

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
    rnd = random.Random(26)
    steel, dark = metal.steel(), plain("dark metal", (0.02, 0.02, 0.022), 0.4, metallic=0.6)
    brass = plain("CaseGold", (0.86, 0.58, 0.24), 0.26, metallic=1.0)
    brushed = leons.mat_steel_brushed()
    mats = (leons.mat_cedar(), leons.mat_graphite(), steel, plain("eraser", (0.5, 0.2, 0.18), 0.85))
    mat_on(big, things)
    for k, (x, y, turn, colour, long) in enumerate(((262, -105, 24, (0.62, 0.36, 0.04), 150), (300, -62, 36, (0.02, 0.02, 0.022), 128),
                                                    (-262, -34, 171, (0.015, 0.09, 0.045), 160), (-330, -128, 188, (0.42, 0.03, 0.02), 116))):
        pencil = leons.make_pencil(f"pencil{k}", colour, long / 1000, things, k == 0, True, mats)
        pencil.parent = big
        pencil.location, pencil.rotation_euler = (x / 1000, y / 1000, 0.0038 + 0.0022 * (x < -90)), (0.3 * k, 0, math.radians(turn) + math.pi)
    put(leons.make_mech_pencil("mech", things, (steel, dark, steel)), -168, 150, -14, 7.0)
    put(leons.make_calipers("calipers", things, brushed, dark), 96, 104, 5)
    glass = leons.mat_lens_glass()
    put(leons.make_loupe("loupe", things, brass, glass, dark), -158, 118, 24, 2.4)
    cloths = [more.mat_cloth("cloth0", (0.03, 0.05, 0.10)), more.mat_cloth("cloth1", (0.16, 0.025, 0.02)), more.mat_cloth("cloth2", (0.02, 0.07, 0.05))]
    put(more.make_books("books", things, (0, 0, 0), 0, [(0.24, 0.17, 0.032, 0, 0.0), (0.22, 0.155, 0.026, 1, 0.08), (0.20, 0.14, 0.030, 2, -0.05)], cloths, more.mat_pages()), -285, 330, -12)
    put(more.make_pencil_cup("cup", things, (0, 0, 0), leons.mat_ceramic("mug", (0.012, 0.035, 0.07)),
                             [(0.55, 0.30, 0.03), (0.03, 0.03, 0.035), (0.35, 0.03, 0.02), (0.03, 0.12, 0.06), (0.05, 0.10, 0.28)], mats, rnd), -128, 262, 0)
    rubber = leons.box("rubber", (0.042, 0.019, 0.011), coll=things, bev=0.0015, seg=3)
    leons.set_mat(rubber, plain("rubber block", (0.62, 0.62, 0.58), 0.8))
    put(rubber, -150, -152, -30, 8)
    sleeve = leons.box("sleeve", (0.026, 0.0196, 0.0116), coll=things, bev=0.0006)
    leons.set_mat(sleeve, plain("rubber sleeve", (0.02, 0.07, 0.24), 0.6))
    put(sleeve, -155, -149, -30, 8)
    for k, (x, y) in enumerate(((236, -58), (222, -42), (-118, -118))):
        o = leons.make_shaving(f"shaving{k}", things, plain(f"shaving{k}", ((0.62, 0.36, 0.04), (0.02, 0.02, 0.022), (0.015, 0.09, 0.045))[k], 0.4), mats[0], k)
        put(o, x, y, 70 * k, 1.5)
    spares(big, things, steel, brass, rnd)
    tea(leons, big, things)
    enamel = plain("enamel", (0.012, 0.016, 0.020), 0.25)
    inner = plain("lamp inside", (0.9, 0.86, 0.78), 0.5, glow=0.7 * lit)
    root, head = leons.make_lamp("lamp", things, enamel, brushed, plain("bulb", (1.0, 0.72, 0.42), 0.4, glow=26 * lit), inner)
    put(root, *LAMP)
    head.parent = big
    head.location, head.rotation_euler = ((LAMP[0] - 26) / 1000, (LAMP[1] - 26) / 1000, 0.172), (math.radians(-26), math.radians(28), 0)
    kit.tube((LAMP[0] - MIDDLE, LAMP[1], 20), (LAMP[0] + 16 - MIDDLE, LAMP[1] + 12, 238), 4, enamel)
    kit.tube((LAMP[0] + 16 - MIDDLE, LAMP[1] + 12, 238), (LAMP[0] - 20 - MIDDLE, LAMP[1] - 20, 232), 3.4, enamel)


def mat_on(big, things) -> None:
    """A cutting mat with its grid, drawn in the material. Worn, with knife marks."""
    look = bpy.data.materials.new("cutting mat")
    tree, body = look.node_tree, look.node_tree.nodes["Principled BSDF"]
    here = tree.nodes.new("ShaderNodeTexCoord")
    split = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(here.outputs["Object"], split.inputs[0])

    def math_(op, a, b=0.0):
        n = tree.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if hasattr(v, "node"):
                tree.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def grid(step, wide):  # 1 on the lines
        both = []
        for axis in (0, 1):
            part = math_("FRACT", math_("ADD", math_("DIVIDE", split.outputs[axis], step), 100.0))
            both.append(math_("LESS_THAN", math_("ABSOLUTE", math_("SUBTRACT", part, 0.5)), wide / step / 2))
        return math_("MAXIMUM", *both)

    ink = math_("MAXIMUM", math_("MULTIPLY", grid(0.01, 0.00035), 0.55), grid(0.05, 0.0006))
    wear = tree.nodes.new("ShaderNodeTexNoise")
    wear.inputs["Scale"].default_value, wear.inputs["Detail"].default_value = 26, 7
    tree.links.new(here.outputs["Object"], wear.inputs["Vector"])
    ink = math_("MULTIPLY", ink, math_("ADD", wear.outputs[0], 0.25))
    tone = tree.nodes.new("ShaderNodeMixRGB")
    tone.inputs[1].default_value, tone.inputs[2].default_value = (0.012, 0.020, 0.019, 1), (0.52, 0.56, 0.54, 1)
    tree.links.new(ink, tone.inputs[0])
    tree.links.new(tone.outputs[0], body.inputs["Base Color"])
    body.inputs["Roughness"].default_value = 0.5
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.25, 0.004
    tree.links.new(wear.outputs[0], bump.inputs["Height"])
    tree.links.new(bump.outputs[0], body.inputs["Normal"])
    import desk as leons

    o = leons.box("mat", (0.60, 0.45, 0.002), coll=things, bev=0.0006)
    leons.set_mat(o, look)
    o.parent, o.location, o.rotation_euler = big, (-0.414, -0.02, 0.0011), (0, 0, math.radians(0.7))


def spares(big, things, steel, brass, rnd) -> None:
    """What was left over: wheels, bearings, an empty cartridge, screws, dust of the milling."""
    source = bpy.data.objects["wheel_front_right"]
    middle = sum((Vector(c) for c in source.bound_box), Vector()) / 8
    for k, (x, y, z, turn) in enumerate(((186, 74, 6.9, 0.3), (176, 106, 6.9, 1.4), (180, 90, 20.0, 2.2))):  # two lie, one on top of them
        o = bpy.data.objects.new(f"spare{k}", source.data)
        things.objects.link(o)
        lying = Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(math.radians(90 if k < 2 else 84), 4, "X")
        o.matrix_world = Matrix.Translation(spot((x, y, z))) @ lying @ Matrix.Translation(-middle)
    race_ = bpy.data.objects.get("bearing_1")
    if race_:
        middle = sum((Vector(c) for c in race_.bound_box), Vector()) / 8
        for k, (x, y) in enumerate(((206, 40), (213, 47), (201, 51), (220, 33))):
            o = bpy.data.objects.new(f"bearing spare{k}", race_.data)
            things.objects.link(o)
            o.matrix_world = Matrix.Translation(spot((x, y, 1.3))) @ Matrix.Rotation(k * 1.1, 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Translation(-middle)
    empty = bpy.data.objects["cartridge"]
    corners = [Vector(c) for c in empty.bound_box]
    middle = sum(corners, Vector()) / 8
    low = min(max(c[a] for c in corners) - min(c[a] for c in corners) for a in (1, 2)) / 2
    o = bpy.data.objects.new("empty cartridge", empty.data)
    things.objects.link(o)
    o.matrix_world = Matrix.Translation(spot((-92, 60, 0)) + Vector((0, 0, low + 0.05))) @ Matrix.Rotation(math.radians(38), 4, "Z") @ Matrix.Translation(-middle)
    points, faces = [], []
    for _ in range(26):  # screws: a head and a thread
        x, y, a = rnd.gauss(196, 26), rnd.gauss(30, 22), rnd.uniform(0, math.tau)
        if -60 < x < 168 and abs(y) < 48:
            continue
        kit.tube((x - MIDDLE, y, 0.9), (x + 5 * math.cos(a) - MIDDLE, y + 5 * math.sin(a), 0.7), 0.55, steel)
        kit.tube((x - MIDDLE, y, 0.9), (x - 0.9 * math.cos(a) - MIDDLE, y - 0.9 * math.sin(a), 1.0), 1.1, steel)
    for _ in range(900):  # dust and crumbs lie where work is done
        x, y, r = rnd.gauss(-150, 120), rnd.gauss(-30, 80), rnd.uniform(0.08, 0.38)
        if -108 < x < 312 and rnd.random() < 0.7:
            continue
        first, z = len(points), 2.3 if x < -66 else 0.35
        points += [(x + r * q[0], y + r * q[1], z + r * q[2]) for q in ((1, 0, 0), (-0.5, 0.9, 0), (-0.5, -0.9, 0), (0.1, 0, 0.9))]
        faces += [(first, first + 1, first + 3), (first + 1, first + 2, first + 3), (first + 2, first, first + 3)]
    mesh_of("crumbs", points, faces, plain("crumbs", (0.30, 0.27, 0.22), 0.9), None, things).data.shade_flat()


def tea(leons, big, things) -> None:
    """A cup that still steams: somebody was here until just now."""
    china = leons.mat_ceramic("china", (0.30, 0.285, 0.25))
    cup = leons.revolve("cup", [(0, 0.002), (0.022, 0.002), (0.030, 0.012), (0.037, 0.040), (0.040, 0.062), (0.0385, 0.0625), (0.0355, 0.041), (0.028, 0.014), (0, 0.010)], 72, things)
    plate = leons.revolve("saucer", [(0, 0.0), (0.036, 0.0), (0.060, 0.008), (0.066, 0.011), (0.065, 0.0125), (0.040, 0.005), (0, 0.004)], 72, things)
    drink = leons.cyl("tea", 0.0372, 0.0006, loc=(0, 0, 0.052), segs=64, coll=things)
    leons.set_mat(cup, china), leons.set_mat(plate, china), leons.set_mat(drink, plain("tea", (0.10, 0.028, 0.006), 0.05))
    for o, up in ((cup, 0.004), (plate, 0.0), (drink, 0.056)):
        o.parent, o.location = big, (0.318, 0.150, up)
    points, faces = [], []
    for i in range(25):  # the handle
        a = math.radians(-100 + 200 * i / 24)
        c = np.array((318 - 38 - 15 * math.cos(a), 150, 38 + 17 * math.sin(a)))
        for q in range(10):
            b = q * math.tau / 10
            points.append(c + np.array((-math.cos(a) * math.cos(b) * 3.0, 4.2 * math.sin(b), math.sin(a) * math.cos(b) * 3.0)))
        if i:
            faces += [(10 * i - 10 + q, 10 * i - 10 + (q + 1) % 10, 10 * i + (q + 1) % 10, 10 * i + q) for q in range(10)]
    mesh_of("handle", points, faces, china, None, things)


def printed() -> None:
    """The card: black board, and the logo with the names pressed into it in gold."""
    before = set(group("wings").objects)
    signed(COUNT["five"] - 1)
    bpy.context.view_layer.update()
    for o in set(group("wings").objects) - before:
        if o.type == "MESH":
            for v in o.data.vertices:
                p = o.matrix_world @ v.co / SCALE
                v.co = on_card(p) * SCALE
            for m in o.modifiers:
                m.thickness *= SMALL
            o.matrix_world = Matrix.Identity(4)
        else:  # the filled pieces of the drawing are curves in a plane of their own
            place_ = o.matrix_world.copy()
            a, x, y, z = (on_card((place_ @ Vector(v)) / SCALE) * SCALE for v in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 0)))
            o.matrix_world = Matrix.Translation(a) @ Matrix((x - a, y - a, Vector((0, 0, SMALL * 0.4)))).transposed().to_4x4()
    board = plain("board", (0.004, 0.0042, 0.005), 0.55)
    wide, tall = 211 * SMALL / 2 + 5, 90 * SMALL / 2 + 6
    kit.box((CARD[0] - wide - MIDDLE, CARD[1] - tall, 0.02), (CARD[0] + wide - MIDDLE, CARD[1] + tall, 0.42), board)


def glow(shot: str, f: float, told: float, lit: float) -> None:
    """One lamp over the desk, a cold window far away. When the lamp is out there is only the window, and an edge of gold."""
    near = {"card": smooth((f - 2) / 10)}.get(shot, 1.0)  # while the card fills the picture one must not know yet
    warm = lit * near
    if warm:
        main = lamp((-150, -90, 420), (60, -20, 0), (80, 80), 200 * warm, (1.0, 0.78, 0.52))
        main.data.spread = math.radians(88)
        main.visible_glossy = False
        if shot != "desk":  # the lamp one sees lights the desk below it
            o = lamp((LAMP[0] - 24, LAMP[1] - 26, 165), (LAMP[0] - 90, LAMP[1] - 90, 0), (60, 60), 34 * warm, (1.0, 0.72, 0.42))
            o.visible_glossy = False
            lamp((-330, -230, 300), (-300, -40, 0), (120, 120), 60 * warm, (1.0, 0.80, 0.56)).visible_glossy = False
        # The gold mirrors a warm sheet over us, a line along the shoulder, and a cold window at the nose.
        lamp((50, -260, 210), (60, 0, 24), (300, 130), 2.6 * warm, (1.0, 0.82, 0.58), car_only=True, hard=1)
        lamp((20, -40, 330), (60, 0, 30), (260, 60), 6.0 * warm, (1.0, 0.82, 0.58), only=True, hard=1)
        lamp((-260, -130, 80), (0, 0, 20), (50, 150), 5.0 * warm, (0.55, 0.74, 1.0), only=True)
        lamp((60, -230, 24), (60, -20, 14), (240, 8), 5.0 * warm, WARM, only=True)
        lamp((60, -150, 3), (60, -14, 12), (260, 30), 5.0 * warm, (1.0, 0.72, 0.42), only=True)  # its belly is warm too, not the colour of the paper
        lamp((-60, -220, 60), (40, -33, 14), (60, 60), 7 * warm, (1.0, 0.86, 0.68), car_only=True)
        if shot in ("low", "off"):  # from its nose it is gold again, as in the dream
            lamp((-210, -150, 90), (-10, -10, 18), (120, 90), 9 * warm, (1.0, 0.80, 0.54), car_only=True, hard=1)
            lamp((-150, 90, 60), (10, 10, 24), (40, 110), 12 * warm, (0.62, 0.78, 1.0), car_only=True)
            lamp((120, -60, 120), (60, 0, 40), (160, 14), 26 * warm, WARM, only=True)
    # The logo mirrors what it had round it in the dark.
    far = 1.0 if shot == "card" else 0.35 * lit
    for where, size, power, colour in (((40, -60, 150), (120, 60), 7.0, (1.0, 0.84, 0.60)), ((-190, 130, 90), (40, 120), 5.0, (0.60, 0.77, 1.0)), ((-52, 190, 130), (180, 40), 5.0, (1.0, 0.74, 0.42)),
                                       ((-52, 60, 260), (260, 160), 2.2, (1.0, 0.76, 0.46))):  # fmt: skip
        o = lamp(where, (*CARD, 0), size, power * far, colour)
        o.light_linking.receiver_collection = group("wings")
    if shot != "card" or near > 0.2:
        rim = lamp((120, 300, 300), (80, 60, 60), (200, 50), 30 * near * (0.05 + 0.95 * lit), (0.62, 0.78, 1.0))  # the edge of the hand
        rim.visible_glossy = False
        window = lamp((560, 460, 420), (120, 160, 120), (260, 300), 3.2 * near * (0.35 + 0.65 * lit), (0.40, 0.58, 1.0))
        window.visible_glossy = False
        lamp((-420, 420, 330), (60, 220, 150), (160, 200), 1.6 * near * (0.35 + 0.65 * lit), (0.45, 0.62, 1.0)).visible_glossy = False
    if not lit:  # dark. With the beat of its heart the edge of the car takes a breath of light, then the engine wakes in it
        s = f - CLICK
        beat = sum(math.exp(-(s - b) / 4.5) * (s >= b) for b in (BEAT, 2 * BEAT))
        wake = smooth((s - 1.6 * BEAT) / 14)
        edge = 0.8 + 1.0 * beat + 1.6 * wake
        lamp((130, 60, 150), (40, 0, 30), (220, 10), 9 * edge, (1.0, 0.66, 0.32), only=True)
        lamp((40, -120, 60), (40, -14, 26), (200, 4), 2.6 * edge, (0.7, 0.84, 1.0), only=True)
        lamp((-20, 90, 60), (-20, 6, 14), (90, 8), 5 * edge, (0.7, 0.84, 1.0), only=True)
        end = COUNT["off"] - 1
        GLINTS.append(((0, 0, 0), 1 - smooth((f - end + 9) / 9), "level"))


# --- five lamps -------------------------------------------------------------------------------------

FIRST, OUT = 8, 102  # frame of the first lamp, and the frame in which all go out
GANTRY = -430.0


def eye_lamps(f):
    u = smooth(f / 100)
    return (GANTRY + 268 - 24 * u, 74 - 66 * u, 44 + 8 * u), (GANTRY, 14 - 14 * u, 62), 50, 3.2, (GANTRY + 8, 40 - 40 * u, 62)


def lamps(f: float) -> None:
    """Five lamps of glass, so near that one could touch them. One on each beat. Then nothing."""
    steel, black = plain("housing", (0.020, 0.021, 0.024), 0.34, metallic=0.7), plain("inside", (0.006, 0.006, 0.007), 0.5)
    pick = np.random.default_rng(7)
    kit.box((GANTRY - 16 - MIDDLE, -100, 40), (GANTRY - 8 - MIDDLE, 100, 84), steel)
    for s in (-1, 1):
        kit.box((GANTRY - 18 - MIDDLE, s * 96 - 5, 0), (GANTRY - 8 - MIDDLE, s * 96 + 5, 92), steel)
    for k in range(5):
        y, z, age = (k - 2 if FROM_LEFT[0] else 2 - k) * 34.0, 62.0, f - FIRST - k * BEAT
        glow = 0.0 if age < 0 else min(1.0, 0.35 + age / 3) * (1 + 0.5 * math.exp(-age / 4))
        if f >= OUT:
            glow = 0.35 * math.exp(-(f - OUT) / 1.6)
        rows, faces = [], []  # the housing with its hood, turned
        for i, (x, r) in enumerate(((-8, 14.6), (2, 14.6), (3, 15.2), (17, 15.2), (17, 14.4), (3, 14.0), (2.4, 12.8), (0, 12.8))):
            for q in range(64):
                a = q * math.tau / 64
                hood = 1.0 if x < 10 or math.sin(a) > -0.15 else 0.35
                rows.append((GANTRY + (x if hood == 1 else 3 + (x - 3) * hood), y + r * math.cos(a), z + r * math.sin(a)))
            if i:
                faces += [(64 * i - 64 + q, 64 * i - 64 + (q + 1) % 64, 64 * i + (q + 1) % 64, 64 * i + q) for q in range(64)]
        mesh_of("housing", rows, faces, steel).data.set_sharp_from_angle(angle=0.6)
        points, faces = [(GANTRY + 5.6, y, z)], []  # the glass, domed, with the rings of a lamp lens
        for i in range(1, 49):
            r = 12.9 * i / 48
            x = GANTRY + 5.6 - 3.4 * (r / 12.9) ** 2 + 0.62 * abs(((r / 1.35) % 1) - 0.5)
            points += [(x, y + r * math.cos(q * math.tau / 72), z + r * math.sin(q * math.tau / 72)) for q in range(72)]
            b = 1 + 72 * (i - 1)
            faces += [(0, 1 + q, 1 + (q + 1) % 72) for q in range(72)] if i == 1 else [(b - 72 + q, b + q, b + (q + 1) % 72, b - 72 + (q + 1) % 72) for q in range(72)]
        look = plain(f"glass{k}", (0.30, 0.012, 0.008), 0.10)
        tree, body = look.node_tree, look.node_tree.nodes["Principled BSDF"]
        body.inputs["Coat Weight"].default_value, body.inputs["Coat Roughness"].default_value = 1.0, 0.04
        far = tree.nodes.new("ShaderNodeAttribute")
        far.attribute_name = "own"
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (1.0, 0.34, 0.10, 1), (0.85, 0.006, 0.003, 1)
        ramp.color_ramp.elements[1].position = 0.55
        tree.links.new(far.outputs["Fac"], ramp.inputs[0])
        tree.links.new(ramp.outputs[0], body.inputs["Emission Color"])
        power = tree.nodes.new("ShaderNodeMapRange")
        for i, v in enumerate((0.0, 0.85, 4.6 * glow, 0.75 * glow), 1):
            power.inputs[i].default_value = v
        tree.links.new(far.outputs["Fac"], power.inputs[0])
        tree.links.new(power.outputs[0], body.inputs["Emission Strength"])
        own = [min(1.0, math.dist(p[1:], (y, z)) / 12.9) for p in points]
        mesh_of("glass", points, faces, look, {"own": own})
        if glow > 0.02:
            lamp((GANTRY + 9, y, z), (GANTRY + 120, y, z - 34), (20, 20), 42 * glow, (1.0, 0.05, 0.02)).visible_glossy = False
        for _ in range(26):  # it has rained
            a, r = pick.uniform(0, math.tau), 12.0 * math.sqrt(pick.random())
            size = pick.uniform(0.10, 0.42)
            kit.drop((GANTRY + 5.7 - 3.4 * (r / 12.9) ** 2 - MIDDLE, y + r * math.cos(a), z + r * math.sin(a)), size)
        for _ in range(9):
            kit.drop((GANTRY + pick.uniform(4, 16) - MIDDLE, y + pick.uniform(-10, 10), z - 14.4 - pick.uniform(0, 0.6)), pick.uniform(0.3, 0.7))
        kit.tube((GANTRY - 8 - MIDDLE, y, 40), (GANTRY - 12 - MIDDLE, y + 3, 6), 1.1, black)
    # One cold line from above, so that the glass is there before it is lit.
    lamp((GANTRY + 60, 40, 170), (GANTRY, 0, 62), (220, 10), 16, COLD)
    lamp((GANTRY + 150, -130, 80), (GANTRY, 0, 62), (20, 120), 5, (0.7, 0.82, 1.0))
    lamp((GANTRY - 90, 0, 120), (GANTRY, 0, 70), (240, 30), 20, COLD)
    eye = eye_lamps(f)[0]
    for o in list(group("car").objects):
        o.hide_render = True
    kit.dust((eye[0] - MIDDLE, *eye[1:]), (GANTRY - MIDDLE, 0, 60), f / 60, 120, 0.3, 1.6, 0.05)


# --- running it -------------------------------------------------------------------------------------

EYE = {"pin": eye_pin, "gone": eye_gone, "beside": eye_beside, "over": eye_over, "wind": eye_wind, "five": eye_five, "card": eye_card, "desk": eye_desk, "low": eye_low, "off": eye_off, "lamps": eye_lamps}
SHOTS = {"pin": pin, "gone": gone, "beside": beside, "over": over, "wind": wind, "five": five, "lamps": lamps}
SHOTS |= {k: (lambda f, k=k: desk(f, k)) for k in TOLD}
SHUTTER = {"wind": 0.6, "gone": 0.6, "beside": 0.9, "over": 0.8, "pin": 0.4}


def car_at(shot: str, f: float) -> tuple[Vector, tuple, float]:
    """Where the car is (mm), how it is turned, and how far its wheels have rolled."""
    if shot == "wind":
        x = -driven(f)
        nod = math.radians(0.5) * math.exp(-(((f - 41) / 7) ** 2))
        return Vector((x, 0, rising(f) + shoot.SINKS)), (0, -nod, 0), x / 14.15
    if shot == "five":
        return Vector((-driven(HOLD), 0, rising(HOLD) + shoot.SINKS)), (0, 0, 0), -driven(HOLD) / 14.15
    if shot in TOLD:
        high, nose = carried((f + TOLD[shot]) / FPS)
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
    if shot not in TOLD:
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
    if shot in TOLD and shot != "card":  # the person is baked over the whole story: here its curves are moved to our one frame
        for o in bpy.data.objects:
            data = o.animation_data
            if data and data.action and (o.name.startswith("man") or o.type == "ARMATURE"):
                shift_keys(data.action, -(f + TOLD[shot]))
        for block in (*bpy.data.shape_keys, *bpy.data.armatures):
            if block.animation_data and block.animation_data.action:
                shift_keys(block.animation_data.action, -(f + TOLD[shot]))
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
    return {"beside": (0.0042, 0.9), "gone": (0.0014, 0.3), "over": (0.002, 0.3), "desk": (0.0009, 0.05), "low": (0.0016, 0.3), "card": (0.0, 0.0), "off": (0.0006, 0.0), "lamps": (0.0012, 0.1), "five": (0.0004, 0.0)}.get(shot, (0.0006, 0.0))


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
        bpy.ops.render.render()
        file.parent.mkdir(parents=True, exist_ok=True)
        file.with_suffix(".json").write_text(json.dumps([*shoot.burned_in(scene), [0, 0, 1, "raw"]]))
        glass.develop(file)
        print(f"{a.shot} at {f}: built in {built - begun:.1f} s, {time.time() - built:.1f} s")


if __name__ == "__main__":
    main()
