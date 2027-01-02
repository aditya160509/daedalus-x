"""The dive: one lens without a cut, from high over Silverstone down into our front wheel, where time stops.

The way of the lens is measured in the first shot of the titles of *F1 The Movie* and repeated: first a place, then a dot, then a machine. The roof of a stand covers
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

LONG = 356
STOPS = drive3.STILL  # the picture on which the world stands still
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


# Measured in the first shot of the film, by the second of that film. Before the roof: how far behind the stand, how far over its
# roof (m), how much of the picture's height lies over the horizon, and how far the lens looks aside (degrees).
GLIDE = ((4, 815, 112, 0.37, -3), (7.5, 650, 90, 0.37, -2), (10, 520, 70, 0.37, -1), (12, 405, 55, 0.35, 0), (13, 285, 43, 0.31, 1), (14, 158, 28, 0.24, 2), (14.5, 104, 21, 0.18, 2.5), (15, 62, 15.6, 0.12, 3), (15.5, 27, 10.4, 0.04, 4), (16, 3, 5.6, -0.04, 5), (16.3, -12, 3.9, -0.12, 5.5), (16.7, -42, 2.4, -0.24, 6), (17.8, -84, 1, -0.5, 6))
# Beside the car: how much of the picture's width it fills, where its middle stands (from the left, from the top), how far the
# lens is before it, and how far over it (degrees).
CHASE = ((15, 0.030, 0.84, 0.66, 62, 11), (16.17, 0.05, 0.78, 0.68, 56, 12), (16.5, 0.08, 0.736, 0.68, 50, 14), (16.83, 0.10, 0.72, 0.69, 44, 16), (17.17, 0.13, 0.705, 0.71, 38, 17), (17.5, 0.19, 0.665, 0.73, 33, 17), (17.83, 0.25, 0.62, 0.71, 28, 16), (18.17, 0.34, 0.60, 0.67, 24, 15), (18.5, 0.46, 0.60, 0.60, 20, 14), (18.83, 0.50, 0.56, 0.50, 17, 13), (19.17, 0.56, 0.54, 0.47, 14, 12), (19.5, 0.60, 0.54, 0.48, 12, 11), (20, 0.73, 0.535, 0.48, 9, 9), (20.5, 0.78, 0.53, 0.50, 7, 7.5), (21, 0.92, 0.51, 0.50, 5, 6), (21.5, 1.08, 0.50, 0.50, 3, 5), (22, 1.3, 0.48, 0.50, 2, 4.5))
LENS, CAR = 35.0, 205.0  # mm; length of our car
OVER = 15.85  # the second in which the lens leaves the land and belongs to the car


@cache
def _tables():
    at = lambda rows: PchipInterpolator([r[0] for r in rows], np.array([r[1:] for r in rows], float))  # noqa: E731
    return at(GLIDE), at(CHASE)


def second(f: float) -> float:
    """Which second of their film our picture shows: the swing as fast as theirs, the long glide before it one and a half times."""
    return float(PchipInterpolator((-12, 0, 50, 100, 124, STOPS, LONG), (4.4, 5.25, 9.2, 13.25, 15.0, 22.0, 24.67))(f))


@cache
def beside():
    """In mm of our car, which drives to -x: eye, aim, lens: from where their way ends, into the watch."""
    rows = [
        (STOPS - 26, 20, -208, 24, 30, -8, 20, 35),
        (STOPS, 3, -150, 14.9, 8, -33, 14.8, 35),
        (STOPS + 24, 0.4, -33 - NEAR - 24, 14.3, 0.4, -33, 14.2, 35),
        (STOPS + 44, 0, -33 - NEAR + 6, 14.15, 0, -33, 14.15, 35),
        (LONG - 1, 0, -33 - 13, 14.15, 0, -33, 14.15, 35),  # and on, until the hub is all there is
    ]
    return PchipInterpolator([r[0] for r in rows], np.array([r[1:] for r in rows], float))


def chase(t: float) -> np.ndarray:
    """Eye and aim in mm of the car, so that it stands in the picture as theirs does."""
    w, u, v, ahead, up = _tables()[1](t)
    d = CAR * LENS / 36 / w
    a, e = math.radians(ahead), math.radians(up)
    to = np.array((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e)))  # ahead is -x, we look at its left side
    car, right = np.array((52.0, 0, 15)), np.array((math.cos(a), -math.sin(a), 0))
    eye_ = car - to * d
    wide = d * 36 / LENS
    aim = car - right * (u - 0.5) * wide + np.array((0, 0, 1)) * (v - 0.5) * wide / 2.39 / math.cos(e)
    return np.r_[eye_, aim]


def raw(f: float) -> np.ndarray:
    """Eye and aim in metres of the scene, lens, and the sharp place."""
    import lap

    here, t = lap.spot("dive"), second(f)
    way = lap.stand("dive", 0, f, leaning=f > STOPS - 1)
    last = float(drive3.blend(f, STOPS - 26, STOPS - 2))
    near = chase(min(t, 22.0)) * (1 - last) if last < 1 else 0
    if last > 0:
        near = near + beside()(min(max(f, STOPS - 26.0), LONG - 1.0))[:6] * last
    near = np.array([*(way @ (Vector(near[:3]) * SCALE)), *(way @ (Vector(near[3:]) * SCALE))])
    if t > OVER + 1.9:
        return np.r_[near, LENS]
    middle, out, roof = seat()
    behind, over, sky_, aside = _tables()[0](min(t, 17.8))
    side = np.array((out[1], -out[0]))
    a = math.radians(aside)
    look = out * math.cos(a) + side * math.sin(a)
    down = math.atan((0.5 - sky_) * 36 / 2.39 / LENS)  # the horizon stands where theirs stands
    eye_ = np.array((*(middle - out * behind + side * 14 * float(drive3.blend(t, 11, 15.5))), roof + over))
    aim = eye_ + np.array((*(look * math.cos(down)), -math.sin(down))) * 260
    far = np.array([*here.place(eye_), *here.place(aim)])
    go, turn = float(drive3.blend(t, OVER - 0.35, OVER + 1.9)), float(drive3.blend(t, OVER - 0.45, OVER + 1.3))
    one, two = far[3:] - far[:3], near[3:] - near[:3]  # directions are blended, not places: no swing of the head on the way
    eye_ = far[:3] * (1 - go) + near[:3] * go
    way_ = one / np.linalg.norm(one) * (1 - turn) + two / np.linalg.norm(two) * turn
    return np.r_[eye_, eye_ + way_ * max(3.0, np.linalg.norm(two) * go + 260 * (1 - go)), LENS]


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
    sharp = float(drive3.blend(f, 188, 214))  # beside the car its own steps of movement count, not the mean
    v = np.array([np.interp(f, t, calm[:, k]) for k in range(7)]) if sharp < 1 else 0
    v = v * (1 - sharp) + raw(f) * sharp if sharp > 0 else v
    clock = f / 24
    shake = 0.05 * float(drive3.blend(f, 168, 225) * (1 - drive3.blend(f, STOPS - 3, STOPS)))
    v[3:6] += shake * np.array([float(drive3.hum(clock, 480 + k, 2.6)) for k in range(3)])
    stop = 8.0 if f < STOPS else 6.3
    return Vector(v[:3]) / SCALE, Vector(v[3:6]) / SCALE, float(v[6]), stop, Vector(v[3:6]) / SCALE


def long_roof() -> np.ndarray:
    """Their stand is wider than the picture while one flies over it. So ours grows along its own line, as far as the track allows."""
    middle, out, _ = seat()
    side = np.array((out[1], -out[0]))
    return np.array([middle + side * u + out * v for u, v in ((-84, -10.5), (150, -10.5), (150, 10.5), (-84, 10.5), (-84, -10.5))])


def low_way(here) -> list:
    """Places of the map that must be free, because the lens passes there near the ground."""
    out = []
    for f in range(128, STOPS, 3):
        p = here.back(eye(f)[0] * SCALE)
        if p[2] - float(land.height(p[0], p[1])) < 17:
            out.append((p[0], p[1], 13.0))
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
