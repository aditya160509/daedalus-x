"""Inside the wheel: a machine of gears. It is a picture of precision, not a part of the car.

The cut from the wheel to the first gear is made on three rings that stand in the same place in
both: the edge of the tyre, the edge of the cover, the centre. (The idea is Leon Lin's, from
"Escapement"; the gears here are our own.)
"""

import math

import bpy
import metal
import numpy as np

RIM, COVER, CENTRE = 14.15, 9.6, 3.0  # mm, measured on the real wheel
GOLD = ((0.93, 0.6, 0.24), (0.5, 0.27, 0.09))
BRASS = ((0.72, 0.5, 0.24), (0.3, 0.17, 0.07))
STEEL = ((0.55, 0.56, 0.58), (0.27, 0.27, 0.28))
BLACK = ((0.09, 0.09, 0.095), (0.035, 0.035, 0.037))


def outline(teeth: int, tip: float) -> list[tuple[float, float]]:
    """A wheel's edge: teeth with sloped flanks, rounded tips and rounded roots."""
    size = 2 * tip / (teeth + 2)
    middle, step = tip - size, 2 * math.pi / teeth
    shape = ((-0.25, -1.15), (-0.2, -0.6), (-0.165, 0), (-0.12, 0.6), (-0.085, 0.9), (-0.04, 1))
    shape += tuple((-a, r) for a, r in reversed(shape))
    shape += ((0.33, -1.25), (0.5, -1.28), (0.67, -1.25))
    points = []
    for k in range(teeth):
        for a, r in shape:
            angle, radius = (k + a) * step, middle + r * size
            points.append((radius * math.cos(angle), radius * math.sin(angle)))
    return points


def window(k: int, arms: int, low: float, high: float, wide: float) -> list[tuple[float, float]]:
    """The opening between two arms. Its corners are rounded, as a cutter leaves them."""
    a, b = 2 * math.pi * k / arms, 2 * math.pi * (k + 1) / arms
    corner, points = (high - low) * 0.16, []

    def place(r: float, side: int, inset: float) -> tuple[float, float]:
        lean = math.asin(min(0.95, (wide / 2 + inset) / r))
        angle = a + lean if side < 0 else b - lean
        return r * math.cos(angle), r * math.sin(angle)

    turn = [corner * (1 - math.sin(u * math.pi / 2 / 6)) for u in range(7)]
    for u in range(7):
        points.append(place(low + turn[6 - u] - 0 * corner, -1, turn[u]))
    for u in range(7):
        points.append(place(high - turn[u], -1, turn[6 - u]))
    start = math.atan2(points[-1][1], points[-1][0])
    end_point = place(high, 1, corner)
    end = math.atan2(end_point[1], end_point[0])
    end += 2 * math.pi if end < start else 0
    points += [(high * math.cos(v), high * math.sin(v)) for v in np.linspace(start, end, 16)[1:-1]]
    for u in range(7):
        points.append(place(high - turn[6 - u], 1, turn[u]))
    for u in range(7):
        points.append(place(low + turn[u], 1, turn[6 - u]))
    return points


def ring(r: float, n=160) -> list[tuple[float, float]]:
    return [(r * math.cos(a), r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, n + 1)[:-1]]


def plate(loops, where, thick: float, turn: float, look, at, unit: float, edge=0.12) -> None:
    """A flat part cut from sheet, facing the camera along y, with a real broken edge."""
    curve = bpy.data.curves.new("plate", "CURVE")
    curve.dimensions, curve.fill_mode = "2D", "BOTH"
    curve.extrude = (thick / 2 - edge) * unit
    curve.bevel_depth, curve.bevel_resolution, curve.offset = edge * unit, 2, -edge * unit
    for loop in loops:
        line = curve.splines.new("POLY")
        line.points.add(len(loop) - 1)
        line.points.foreach_set("co", [v for x, y in loop for v in (x * unit, y * unit, 0, 1)])
        line.use_cyclic_u = True
    curve.materials.append(look)
    o = bpy.data.objects.new("plate", curve)
    o.location = at(*where)
    o.rotation_mode = "XYZ"
    o.rotation_euler = (math.pi / 2, 0, 0)
    o.delta_rotation_euler = (0, 0, 0)
    o.rotation_euler.rotate_axis("Z", turn)
    bpy.context.collection.objects.link(o)


def finish(where, colours, at, unit: float):
    p = at(*where)
    return metal.turned((p.x, p.z), unit, "y", *colours, age=0.72)


def gear(where, tip, teeth, thick, arms, turn, colours, at, unit) -> None:
    """One wheel of the machine: teeth, rim, arms, a hub with a collar and a polished pin."""
    look, bare = finish(where, colours, at, unit), finish(where, STEEL, at, unit)
    size = 2 * tip / (teeth + 2)
    rim, hub = tip - 2.3 * size - tip * 0.1, tip * 0.2
    loops = [outline(teeth, tip), ring(hub * 0.42, 48)]
    loops += [window(k, arms, hub, rim, tip * 0.13) for k in range(arms)]
    plate(loops, where, thick, turn, look, at, unit)
    x, y, z = where
    front = y - thick / 2
    plate([ring(hub * 0.86), ring(hub * 0.42, 48)], (x, front, z), thick * 0.5, 0, bare, at, unit)
    plate([ring(hub * 0.44, 64)], (x, y, z), thick * 2.4, 0, bare, at, unit, 0.2)


