"""The dive: one lens without a cut, from high over Silverstone down into our front wheel, where time stops.

After the first shot of the titles of *F1 The Movie*: first a place, then a dot, then a machine. The roof of a stand covers
the lower half of the picture just where the lens falls from the land to the road. Theirs ends at the eyes of the driver, ours
in the hub, and in there stands the watch.

`lap.py` builds the scene, here is only the way of the lens, and what hangs in the air when the clock stands still.
"""

import math
from functools import cache

import bpy
import drive3
import kit
import land
import numpy as np
from kit import SCALE
from mathutils import Vector
from scipy.interpolate import PchipInterpolator

LONG = 290
STOPS = 226  # the picture on which the world stands still
STAND = 4090.0  # metres after the start line: eighty-six metres of roof, and the sun behind it
SPOT = STOPS  # the scene is turned for the place where it ends
NEAR = 28.3 * 35 / (0.95 * 36 / 2.35)  # mm before the tyre at which it is as large as the first wheel of the watch


@cache
def seat():
    """The middle of the stand's roof on the map, the direction in which one looks over it, and the height of the roof."""
    at, way, _ = land.track(np.array(STAND))
    best = None
    for p, _, shut in land.things("stand"):
        if shut and len(p) > 4:
            far = np.hypot(*(p[:-1].mean(0) - at[:2]))
            if best is None or far < best[0]:
                best = (far, p[:-1])
    p = best[1]
    d = np.roll(p, -1, 0) - p
    along = d[np.hypot(*d.T).argmax()]
    along /= np.hypot(*along)
    out = np.array((along[1], -along[0]))
    if (at[:2] - p.mean(0)) @ out < 0:
        out = -out
    steps = min(24, np.ptp((p - p.mean(0)) @ out) / 0.85)
    middle = p.mean(0)
    return middle, out, float(land.height(*middle)) + 1.2 + 0.42 * int(steps) + 4.4


@cache
def high():
    """From the sky to the edge of the roof. Distance behind the stand, sideways, height over the roof, and the place it looks at."""
    rows = [  # picture, behind, aside, over the roof (m); aim: before the stand, aside, over the ground
        (-8, 1010, 470, 400, 200, -545, 0),
        (40, 800, 362, 316, 190, -470, 0),
        (78, 375, 160, 122, 150, -210, 0),
        (100, 108, 34, 16, 105, -46, 0),
        (112, 10, -12, 3.2, 66, -26, 0),
        (122, -30, -52, 0.6, 40, -60, 0),
        (150, -60, -200, -6, 40, -200, 0),
    ]
    return PchipInterpolator([r[0] for r in rows], np.array([r[1:] for r in rows], float))


@cache
def beside():
    """In mm of our car, which drives to -x: eye, aim, lens. The last ones are the way into the watch."""
    rows = [
        (100, 1500, -2100, 900, 40, 0, 20, 30),
        (122, 900, -1500, 560, 40, 0, 20, 31),
        (140, 420, -760, 190, 46, 0, 22, 33),
        (160, 130, -430, 62, 50, 0, 25, 34),
        (180, 48, -318, 27, 46, 0, 24, 35),
        (202, 14, -236, 18, 30, -8, 20, 35),
        (STOPS, 3, -150, 14.9, 8, -33, 14.8, 35),
        (STOPS + 24, 0.4, -33 - NEAR - 24, 14.3, 0.4, -33, 14.2, 35),
        (STOPS + 44, 0, -33 - NEAR + 6, 14.15, 0, -33, 14.15, 35),
        (LONG - 1, 0, -33 - 13, 14.15, 0, -33, 14.15, 35),  # and on, until the hub is all there is
    ]
    return PchipInterpolator([r[0] for r in rows], np.array([r[1:] for r in rows], float))


def raw(f: float) -> np.ndarray:
    """Eye and aim in metres of the scene, lens, and the sharp place."""
    import lap

    here, v = lap.spot("dive"), beside()(max(100.0, min(f, LONG - 1.0)))
    way = lap.stand("dive", 0, f, leaning=f > STOPS - 1)
    near = np.array([*(way @ (Vector(v[:3]) * SCALE)), *(way @ (Vector(v[3:6]) * SCALE))])
    middle, out, roof = seat()
    w, side = high()(min(f, 150.0)), np.array((out[1], -out[0]))
    a = middle - out * w[0] + side * w[1]
    b = middle + out * w[3] + side * w[4]
    far = np.array([*here.place((*a, roof + w[2])), *here.place((*b, float(land.height(*b)) + w[5]))])
    go, turn = float(drive3.blend(f, 102, 152)), float(drive3.blend(f, 96, 138))
    return np.r_[far[:3] * (1 - go) + near[:3] * go, far[3:] * (1 - turn) + near[3:] * turn, 24 + (v[6] - 24) * go]


