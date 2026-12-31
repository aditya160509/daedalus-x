"""Everything outside the garage: the stands and their people, the ring of lamps, the race track."""

import math
import random

import bpy
import metal
import numpy as np
from kit import COLD, GLINTS, SCALE, at, box, lamp, plain, shine
from mathutils import Vector

CENTRE, INNER, ROWS = (-300.0, 0.0), (1500.0, 1080.0), 38
DEEP, RISE = 33.0, 18.0  # one row: 82 cm deep and 45 cm high in the world of the film
BEAT = 60 / 87.4


def _merge(parts) -> object:
    """Balls and bones as one mesh: (centre, radii, material) in millimetres."""
    points, faces, kinds = [], [], []
    n, m = 10, 6
    for centre, radii, kind in parts:
        first = len(points)
        for j in range(m + 1):
            a = math.pi * j / m
            for i in range(n):
                b = 2 * math.pi * i / n
                ball = (math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a))
                points.append([(c + r * v) * SCALE for c, r, v in zip(centre, radii, ball, strict=True)])
        for j in range(m):
            for i in range(n):
                k, right = first + j * n, (i + 1) % n
                faces.append((k + i, k + n + i, k + n + right, k + right))
                kinds.append(kind)
    mesh = bpy.data.meshes.new("figure")
    mesh.from_pydata(points, [], faces)
    mesh.polygons.foreach_set("material_index", kinds)
    mesh.shade_smooth()
    return mesh


def _many(name: str, colours, rough: float):
    """One paint in many colours: every copy takes its own."""
    look = bpy.data.materials.new(name)
    tree = look.node_tree
    pick = tree.nodes.new("ShaderNodeValToRGB")
    pick.color_ramp.interpolation = "CONSTANT"
    steps = pick.color_ramp.elements
    while len(steps) < len(colours):
        steps.new(0.5)
    for i, (step, colour) in enumerate(zip(steps, colours, strict=True)):
        step.position, step.color = i / len(colours), (*colour, 1)
    tree.links.new(tree.nodes.new("ShaderNodeObjectInfo").outputs["Random"], pick.inputs[0])
    body = tree.nodes["Principled BSDF"]
    tree.links.new(pick.outputs[0], body.inputs["Base Color"])
    body.inputs["Roughness"].default_value = rough
    return look


def _people() -> list:
    """Twelve kinds of people, 7 cm high in the car's scale. The first four hold their arms up."""
    cloth = _many("clothes", [(0.02, 0.03, 0.07), (0.16, 0.03, 0.025), (0.05, 0.07, 0.12), (0.035, 0.035, 0.04),
        (0.2, 0.21, 0.24), (0.03, 0.08, 0.14), (0.24, 0.17, 0.06), (0.015, 0.015, 0.02), (0.09, 0.1, 0.13),
        (0.3, 0.31, 0.33)], 0.85)  # fmt: skip
    skin = _many("skin", [(0.42, 0.24, 0.15), (0.2, 0.1, 0.055), (0.3, 0.16, 0.09), (0.55, 0.36, 0.26)], 0.6)
    hair = _many("hair", [(0.01, 0.008, 0.007), (0.03, 0.017, 0.01), (0.3, 0.2, 0.08), (0.02, 0.02, 0.02)], 0.7)
    kinds, pick = [], random.Random(5)
    for k in range(12):
        tall, wide = pick.uniform(0.9, 1.08), pick.uniform(0.85, 1.2)
        top = 54 * tall
        parts = [((0, 0, 20 * tall), (5.5 * wide, 7 * wide, 21 * tall), 0)]
        parts += [((0, 0, 42 * tall), (5.5 * wide, 9.2 * wide, 11 * tall), 0)]
        parts += [((0, 0, top + 7), (4.2, 3.9, 5.2), 1), ((0.9, 0, top + 8.6), (4.4, 4.3, 4.9), 2)]
        for side in (-1, 1):
            up = k < 3 or (k == 3 and side > 0)
            for u in (0.15, 0.4, 0.65, 0.9):
                if up:
                    p = (-2 - 3 * u, side * (9 * wide + 3 * u), 46 * tall + 27 * u)
                else:
                    p = (-3 - 6 * u, side * (9.6 * wide - 4 * u * (k % 3)), 46 * tall - 19 * u)
                parts.append((p, (2.2, 2.2, 4.6), 0 if u < 0.6 else 1))
        mesh = _merge(parts)
        for look in (cloth, skin, hair):
            mesh.materials.append(look)
        kinds.append(mesh)
    return kinds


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