def twin(where, turn: float, at, unit: float) -> None:
    """The gear that stands exactly where the wheel stood: dark edge, bright ring, bright centre."""
    x, y, z = where
    dark, gold = finish(where, BLACK, at, unit), finish(where, GOLD, at, unit)
    bare = finish(where, STEEL, at, unit)
    plate([outline(44, RIM), ring(COVER + 0.35)], where, 5, turn, dark, at, unit)
    plate([ring(COVER + 0.5), ring(COVER - 0.35)], (x, y - 2.3, z), 1.6, 0, bare, at, unit)
    loops = [ring(COVER - 0.3), ring(CENTRE * 0.4, 48)]
    loops += [window(k, 6, CENTRE + 0.5, COVER - 1.5, 1.5) for k in range(6)]
    plate(loops, where, 3, turn, gold, at, unit)
    plate([ring(CENTRE), ring(CENTRE * 0.62)], (x, y - 2, z), 2.4, 0, bare, at, unit)
    plate([ring(CENTRE * 0.6, 64)], (x, y - 1.5, z), 3, 0, gold, at, unit, 0.25)


AXLE = -53.9  # where the front wheel stands along the car
START, FINISH = (AXLE, -33.0, 14.15), (AXLE, 330.0, 14.15)
SPIN = 0.25  # turns of the first gear during the shot


def build(t: float, at, unit: float) -> None:
    turn = 2 * math.pi * SPIN * t
    twin(START, -turn, at, unit)
    twin(FINISH, -turn * 2, at, unit)
    pick = np.random.default_rng(5)
    colours = (GOLD, BRASS, STEEL, GOLD, BRASS)
    for layer in range(15):
        y = -8 + layer * 21.0
        # A big wheel beside the way, and smaller ones that mesh with it and drive each other.
        side = 1 if layer % 2 else -1
        tip = pick.uniform(17, 34)
        lean = pick.uniform(-0.9, 0.9)
        x, z = side * (tip + 7.5) * math.cos(lean), 14 + (tip + 7.5) * math.sin(lean)
        teeth, sense = int(tip * 1.7), 1 if layer % 3 else -1
        size, angle = 2 * tip / (teeth + 2), sense * turn * 14 / tip
        arms = int(pick.integers(4, 7))
        gear((AXLE + x, y, z), tip, teeth, 3.2, arms, angle, colours[layer % 5], at, unit)
        for _ in range(3):
            n = int(pick.integers(12, 34))
            r = size * (n + 2) / 2
            way = pick.uniform(0, 2 * math.pi)
            gap = tip + r - 2 * size
            px, pz = x + gap * math.cos(way), z + gap * math.sin(way)
            if math.hypot(px, pz - 14) < r + 6.5:  # nothing stands in the way of the camera
                continue
            # Its teeth fall into the gaps of the big wheel.
            mesh = way + math.pi - (way - angle) * -teeth / n + math.pi / n
            look = colours[int(pick.integers(0, 5))]
            gear((AXLE + px, y, pz), r, n, 3.6, 4 if n < 22 else 5, mesh, look, at, unit)
    # The back: large, slow, dark.
    for k in range(9):
        way = k * 2 * math.pi / 9
        gear(
            (AXLE + 74 * math.cos(way), 352, 14 + 60 * math.sin(way)),
            30,
            52,
            4,
            5,
            turn,
            BRASS,
            at,
            unit,
        )


def path(t: float):
    """Straight on at first, then through an opening of the first gear, and straight on again."""
    d = 28.3 * 50 / (0.95 * 36 / 2.35)
    end = 28.3 * 28 / (0.95 * 36 / 2.35)
    k = max(0.0, (t - 0.06) / 0.94)
    go = k * k * (3 - 2 * k) * 0.55 + k * 0.45
    y = START[1] - d + go * (FINISH[1] - end - START[1] + d)
    away = math.sin(math.pi * min(1.0, max(0.0, go / 0.62))) ** 1.0 * 6.0
    x, z = away * math.cos(0.5), 14.15 + away * math.sin(0.5)
    ahead = min(FINISH[1], y + 95)
    look = (AXLE + x * 0.35, ahead, 14.15 + (z - 14.15) * 0.35)
    return (AXLE + x, y, z), look, (AXLE, min(FINISH[1], max(START[1], y + 46)), 14.15)


def shifted(lamp):
    """The same lamp, with places given from the front axle."""

    def put(where, to, *rest, **more):
        return lamp((where[0] + AXLE, *where[1:]), (to[0] + AXLE, *to[1:]), *rest, **more)

    return put


def head_on(lamp, k: float) -> None:
    """The light on both sides of the cut: from the side, so that only the rings answer."""
    white, cold, lamp = (1.0, 0.95, 0.9), (0.5, 0.72, 1.0), shifted(lamp)
    lamp((-60, -70, 70), (0, -33, 14), (70, 10), 7 * k, white)
    lamp((70, -46, 40), (0, -33, 14), (14, 90), 3.4 * k, cold)
    lamp((0, -160, 90), (0, -33, 14), (90, 20), 1.6 * k, white)


def light(t: float, lamp, eye) -> None:
    head_on(lamp, 1.0)
    y = eye[1]
    white, warm, cold = (1.0, 0.95, 0.9), (1.0, 0.8, 0.58), (0.5, 0.72, 1.0)
    lamp = shifted(lamp)
    # A lamp above the way keeps ahead of the camera; cold light stands far behind.
    lamp((-46, y + 40, 78), (14, y + 86, 10), (90, 16), 9, white)
    lamp((58, y + 70, -18), (0, y + 120, 16), (80, 12), 6, warm)
    lamp((0, 300, 120), (0, 200, 10), (160, 30), 5, cold)
    lamp((-60, 268, 70), (0, 330, 14), (70, 10), 7, white)
    lamp((70, 290, 40), (0, 330, 14), (14, 90), 3.4, cold)