@cache
def smoothed():
    """A lens has weight: the mean over nine pictures while it flies, none at the end, where it must be exact."""
    t = np.arange(-8, LONG + 8, 0.5)
    v = np.stack([raw(x) for x in t])
    w = np.hanning(19)
    w /= w.sum()
    return t, np.stack([np.convolve(np.pad(c, 9, "edge"), w, "valid") for c in v.T], -1), v


def eye(f: float):
    t, calm, exact = smoothed()
    sharp = float(drive3.blend(f, 150, 176))  # beside the car its own steps of movement count, not the mean
    v = np.array([np.interp(f, t, calm[:, k]) for k in range(7)]) if sharp < 1 else 0
    v = v * (1 - sharp) + raw(f) * sharp if sharp > 0 else v
    second = f / 24
    shake = 0.05 * float(drive3.blend(f, 122, 165) * (1 - drive3.blend(f, STOPS - 3, STOPS)))
    v[3:6] += shake * np.array([float(drive3.hum(second, 480 + k, 2.6)) for k in range(3)])
    stop = 8.0 if f < STOPS else 6.3
    return Vector(v[:3]) / SCALE, Vector(v[3:6]) / SCALE, float(v[6]), stop, Vector(v[3:6]) / SCALE


def low_way(here) -> list:
    """Places of the map that must be free, because the lens passes there near the ground."""
    out = []
    for f in range(112, STOPS, 3):
        p = here.back(eye(f)[0] * SCALE)
        if p[2] - float(land.height(p[0], p[1])) < 9:
            out.append((p[0], p[1], 5.0))
    return out


def hang(f: float) -> None:
    """When time stands one sees what was only streaks before: each drop, round the wheel and up to the lens."""
    import lap

    if f < STOPS - 0.5:
        return
    way, pick = lap.stand("dive", 0, f, leaning=False), np.random.default_rng(21)
    kit.drops((0, 0, 0), 0, (0, 0, 0))
    lenses = [np.array(eye(g)[0]) for g in range(STOPS, LONG, 2)]
    for k in range(520):
        if k < 300:  # thrown up by the front wheel: a fan that stands
            a, r0 = pick.uniform(-0.2, 2.5), 15 + 46 * pick.random() ** 1.6
            p = Vector((r0 * math.cos(a), pick.uniform(-62, -18), 14 + r0 * math.sin(a) * 0.8))
        else:
            p = Vector((pick.uniform(-130, 150), pick.uniform(-170, 40), 1 + 80 * pick.random() ** 1.5))
        if p.z < 0.6 or (math.hypot(p.x, p.z - 14.15) < 15.5 and -48 < p.y < -16):
            continue
        r = 0.22 * pick.lognormal(0, 0.6)
        q = way @ (p * SCALE) / SCALE
        if min(np.linalg.norm(np.array(q) - lens) for lens in lenses) < 5.0 + 9 * r:  # the lens goes between them
            continue
        o = bpy.data.objects.new("drop", kit._wobbled(bpy.data.meshes["drop"], k % 7))
        o.location, o.scale = q * SCALE, (r * SCALE,) * 3
        kit.group("water").objects.link(o)


if __name__ == "__main__":  # the way as numbers: height over the ground, speed, distance to the car
    import sys
    from pathlib import Path

    import lap

    land.FOLDER[0] = Path(sys.argv[1]).resolve().parent
    here = lap.spot("dive")
    print("stand", [np.round(x, 1) for x in seat()])
    last = None
    for f in range(0, LONG, 6):
        where = eye(f)[0] * SCALE
        p = here.back(where)
        car = lap.stand("dive", 0, f, leaning=False) @ Vector((1.3, 0, 0.4))
        c = drive3.state("dive", 0, f)
        _, way, wide = land.track(np.array(c["s"]))
        print(f, f"over ground {p[2] - float(land.height(p[0], p[1])):6.1f}  to car {(where - car).length:6.1f}  speed {0 if last is None else (where - last).length * 4:6.0f} m/s  car s {c['s']:.0f} {c['v'] * 3.6:.0f} km/h d {c['d']:.1f} half {wide.round(1)}")
        last = where