def stands(eye, look, lens: float, seconds: float, wave=0.0, seed=3) -> None:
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
    phone = _merge([((0, 0, 0), (1.0, 1.0, 1.0), 0)])
    phone.materials.append(plain("phone", (0.75, 0.88, 1.0), 0.5, glow=14))
    warm = _merge([((0, 0, 0), (1.0, 1.0, 1.0), 0)])
    warm.materials.append(plain("warm phone", (1.0, 0.7, 0.35), 0.5, glow=7))
    link, count = bpy.context.collection.objects.link, 0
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
            # On the beat they rise and throw their arms up, in a wave that runs around the bowl.
            phase = (seconds / BEAT - 0.35 * d[3] + 1.5 * angle / math.pi) % 1
            jump = max(0.0, 1 - phase * 3) * wave * (0.4 + d[4])
            up = d[5] < 0.18 + 0.6 * wave * (phase < 0.45)
            kind = int(d[6] * 4) if up else 4 + int(d[6] * 8)
            o = bpy.data.objects.new("person", kinds[kind])
            o.location = at(x, y, z + 7 * jump)
            o.rotation_euler = (0, 0, math.atan2(y - CENTRE[1], x - CENTRE[0]) + 0.7 * (d[7] - 0.5))
            o.scale = [0.92 + 0.16 * d[1]] * 3
            link(o)
            count += 1
            if d[4] < 0.16 and row > 0:
                o = bpy.data.objects.new("light", warm if d[2] < 0.2 else phone)
                o.location = at(x - 5 * math.cos(angle), y - 5 * math.sin(angle) + 6, z + 58 + 10 * (up + jump))
                o.scale = [0.6 + 1.1 * d[3]] * 3
                o.visible_diffuse = False
                link(o)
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
        o = lamp((x, y, 1150), (CENTRE[0] - (x - CENTRE[0]) * 0.9, -y * 0.9, 250), (1300, 420), 13 * k * power, (0.5, 0.72, 1.0))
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
    bpy.context.collection.objects.link(bpy.data.objects.new("lines", mesh))


def track() -> None:
    """A straight at night, lit like day: boards, people as blobs, arches of lamps to count speed by."""
    pick = random.Random(4)
    white = plain("line", (0.7, 0.7, 0.68), 0.6)
    for y in (-92, 92):
        box((-2600, y - 2.5, 0.05), (900, y + 2.5, 0.25), white)
    for i in range(24):
        x = -2600 + 150 * i
        box((x, -1.6, 0.05), (x + 70, 1.6, 0.25), white)
    paints = [plain(f"hoard{i}", c, 0.45, glow=g) for i, (c, g) in enumerate((((0.42, 0.15, 0.02), 0.12),
        ((0.34, 0.36, 0.4), 0.1), ((0.015, 0.035, 0.12), 0.1), ((0.05, 0.05, 0.055), 0.0), ((0.2, 0.02, 0.015), 0.1)))]  # fmt: skip
    for side in (-1, 1):
        for i in range(30):
            x = -2600 + 118 * i
            box((x, side * 170 - 3, 0), (x + 114, side * 170 + 3, 44), paints[pick.randrange(5)])
    kinds = _people()
    for side in (-1, 1):
        for row in range(7):
            for i in range(130):
                if pick.random() < 0.1:
                    continue
                o = bpy.data.objects.new("person", kinds[pick.randrange(12)])
                o.location = at(-2600 + 26 * i + pick.uniform(-6, 6), side * (195 + 33 * row), 30 + 19 * row)
                o.rotation_euler = (0, 0, side * math.pi / 2 + pick.uniform(-0.4, 0.4))
                bpy.context.collection.objects.link(o)
    steel = metal.painted()
    for i in range(13):
        x = -2500 + 270 * i
        for side in (-1, 1):
            box((x - 4, side * 184 - 4, 0), (x + 4, side * 184 + 4, 262), steel)
        box((x - 5, -188, 256), (x + 5, 188, 266), steel)
        for k in range(6):
            y = -140 + 56 * k
            if pick.random() > 0.1:
                shine((x - 7, y - 17, 249), (x + 7, y + 17, 255), 24 * pick.uniform(0.7, 1.2), 1.0, (0.7, 0.86, 1.0))
    for side, colour in ((-1, (0.62, 0.8, 1.0)), (1, (1.0, 0.82, 0.62))):
        lamp((-900, side * 260, 420), (-900, side * -60, 20), (3400, 120), 9, colour).visible_glossy = False
