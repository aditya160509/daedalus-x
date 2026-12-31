"""Everything outside the garage: the stands and their people, the ring of lamps, the race track."""

import math
import random
from pathlib import Path

import bpy
import metal
import numpy as np
from kit import GLINTS, SCALE, at, box, lamp, plain, shine, tube
from mathutils import Vector

CENTRE, INNER, ROWS = (-300.0, 0.0), (1500.0, 1080.0), 38
DEEP, RISE = 33.0, 18.0  # one row: 82 cm deep and 45 cm high in the world of the film
BEAT = 60 / 87.4


DATA = Path()  # where people.npz lies; set by shoot.py


def _ball(name: str, colour, glow: float):
    """A small round light."""
    points, faces, n, m = [], [], 10, 6
    for j in range(m + 1):
        a = math.pi * j / m
        points += [tuple(v * SCALE for v in (math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a)))
                   for b in (math.tau * i / n for i in range(n))]  # fmt: skip
    for j in range(m):
        faces += [(j * n + i, j * n + n + i, j * n + n + (i + 1) % n, j * n + (i + 1) % n) for i in range(n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(plain(name, colour, 0.5, glow=glow))
    return mesh


HAZE = [1.0]


def hazy(look) -> None:
    """The air in a full stadium: what is far away sinks into a thin blue light."""
    tree = look.node_tree
    out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    body = out.inputs[0].links[0].from_socket
    air, mix = tree.nodes.new("ShaderNodeEmission"), tree.nodes.new("ShaderNodeMixShader")
    air.inputs[0].default_value, air.inputs[1].default_value = (0.10, 0.17, 0.30, 1), 0.10 * HAZE[0]
    far = tree.nodes.new("ShaderNodeMapRange")
    for i, v in enumerate((22.0, 95.0, 0.0, 0.62), 1):
        far.inputs[i].default_value = v
    tree.links.new(tree.nodes.new("ShaderNodeCameraData").outputs["View Distance"], far.inputs[0])
    tree.links.new(far.outputs[0], mix.inputs[0])
    tree.links.new(body, mix.inputs[1])
    tree.links.new(air.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], out.inputs[0])


def _people() -> dict:
    """The crowd made by fans.py: 24 fine figures and 36 of a few hundred triangles, in metres."""
    data, looks = np.load(DATA / "people.npz"), []
    for name, (r, g, b, rough) in zip(data["names"], data["paint"], strict=True):
        look = bpy.data.materials.new(str(name))
        tree = look.node_tree
        body = tree.nodes["Principled BSDF"]
        body.inputs["Roughness"].default_value = max(0.45, float(rough))
        if any(word in str(name) for word in ("wool", "nylon", "knit", "denim", "cloth")):
            # No two coats alike: each figure shifts its colours a little.
            shift = tree.nodes.new("ShaderNodeHueSaturation")
            own = tree.nodes.new("ShaderNodeObjectInfo").outputs["Random"]
            for word, low, high in (("Hue", 0.44, 0.56), ("Saturation", 0.35, 1.0), ("Value", 0.7, 2.2)):
                span = tree.nodes.new("ShaderNodeMapRange")
                span.inputs[3].default_value, span.inputs[4].default_value = low, high
                tree.links.new(own, span.inputs[0])
                tree.links.new(span.outputs[0], shift.inputs[word])
            shift.inputs["Color"].default_value = (float(r), float(g), float(b), 1)
            tree.links.new(shift.outputs[0], body.inputs["Base Color"])
        else:
            body.inputs["Base Color"].default_value = (float(r), float(g), float(b), 1)
        hazy(look)
        looks.append(look)
    kinds = {"near": [], "far": []}
    for level, count in (("near", 24), ("far", 36)):
        for i in range(count):
            v, t, k = (data[f"{level}{i}/{c}"] for c in "vtk")
            mesh = bpy.data.meshes.new(f"{level}{i}")
            mesh.vertices.add(len(v))
            mesh.vertices.foreach_set("co", v.ravel())
            mesh.loops.add(t.size)
            mesh.loops.foreach_set("vertex_index", t.ravel())
            mesh.polygons.add(len(t))
            mesh.polygons.foreach_set("loop_start", np.arange(0, t.size, 3, dtype=np.int32))
            mesh.update(calc_edges=True)
            for look in looks:
                mesh.materials.append(look)
            mesh.polygons.foreach_set("material_index", k.astype(np.int32))
            mesh.shade_smooth()
            where = f"{level}{i}/phone"
            kinds[level].append((mesh, data[where] if where in data.files else None))
    return kinds


def _stand_up(kinds, eye, lens: float, p, facing: float, tall: float, draw, light=None) -> None:
    """One person at `p` (mm), who looks along `facing`. Near the lens the fine figures are used."""
    big = 70 / max(1.0, math.dist(eye, p)) * lens / 36 * 2.35  # share of the picture's height
    some = kinds["near" if big > 0.045 else "far"]
    mesh, phone = some[int(draw * 997) % len(some)]
    o = bpy.data.objects.new("person", mesh)
    o.location, o.rotation_euler, o.scale = at(*p), (0, 0, facing - math.pi / 2), [tall] * 3
    bpy.context.collection.objects.link(o)
    if phone is not None and light:
        c, s = math.cos(facing - math.pi / 2), math.sin(facing - math.pi / 2)
        x, y, z = (float(v) * tall for v in phone)
        q = bpy.data.objects.new("light", light)
        q.location = at(*p) + Vector((c * x - s * y, s * x + c * y, z))
        q.scale = [0.75 + 0.8 * (draw * 31 % 1)] * 3
        q.visible_diffuse = False
        bpy.context.collection.objects.link(q)


def _seen(eye, look, lens: float, wider=1.15):
    """Whether a place is in the picture."""
    ahead = Vector(look) - Vector(eye)
    ahead.normalize()
    right = ahead.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(ahead)
    half = 18 / lens * wider

    def ask(p) -> bool:
        d = Vector(p) - Vector(eye)
        deep = d.dot(ahead)
        return deep > 60 and abs(d.dot(right)) < half * deep + 20 and abs(d.dot(up)) < half / 2.35 * deep + 45

    return ask


def _oval(row: float, angle: float):
    a, b = INNER[0] + DEEP * row, INNER[1] + DEEP * row
    c, s = math.cos(angle), math.sin(angle)
    r = (abs(c) ** 3 + abs(s) ** 3) ** (-1 / 3)  # fuller than an ellipse
    return CENTRE[0] + a * r * c, CENTRE[1] + b * r * s


def stands(eye, look, lens: float, seconds: float, wave=0.0, seed=3, phones=1.0) -> None:
    """The bowl: concrete steps, a wall of boards, people on nearly every seat, small lights."""
    ask, turns = _seen(eye, look, lens), 360
    points, faces = [], []
    for row in range(ROWS + 1):
        for level in (row, row + 1):
            for i in range(turns):
                x, y = _oval(row, 2 * math.pi * i / turns)
                points.append(at(x, y, 34 + RISE * level)[:])
    for k in range(2 * ROWS + 1):
        for i in range(turns):
            j = (i + 1) % turns
            faces.append((k * turns + i, k * turns + j, (k + 1) * turns + j, (k + 1) * turns + i))
    mesh = bpy.data.meshes.new("steps")
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(plain("concrete", (0.09, 0.092, 0.1), 0.8))
    hazy(mesh.materials[0])
    bpy.context.collection.objects.link(bpy.data.objects.new("steps", mesh))
    boards = [plain(f"board{i}", c, 0.5) for i, c in enumerate(((0.16, 0.1, 0.02), (0.02, 0.025, 0.04),
        (0.13, 0.14, 0.16), (0.02, 0.03, 0.05), (0.03, 0.05, 0.1)))]  # fmt: skip
    for i in range(0, turns, 4):
        (x, y), (u, v) = (_oval(-0.3, 2 * math.pi * k / turns) for k in (i + 0.1, i + 3.9))
        if ask(((x + u) / 2, (y + v) / 2, 20)):
            wall = bpy.data.meshes.new("board")
            wall.from_pydata([at(x, y, 0)[:], at(u, v, 0)[:], at(u, v, 38)[:], at(x, y, 38)[:]], [], [(0, 1, 2, 3)])
            wall.materials.append(boards[(i // 4 * 7) % 5])
            bpy.context.collection.objects.link(bpy.data.objects.new("board", wall))

    kinds, pick = _people(), np.random.default_rng(seed)
    phone, warm, dim = _ball("phone", (0.75, 0.88, 1.0), 14 * phones), _ball("warm phone", (1.0, 0.62, 0.28), 8 * phones), _ball("dim phone", (0.6, 0.78, 1.0), 3 * phones)
    # Who holds up a light does it because the next one does: patches of many, and whole blocks of none.
    waves = [(pick.integers(2, 9), pick.uniform(0, 6.3), pick.uniform(0.08, 0.5)) for _ in range(5)]
    count = 0
    for row in range(ROWS):
        around = 2 * math.pi * (INNER[0] + INNER[1]) / 2 + 2 * math.pi * DEEP * row
        seats = int(around * 1.12 / 24)
        draws = pick.uniform(0, 1, (seats, 8))
        for i in range(seats):
            d = draws[i]
            if d[0] < 0.07 or i % 41 in (0, 1):  # empty seats, and the stairs
                continue
            angle = 2 * math.pi * (i + 0.5 * (row % 2) + 0.35 * (d[1] - 0.5)) / seats
            x, y = _oval(row + 0.45 + 0.2 * (d[2] - 0.5), angle)
            z = 34 + RISE * (row + 1)
            if not ask((x, y, z + 35)):
                continue
            # On the beat they jump, in a wave that runs around the bowl.
            phase = (seconds / BEAT - 0.35 * d[3] + 1.5 * angle / math.pi) % 1
            jump = max(0.0, math.sin(math.pi * min(1.0, phase * 2.2))) * (0.25 + 0.75 * wave) * (d[4] > 0.35) * d[5]
            inward = math.atan2(CENTRE[1] - y, CENTRE[0] - x) + 0.6 * (d[7] - 0.5)
            many = sum(math.sin(a * angle + b + c * row) for a, b, c in waves) / 5
            shows = d[7] * 7 % 1 < 0.20 + 0.55 * many
            light = None if not shows else (warm if d[2] < 0.22 else dim if d[2] < 0.6 else phone)
            _stand_up(kinds, eye, lens, (x, y, z + 9 * jump), inward, 0.94 + 0.13 * d[1], d[6], light)
            count += 1
    print(f"{count} people")


def ring(eye, look, lens: float, bright=1.0) -> None:
    """The lamps of the stadium: a broken ring on the roof's edge. No two alike, one in ten is dead."""
    ask, pick, count = _seen(eye, look, lens, 1.3), random.Random(12), 64
    roof = metal.painted()
    for i in range(count):
        angle = 2 * math.pi * (i + 0.5) / count
        x, y = _oval(ROWS + 1, angle)
        z = 34 + RISE * (ROWS + 7)
        if not ask((x, y, z)):
            continue
        dead, power = pick.random() < 0.14, pick.choice((0.35, 0.6, 0.8, 1.0, 1.0, 1.25)) * pick.uniform(0.85, 1.15) * bright
        cold = (0.66 + pick.uniform(-0.14, 0.24), 0.82 + pick.uniform(-0.05, 0.04), 1.0 - pick.uniform(0, 0.22))
        for k in range(5):
            side = (k - 2) * 26
            p = (x - side * math.sin(angle), y + side * math.cos(angle), z)
            if not dead:
                shine((p[0] - 9, p[1] - 9, z - 9), (p[0] + 9, p[1] + 9, z + 9), 34 * power, 1.0, cold)
        box((x - 70, y - 70, z + 13), (x + 70, y + 70, z + 20), roof)
        if not dead:
            GLINTS.append(((x, y, z), 0.034 * power, "lamp"))


def flashes(eye, look, lens: float, frame: int, each_second: float, seed=8) -> list:
    """Cameras in the stands. Each burns for one frame and is a rest of light in the next."""
    ask, lit = _seen(eye, look, lens, 0.98), []
    for age in (0, 1, 2):
        pick = np.random.default_rng((seed, frame - age + 100))
        for _ in range(pick.poisson(each_second / 24)):
            for _ in range(60):
                angle, row = pick.uniform(0, 2 * math.pi), pick.uniform(1, ROWS)
                x, y = _oval(row, angle)
                p = (x, y, 34 + RISE * (row + 1) + 56)
                if ask(p):
                    size = pick.uniform(0.03, 0.085) * (1, 0.4, 0.14)[age]
                    GLINTS.append((p, size, "flash"))
                    lit.append((p, age))
                    break
    return lit


def floodlights(power=1.0) -> None:
    """What the ring throws onto the people: broad, cold, from above, uneven."""
    for x, y, k in ((-1500, 0, 0.8), (900, 700, 0.22), (900, -700, 1.5), (-300, 900, 0.18), (-300, -900, 1.35)):
        o = lamp((x, y, 1150), (CENTRE[0] - (x - CENTRE[0]) * 0.9, -y * 0.9, 250), (1300, 420), 18 * k * power, (0.5, 0.72, 1.0))
        o.visible_glossy = False
        o.data.cycles.max_bounces = 1


def ground() -> None:
    """Lines on the floor of the arena: rings around the car's place, and the lane it drives in."""
    pick, white = random.Random(6), plain("line", (0.42, 0.42, 0.4), 0.55)
    points, faces = [], []

    def band(p, q, r, s):
        k = len(points)
        points.extend(at(x, y, 0.12)[:] for x, y in (p, q, r, s))
        faces.append((k, k + 1, k + 2, k + 3))

    for i in range(26):  # what cars and people left: skid marks around the place where it stops
        a, r = pick.uniform(0, math.tau), pick.uniform(150, 420)
        for k in range(9):
            u, v = a + 0.05 * k, a + 0.05 * (k + 1)
            for e in range(4):
                if pick.random() < 0.78 - 0.05 * k:
                    a0, a1 = r + 2.3 * e + pick.uniform(-0.3, 0.3), r + 2.3 * e + pick.uniform(1.0, 1.9)
                    band(*[(-905 + q * math.cos(w), q * math.sin(w)) for q, w in ((a0, u), (a0, v), (a1, v), (a1, u))])
    skids = len(faces)
    for radius, wide in ((560, 5), (590, 1.6), (1010, 3)):
        for i in range(180):
            if pick.random() < 0.9:  # worn away in places
                a, b = (2 * math.pi * v / 180 for v in (i, i + 0.96))
                ring_ = [(CENTRE[0] - 330 + r * math.cos(v), r * math.sin(v)) for r, v in
                         ((radius, a), (radius, b), (radius + wide, b), (radius + wide, a))]  # fmt: skip
                if ring_[0][0] < -345:
                    band(*ring_)
    for y in (-78, 78):
        for i in range(40):
            if pick.random() < 0.9:
                x = -430 - 40 * i
                band((x, y - 1.4), (x, y + 1.4), (x - 38, y + 1.4), (x - 38, y - 1.4))
    mesh = bpy.data.meshes.new("lines")
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(white)
    mesh.materials.append(plain("skid", (0.0095, 0.0095, 0.0098), 0.5))
    mesh.polygons.foreach_set("material_index", [int(k < skids) for k in range(len(faces))])
    bpy.context.collection.objects.link(bpy.data.objects.new("lines", mesh))


def stars(eye, look, lens: float, frame: float, seed=8) -> None:
    """Time has stopped: the flashes stand in the air. They go out from the back row to the front."""
    ask, pick = _seen(eye, look, lens, 1.05), np.random.default_rng(seed)
    point = _ball("star", (0.8, 0.9, 1.0), 40)
    for _ in range(900):
        angle, row, size = pick.uniform(0, math.tau), pick.uniform(0, ROWS), pick.lognormal(0, 0.45)
        left = min(1.0, max(0.0, (5 + 42 * (1 - row / ROWS) + pick.uniform(0, 5) - frame) / 5))
        x, y = _oval(row, angle)
        p = (x, y, 34 + RISE * (row + 1) + 56 + pick.uniform(-6, 25))
        if left > 0 and ask(p):
            o = bpy.data.objects.new("star", point)
            o.location, o.scale = at(*p), [1.3 * size * left] * 3
            o.visible_diffuse = False
            bpy.context.collection.objects.link(o)
            GLINTS.append((p, min(0.05, 0.016 * size) * left, "flash"))


def bend(x: float) -> float:
    """The circuit comes out of one curve and goes into another."""
    return max(0.0, abs(x + 700) - 620) ** 2 / 2600 * (1 if x > -700 else -0.8)


def track(eye, lens: float, sparks: tuple[float, float] | None = None) -> None:
    """A piece of a real circuit at night: worn kerbs, rubber on the road, rails, tyres, a fence, towers."""
    pick, first, last = random.Random(4), -2700, 1300
    white, red = plain("kerb white", (0.42, 0.41, 0.39), 0.6), plain("kerb red", (0.32, 0.018, 0.012), 0.55)
    rubber, steel, line = plain("laid rubber", (0.011, 0.011, 0.011), 0.6), metal.painted(), plain("line", (0.55, 0.55, 0.52), 0.6)
    rail = plain("rail", (0.35, 0.36, 0.38), 0.35, metallic=0.9)
    tyre, belt = plain("old tyre", (0.012, 0.012, 0.013), 0.75), plain("belt", (0.02, 0.05, 0.16), 0.6)
    for i in range((last - first) // 22):
        x = first + 22 * i
        y = bend(x)
        for side in (-1, 1):
            box((x, y + side * 101 - 9, 0), (x + 21.6, y + side * 101 + 9, 1.3 + 0.3 * pick.random()), (white, red)[i % 2])
            if pick.random() < 0.96:
                box((x, y + side * 87 - 1.7, 0.02), (x + 22, y + side * 87 + 1.7, 0.12), line)
    for way in (-31, -17, 16, 32):  # two lines of rubber where everybody brakes
        mesh = bpy.data.meshes.new("rubber")
        rows = range(first, last + 1, 20)
        mesh.from_pydata([at(x, bend(x) + way + e, 0.06)[:] for x in rows for e in (-4.5, 4.5)], [],
                         [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(rows) - 1)])  # fmt: skip
        mesh.materials.append(rubber)
        bpy.context.collection.objects.link(bpy.data.objects.new("rubber", mesh))
    points = [(x, bend(x)) for x in range(first, last + 1, 90)]
    for (x, y), (u, v) in zip(points[:-1], points[1:], strict=True):
        for side in (-1, 1):
            for z in (13, 24):
                tube((x, y + side * 152, z), (u, v + side * 152, z), 3.4, rail)
            box((x - 2.5, y + side * 156 - 3, 0), (x + 2.5, y + side * 156 + 3, 30), steel)
            for z in range(44, 176, 13):  # the wires of the fence; at this speed no mesh is seen
                tube((x, y + side * 168, z), (u, v + side * 168, z), 0.35, rail)
            tube((x, y + side * 168, 0), (x, y + side * 168, 160), 1.7, steel)
            tube((x, y + side * 168, 160), (x, y + side * 148, 186), 1.4, steel)
            if pick.random() < 0.45:  # stacks of tyres, tied with a belt
                for k in range(4):
                    for h in range(3):
                        tube((x + 10 + 20 * k, y + side * 141, 9 * h), (x + 10 + 20 * k, y + side * 141, 9 * h + 8.4), 9.6, tyre)
                box((x, side * 131 + y - 0.6, 12), (x + 78, side * 131 + y + 0.6, 19), belt)
    kinds = _people()
    phone = _ball("phone", (0.75, 0.88, 1.0), 14)
    for side in (-1, 1):
        for row in range(9):
            for i in range((last - first) // 25):
                x = first + 25 * i + pick.uniform(-6, 6)
                if pick.random() < 0.12:
                    continue
                p = (x, bend(x) + side * (205 + 30 * row), 16 + 19 * row)
                _stand_up(kinds, eye, lens, p, -side * math.pi / 2 + pick.uniform(-0.5, 0.5), pick.uniform(0.94, 1.07), pick.random(), phone)
        for row in range(10):
            box((first, side * (190 + 30 * row) - 1, 0), (last, side * (190 + 30 * row) + 1, 14 + 19 * row), plain("concrete", (0.07, 0.072, 0.08), 0.85))
    for i, x in enumerate(range(first + 150, last, 620)):  # towers with floodlights, left and right in turn
        side = 1 if i % 2 else -1
        y = bend(x) + side * 235
        tube((x, y, 0), (x, y, 520), 5, steel)
        for k in range(8):
            u, z = (k % 4 - 1.5) * 24, 500 + 22 * (k // 4)
            shine((x + u - 9, y - side * 4 - 2, z), (x + u + 9, y - side * 4 + 2, z + 16), 60, 1.0, (0.86, 0.94, 1.0))
            if k % 2:
                GLINTS.append(((x + u, y - side * 7, z + 8), 0.035, "lamp"))
        o = lamp((x, y - side * 10, 505), (x - 120, bend(x), 0), (100, 45), 30, (0.8, 0.9, 1.0))
        o.visible_glossy = i % 2 == 0
    for side, colour in ((-1, (0.62, 0.8, 1.0)), (1, (1.0, 0.82, 0.62))):  # what falls on the people
        lamp((-900, side * 240, 430), (-900, side * 420, 60), (3400, 120), 16, colour).visible_glossy = False
        lamp((-900, side * 120, 400), (-900, side * 60, 0), (3400, 60), 9, colour).visible_glossy = False
    # One bridge with a row of red lamps under it.
    x = -1690
    box((x - 26, bend(x) - 230, 196), (x + 26, bend(x) + 230, 236), steel)
    for k in range(5):
        shine((x + 27, bend(x) - 52 + 26 * k - 6, 204), (x + 29, bend(x) - 52 + 26 * k + 6, 216), 12, 1.0, (1.0, 0.05, 0.02))
    if sparks:  # a floor that touches the road: hundreds of tiny ones, which fly on almost as fast as the car
        x, speed = sparks
        looks = [plain(f"spark{k}", c, 0.5, glow=g) for k, (c, g) in enumerate((((1.0, 0.80, 0.45), 130), ((1.0, 0.42, 0.10), 70), ((1.0, 0.14, 0.02), 26)))]
        for k in range(5):
            keeps, points, faces, kinds_ = 0.93 - 0.11 * k, [], [], []
            for _ in range(110):
                age = pick.random() ** 1.7
                behind = 40 + (30 + 190 * k) * age + pick.uniform(0, 26)
                bounce = abs(math.sin(math.pi * (1.0 + 2.2 * age * pick.uniform(0.6, 1.4))))
                p = (x + behind, pick.gauss(0, 4 + 34 * age), 0.5 + (3 + 20 * pick.random() ** 2) * bounce * (1 - 0.5 * age))
                r, long = pick.uniform(0.05, 0.14) * (1 - 0.5 * age), pick.uniform(0.4, 2.6)
                up = pick.uniform(-0.3, 0.3)
                first = len(points)
                for a, e in ((0, 0.4), (long, 1.0)):
                    for q in range(4):
                        points.append(at(p[0] + a, p[1] + e * r * math.cos(q * math.pi / 2), max(0.1, p[2] + up * a + e * r * math.sin(q * math.pi / 2)))[:])
                faces += [(first + q, first + (q + 1) % 4, first + 4 + (q + 1) % 4, first + 4 + q) for q in range(4)] + [tuple(first + 4 + q for q in range(4))]
                kinds_ += [0 if age < 0.18 else 1 if age < 0.6 else 2] * 5
            mesh = bpy.data.meshes.new("sparks")
            mesh.from_pydata(points, [], faces)
            for look in looks:
                mesh.materials.append(look)
            mesh.polygons.foreach_set("material_index", kinds_)
            o = bpy.data.objects.new("sparks", mesh)
            bpy.context.collection.objects.link(o)
            bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
            for frame in (0, 2):
                o.location.x = -(frame - 1) * speed * keeps * SCALE
                o.keyframe_insert("location", index=0, frame=frame)


def mirrored(seconds: float, power: float, stars: float) -> None:
    """What the wet floor shows to somebody who looks straight down: the stadium over us, ring after ring of small
    lights, the lamps of its roof, and cameras that fire. Only mirrors see it."""
    pick = np.random.default_rng(31)
    small, lamp_ = _ball("mirrored light", (0.75, 0.87, 1.0), 60 * power), _ball("mirrored lamp", (0.9, 0.95, 1.0), 170 * power)
    fire = _ball("mirrored flash", (0.9, 0.95, 1.0), 900 * max(power, stars))
    now = np.random.default_rng((8, round(seconds * FPS_)))
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=2600 * SCALE, fill_type="NGON", location=at(-900, 0, 1900))
    sky = bpy.context.object  # the dark under the roof is not black: it is full of breath and light
    sky.data.materials.append(plain("mirrored roof", (0.0, 0.0, 0.0), 1.0))
    body = sky.data.materials[0].node_tree.nodes["Principled BSDF"]
    body.inputs["Emission Color"].default_value, body.inputs["Emission Strength"].default_value = (0.10, 0.17, 0.32, 1), 0.10 * max(power, 0.35 * bool(stars))
    sky.visible_camera = sky.visible_diffuse = sky.visible_shadow = sky.visible_transmission = False
    for ring_ in range(9):
        r = 210 + 95 * ring_
        for k in range(int(r / 11)):
            if pick.random() < 0.30:
                continue
            a = math.tau * (k + 0.4 * pick.random()) / int(r / 11)
            o = bpy.data.objects.new("mirrored", fire if stars and pick.random() < 0.10 else small)
            o.location = at(-900 + r * 1.35 * math.cos(a), r * math.sin(a), 1500 - 45 * ring_)
            o.scale = [2.7 * pick.lognormal(0, 0.45)] * 3
            o.visible_camera = o.visible_diffuse = o.visible_shadow = o.visible_transmission = False
            bpy.context.collection.objects.link(o)
    for k in range(26):
        a = math.tau * k / 26
        o = bpy.data.objects.new("mirrored", lamp_)
        o.location, o.scale = at(-900 + 620 * math.cos(a), 430 * math.sin(a), 1500), (15, 6, 2)
        o.rotation_euler = (0, 0, a + math.pi / 2)
        o.visible_camera = o.visible_diffuse = o.visible_shadow = o.visible_transmission = False
        bpy.context.collection.objects.link(o)
    if power:
        for _ in range(14):  # they fire now, one here, one there
            a, r = now.uniform(0, math.tau), now.uniform(250, 1000)
            o = bpy.data.objects.new("mirrored", fire)
            o.location, o.scale = at(-900 + 1.35 * r * math.cos(a), r * math.sin(a), 1300), [3.4] * 3
            o.visible_camera = o.visible_diffuse = o.visible_shadow = o.visible_transmission = False
            bpy.context.collection.objects.link(o)


FPS_ = 24
