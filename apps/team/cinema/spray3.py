"""Water behind the cars: the closed formulas of RallyBench (`rallybench/spray_core.py`, Matthew Abides, MIT), fed with our drive.

Every drop is born at a known moment and follows a formula, so each picture can be made alone. Drops are real in Blender. The
fine mist is not: its parcels are written beside the picture, and `air3.py` puts them into it by their depth.

Near our own car the mist drifts with the flow that was calculated for this car (`air.bin`), black cars have the plain formula.
"""

import math
import sys
import types
from functools import cache
from pathlib import Path

import drive3
import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).parent
AMOUNT = {"race_q": 0.05, "race_r": 0.03, "race_s": 0.035, "dive": 0.05, "race_k": 0.10, "race_m": 0.03, "race_n": 0.10, "race_a": 0.6, "race_b": 0.10, "race_g": 0.035, "race_h": 0.02, "race_e": 0.16, "race_0": 0.06, "race_c": 0.34, "race_d": 0.004}  # at 80 m/s a tyre throws five times the water of a rally car


def noise(x, y, seed=0):
    """`vnoise` of RallyBench's `route.py`: smooth noise from a hash, equal on all machines."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - ix, y - iy
    fx, fy = (v * v * v * (v * (v * 6 - 15) + 10) for v in (fx, fy))

    def h(a, b):
        q = (a * 374761393 + b * 668265263 + seed * 2246822519) & 0xFFFFFFFF
        q = ((q ^ (q >> 13)) * 1274126177) & 0xFFFFFFFF
        return (q ^ (q >> 16)) / 4294967295.0 * 2 - 1

    return (h(ix, iy) * (1 - fx) + h(ix + 1, iy) * fx) * (1 - fy) + (h(ix, iy + 1) * (1 - fx) + h(ix + 1, iy + 1) * fx) * fy


@cache
def core(shot: str, k: int, home: tuple):
    """Their program with our car in place of theirs. Places are counted from `home`, so that small numbers stay exact."""
    r = drive3.run(shot, k)
    off = -r["t"][0]  # they count time from zero
    wheels = np.stack([r["ground"]] * 4, 1) - home[2]
    now = {n: r[n] for n in ("s", "d", "slide", "v", "yaw")} | {"t": r["t"] + off, "x": r["x"] - home[0], "y": r["y"] - home[1], "zb": r["ground"] - home[2], "ground": wheels, "wz": wheels}
    road, car = types.ModuleType("route"), types.ModuleType("hardpoints")
    road.L, road.Z, road.S = 8000.0, np.zeros(4001), None
    road._i, road.vnoise = (lambda s, z: np.zeros_like(np.asarray(s, float))), noise
    order = np.argsort(r["s"])
    road.heading = lambda s: np.interp(s, r["s"][order], (r["yaw"] - r["slide"])[order])
    road.surface = lambda s, d: {"water": np.interp(s, r["s"][order], r["water"][order])}
    car.TRACK_HALF, car.Y_FRONT_AXLE, car.Y_REAR_AXLE, car.TYRE_R, car.TYRE_W = 0.655, 1.3475, -1.6775, drive3.RADIUS, 0.36
    before = {n: sys.modules.get(n) for n in ("route", "hardpoints")}
    sys.modules |= {"route": road, "hardpoints": car}
    try:
        made = types.ModuleType(f"spray_core_{shot}_{k}")
        made.__file__ = str(HERE / "rallybench" / "spray_core.py")
        exec(compile(Path(made.__file__).read_text(), made.__file__, "exec"), made.__dict__)
    finally:
        for n, old in before.items():
            sys.modules.pop(n) if old is None else sys.modules.__setitem__(n, old)
    made._run = now
    made.Core.hit = lambda self, w, d: np.full(len(d["t"]), 9.0, np.float32)  # open wheels: nothing catches the water
    return made, off


def water(shot: str, k: int, f: float, home, thin=1.0):
    """Drops (place, speed, radius) and mist (place, how much, age) of one car at a picture, in metres from `home`."""
    made, off = core(shot, k, tuple(home))
    t = float(drive3.when(shot, f)) + off
    v = drive3.state(shot, k, f)["v"]
    share = AMOUNT.get(shot, 0.025) * thin * min(1.0, (38 / max(v, 20)) ** 1.1)
    flow = made.Core(t, seed=3 + k, amount=share, film=1.0, pool=0.8, air=0.8 / share, fine=0.02)
    p, u, r, _ = flow.drops(t, life=0.75)
    q, w, age = flow.mist(t)
    if k == 0 and len(q):
        q = drifted(shot, f, q, age, home)
    return (p, u, r * (1 / math.sqrt(max(share, 0.02))) ** 0.55), (q, w, age)


@cache
def flow_field():
    """`air.bin`: 64 places on each of many lines of the calculated air round the car. How much a line leans out and up there."""
    file = next(p for p in (HERE.parent / "public" / "film" / "air.bin", HERE / "air.bin") if p.exists())
    raw = np.fromfile(file, np.int16).reshape(-1, 64, 4) / 4096
    line = np.stack([raw[..., 0] * 100 - 48.2, -raw[..., 2] * 100, raw[..., 1] * 100], -1) * 0.025  # metres of the film
    step = np.diff(line, axis=1)
    lean = step[..., 1:] / np.maximum(np.abs(step[..., :1]), 0.01)
    good = (step[..., 0] > 0.004) & (np.abs(lean) < 1.5).all(-1)
    return cKDTree(line[:, :-1][good]), lean[good]


def drifted(shot: str, f: float, q: np.ndarray, age: np.ndarray, home) -> np.ndarray:
    """Moves parcels near our car with its own calculated air: in, where the wake closes, and up behind the wing."""
    tree, lean = flow_field()
    c = drive3.state(shot, 0, f)
    ahead = np.array((math.sin(c["yaw"]), math.cos(c["yaw"])))
    right = np.array((ahead[1], -ahead[0]))
    rel = q[:, :2] - (np.array((c["x"], c["y"])) - np.asarray(home)[:2])
    back, out, up = -(rel @ ahead) + 1.3475, rel @ right, q[:, 2] - (c["ground"] - home[2])
    far, near = tree.query(np.stack([back, out, up], -1), k=6)
    share = 1 / (far + 0.05) ** 2
    push = (lean[near] * share[..., None]).sum(1) / share.sum(1)[:, None]
    fades = np.exp(-((far[:, 0] / 0.9) ** 2)) * np.clip(1 - (back - 10.2) / 5.1, 0, 1)
    way = (np.clip(back + 1.0, 0, 8) * 0.5 * fades)[:, None] * push
    new = q.copy()
    new[:, :2] += (way[:, :1] * right).astype(np.float32)
    new[:, 2] = np.maximum(0.03, new[:, 2] + way[:, 1])
    return new
