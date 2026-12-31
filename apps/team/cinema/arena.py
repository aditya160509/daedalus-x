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
    phone, warm = _ball("phone", (0.75, 0.88, 1.0), 14 * phones), _ball("warm phone", (1.0, 0.7, 0.35), 7 * phones)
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
            _stand_up(kinds, eye, lens, (x, y, z + 9 * jump), inward, 0.94 + 0.13 * d[1], d[6], warm if d[2] < 0.2 else phone)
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
        dead, power = pick.random() < 0.1, pick.uniform(0.7, 1.2) * bright
        cold = (0.62 + pick.uniform(-0.06, 0.06), 0.8, 1.0)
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
    for x, y, k in ((-1500, 0, 1.0), (900, 700, 0.8), (900, -700, 1.1), (-300, 900, 0.7), (-300, -900, 0.9)):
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
            band(*[(-905 + q * math.cos(w), q * math.sin(w)) for q, w in ((r, u), (r, v), (r + 9, v), (r + 9, u))])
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
    mesh.materials.append(plain("skid", (0.004, 0.004, 0.004), 0.35))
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
    if sparks:
        fire, (x, speed) = plain("spark", (1.0, 0.42, 0.08), 0.5, glow=60), sparks
        for _ in range(46):  # a floor that touches the road
            age = pick.random() ** 1.4
            p = (x + 40 + 320 * age, pick.gauss(0, 5 + 46 * age), max(0.4, 26 * age * pick.random() - 14 * age * age + 1))
            long = speed * pick.uniform(0.15, 0.5) * (1 - 0.6 * age)
            tube(p, (p[0] + long, p[1] + 0.16 * long * pick.uniform(-1, 1), max(0.2, p[2] + pick.uniform(-3, 4))), 0.18 + 0.22 * pick.random(), fire)
