"""The race, calculated: one lap of our car from the real line of Silverstone, and seven black cars that each lose by a flaw.

After `drive.py` of RallyBench (one run that picture, water and sound all read) and `simulate.py` of NVIDIA's rally (a body on
springs, 480 steps a second). numpy and scipy only, so sound and picture machines can read it too.

`when(shot, f)` gives the time of the race, `Car(k).at(t)` the state of a car: 0 is ours, 1 to 7 the black ones.
"""

import math
from functools import cache

import land
import numpy as np
from scipy.signal import cont2discrete, lfilter

HZ = 240.0
G = 9.81
RADIUS = 0.354  # of a wheel in the film
# Shot: where our car is (metres after the start line) in its first picture.
AT = {"race_a": 0.0, "race_b": 16.0, "race_0": 2800.0, "race_c": 3000.0, "race_d": 3600.0, "race_e": 4075.0, "race_f": 4330.0, "race_g": 4640.0, "race_h": 4905.0, "race_i": 5085.0, "race_j": 5190.0, "dive": 3790.0, "race_k": 3790.0, "race_m": 3836.0, "race_n": 2665.0, "race_q": 5572.0, "race_r": 5706.0, "race_s": 4756.0}
STILL = 292  # the picture of `dive` on which time stands still
EARLIER = 66 / 24  # the dive begins so many seconds earlier than `AT` says, its end stays where it was
SHIFT = 48.0  # our line begins at the same flag, but the book counted 86 m too few up to here; only used for the corners


@cache
def lap() -> dict[str, np.ndarray]:
    """Speed along the racing line, from grip, wing and engine (formulas of F7), and the time it takes."""
    line = land.survey()["line"]
    at, way, _ = land.track(np.arange(len(line)) * land.STEP)
    right = np.stack([way[:, 1], -way[:, 0]], -1)
    off = land.racing_line()
    p = at[:, :2] + right * off[:, None]
    step = np.hypot(*(np.roll(p, -1, axis=0) - p).T)
    d = np.roll(p, -14, axis=0) - np.roll(p, 14, axis=0)
    turn = np.unwrap(np.arctan2(d[:, 0], d[:, 1]))
    curve = np.gradient(turn) / step
    curve[[0, 1, -2, -1]] = curve[2]
    curve = np.convolve(np.r_[curve[-40:], curve, curve[:40]], np.hanning(81) / np.hanning(81).sum(), "valid")
    k = np.abs(curve)
    v = np.where(k * 50 < 1e-9, 90, np.sqrt(50 / np.maximum(k, 1e-6)))
    soft = k - 0.0055  # 17 + 0.0055 v v: with wing the grip grows with speed
    v = np.minimum(90, np.minimum(v, np.where(soft > 1e-6, np.sqrt(17 / np.maximum(soft, 1e-6)), 90)))
    for _ in range(2):  # twice round, so that the start line is a place like any other
        for i in range(len(v)):
            a = min(13.0, 780 / v[i - 1] - 0.0013 * v[i - 1] ** 2)
            v[i] = min(v[i], math.sqrt(max(1.0, v[i - 1] ** 2 + 2 * a * step[i - 1])))
        for i in range(len(v) - 1, -1, -1):
            j = (i + 1) % len(v)
            v[i] = min(v[i], math.sqrt(v[j] ** 2 + 2 * (20 + 0.006 * v[j] ** 2) * step[i]))
    return {"v": v, "curve": curve, "time": np.r_[0, np.cumsum(step / v)][:-1], "off": off, "all": float((step / v).sum())}


def hum(t, seed: int, rate: float) -> np.ndarray:
    """Slow wandering between -1 and 1, the same on every machine."""
    t = np.asarray(t, float) * rate + 100
    k = np.floor(t).astype(int)
    u = t - k
    table = np.random.default_rng((7, seed)).uniform(-1, 1, 4096)
    return table[k % 4096] + (table[(k + 1) % 4096] - table[k % 4096]) * u * u * (3 - 2 * u)


def body(force: np.ndarray, hertz: float, damping: float) -> np.ndarray:
    """What a weight on a spring does with a force: late, a little too far, and back."""
    w = math.tau * hertz
    b, a, _ = cont2discrete(([w * w], [1, 2 * damping * w, w * w]), 1 / HZ)
    b = b.ravel()
    return lfilter(b, a, force - force[0]) + force[0]


def blend(f, a, b):
    u = np.clip((np.asarray(f, float) - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


# Where the black cars are in each shot, seen from ours: metres ahead and metres to the right, by the picture `f`.
# This is the plan of the race (F7). The flaw of each car is the reason for its curve.
def others(shot: str, f) -> dict[int, tuple]:
    f = np.asarray(f, float)
    zero = 0 * f
    if shot in ("race_a", "race_b"):
        g = f if shot == "race_a" else f + 49
        return {k: (8.0 * (8 - k) + 0.0022 * (8 - k) * g**2 * 0.5, zero + (3.1 if k % 2 else -3.1) + 0.5 * np.sin(g / 30 + k)) for k in range(1, 8)}
    if shot in ("dive", "race_k"):  # the field, seen from the left: nobody may stand between the lens and us
        g = f - 66 if shot == "dive" else f + 226  # counted so that time stops at 226
        return {7: (11.5 - 0.012 * (g - 226), 3.1 + 0.3 * np.sin(g / 21)), 6: (24 + 0.02 * (g - 226), zero + 0.6), 5: (35 + 0.03 * (g - 226), 2.4 + 0.4 * np.sin(g / 17)), 4: (-12.5 + 0.01 * (226 - g), zero + 2.9), 3: (-25 + 0.02 * (226 - g), 0.4 * np.sin(g / 23))}
    if shot == "race_m":  # two of them fight side by side and see only each other; in the gap behind them something is gold
        return {2: (9.6 - 0.030 * f, 2.05 + 0.16 * np.sin(f / 11)), 5: (8.5 - 0.026 * f, -2.05 + 0.18 * np.sin(f / 13 + 1)), 4: (-27 + 0.03 * f, 1.6 + 0.3 * np.sin(f / 9))}
    if shot == "race_q":  # Club: each of the two wants the inside, both run wide, and we go where nobody is
        return {2: (11.0 - 11.6 * blend(f, 22, 84), 0.3 - 2.9 * blend(f, 8, 46)), 5: (9.6 - 11.6 * blend(f, 26, 88), -1.9 - 3.1 * blend(f, 8, 50)), 4: (-16 - 0.03 * f, -1.0)}
    if shot == "race_r":  # and out of the bend before them
        return {2: (-0.8 - 0.145 * f - 0.0009 * f**2, -2.5 + 1.3 * blend(f, 10, 60)), 5: (-2.2 - 0.170 * f - 0.0010 * f**2, -4.7 + 1.2 * blend(f, 10, 60)), 4: (-20 - 0.10 * f, -1.0)}
    if shot == "race_s":  # the last one, side by side under the storm
        return {1: (1.2 - 2.3 * blend(f, 4, 34) - 3.0 * blend(f, 44, 72), zero - 2.8)}
    if shot == "race_n":  # past the stand: one just before, two behind
        return {7: (10.5 - 0.05 * f, -2.4), 6: (-11 + 0.04 * f, 1.5), 5: (-21 + 0.02 * f, -1.6)}
    if shot == "race_0":  # out of the tunnel: two of them are just before us, on the far side
        return {7: (17 - 0.07 * f, zero + 2.7), 6: (27 - 0.09 * f, 0.4 * np.sin(f / 15) + 3.4)}
    if shot == "race_c":  # 7 runs wide, its nose is too long; 6 is too broad and falls back beside us
        return {7: (13 - 0.95 * f, -2.6 - 3.4 * blend(f, 2, 20)), 6: (22 - 1.02 * f, -3.4 - 1.5 * blend(f, 8, 30))}
    if shot == "race_d":  # 5 has half a wing: its tail steps out, it lifts, we are through
        return {5: (9 - 20 * blend(f, 22, 74), 1.5 * np.sin(f / 13) + 2.9 * blend(f, 26, 46)), 4: (21 - 0.05 * f, 1.3 * np.sin(f / 13 + 1.0)), 3: (34 - 0.02 * f, 1.3 * np.sin(f / 13 + 1.7))}
    if shot == "race_e":  # 4 has a flat nose: no grip in front, it drifts out to us, and touches
        return {4: (0.9 - 0.035 * f, -2.75 + 0.75 * blend(f, 6, 31) - 1.3 * blend(f, 32, 46))}
    if shot == "race_f":
        return {1: (11.5 - 4.6 * blend(f, 0, 64), -0.95 + 0.20 * np.sin(f / 19))}  # a little to the left: the leg of the halo stands before his eyes
    if shot == "race_g":
        return {1: (7.2 - 7.4 * blend(f, 3, 44), -0.25 - 2.55 * blend(f, 4, 17))}
    if shot == "race_h":  # the heavy one brakes 14 m too early, and still does not stop
        return {1: (0.6 + 1.2 * blend(f, 0, 8) - 5.2 * blend(f, 9, 34) - 0.12 * np.maximum(0, f - 30), -2.7 + 1.7 * blend(f, 12, 40))}
    if shot == "race_i":
        return {1: (-5.5 - 0.42 * f - 0.007 * f**2, 0.4 * np.sin(f / 11))}
    return {}


SLOW = {"race_j": ((-1, 1.0), (10, 1.0), (17, 0.5), (24, 0.2), (33, 0.05)), "dive": ((-1, 1.0), (STILL - 4, 1.0), (STILL, 0.0), (400, 0.0)), "race_k": ((-1, 0.0), (3, 0.0), (9, 1.0), (400, 1.0)), "race_s": ((-1, 1.0), (19, 1.0), (25, 0.16), (45, 0.16), (48, 1.0), (400, 1.0))}  # time itself sinks


def when(shot: str, f) -> np.ndarray:
    """Seconds since the first picture of the shot. At the end of the race a second grows longer and longer."""
    f = np.asarray(f, float)
    if shot not in SLOW:
        return f / 24
    g = np.linspace(-2000, 400, 24001)
    speed = np.interp(g, *zip(*SLOW[shot], strict=True))
    way = np.cumsum(speed) * (g[1] - g[0])
    return np.interp(f, g, way - np.interp(0, g, way)) / 24


@cache
def run(shot: str, k: int) -> dict[str, np.ndarray]:
    """The states of one car for a shot and the three seconds before it, at 240 steps a second."""
    line = land.survey()["line"]
    length = len(line) * land.STEP
    t = np.arange(-3.2, 14.0 if shot == "dive" else 5.0, 1 / HZ)
    table = lap()
    if shot in ("race_a", "race_b"):  # off the grid: the rear wheels turn too fast, then they bite
        g = t + (0 if shot == "race_a" else 49 / 24)
        go = np.maximum(0, g - 0.10)
        v = 11.5 * go * (1 - 0.055 * go)
        way = np.cumsum(v) / HZ
        s = way - np.interp(-t[0] * HZ, np.arange(len(t)), way) + (-2.0 if shot == "race_a" else 0)
        if shot == "race_b":
            s += 24.0 - 2.0
        off = np.interp(np.clip(s, 0, None), (0, 80), (2.6, 2.0))
        bend = 0 * t
    else:
        first = np.interp(AT[shot] / land.STEP, np.arange(len(line)), table["time"])
        if shot in ("dive", "race_k"):
            first -= EARLIER
        if shot == "race_k":  # the race goes on in the moment in which time stopped
            first += float(when("dive", 400))
        at = np.interp(t + first, table["time"], np.arange(len(line)))
        s = at * land.STEP
        v, off, bend = (np.interp(at, np.arange(len(line)), table[n]) for n in ("v", "off", "curve"))
        if shot == "race_g":
            off = off + 2.6 * blend(t * 24, 4, 17)
        if shot == "race_s":
            off = off + 2.6
        if shot == "race_h":
            off = off + 2.4 * (1 - blend(t * 24, 4, 34))
    slide = 0 * t
    if k:
        f = t * 24
        ahead, aside = others(shot, f)[k]
        s = s + ahead
        off = off + aside
        v = np.clip(np.gradient(s, 1 / HZ), 0, 95)
        if k == 5:
            slide = np.radians(4.5) * blend(f, 14, 24) * np.cos((f - 24) / 5) * (1 - blend(f, 40, 62))
    off = np.clip(off, -6.2, 6.2)
    at, way, _ = land.track(s % length)
    right = np.stack([way[:, 1], -way[:, 0]], -1)
    p = at[:, :2] + right * off[:, None]
    push = np.gradient(v, 1 / HZ)
    push = np.convolve(np.pad(push, 30, "edge"), np.hanning(61) / np.hanning(61).sum(), "valid")
    side = v * v * bend
    # The road: small waves, a joint every 30 m, a kerb where they ride on it.
    wheels = []
    for along, out in ((1.3475, -0.66), (1.3475, 0.66), (-1.6775, -0.62), (-1.6775, 0.62)):
        x = s + along
        bump = 0.0022 * hum(x, 11, 1.7) + 0.0035 * hum(x + 9 * out, 12, 0.45) + 0.005 * hum(x, 13, 0.12) + 0.004 * np.exp(-((((x + 15) % 30) - 15) / 0.10) ** 2)
        wheels.append(bump + kerb(shot, k, out, f=t * 24))
    front, rear = (wheels[0] + wheels[1]) / 2, (wheels[2] + wheels[3]) / 2
    left, right_ = (wheels[0] + wheels[2]) / 2, (wheels[1] + wheels[3]) / 2
    heave = body((front + rear) / 2, 4.5, 0.35)
    pitch = body((rear - front) / 3.025, 5.5, 0.35) + np.radians(0.35) * body(np.clip(-push / 40, -0.5, 1), 2.2, 0.5)
    roll = body((left - right_) / 1.3, 5.0, 0.35) + np.radians(0.5) * body(np.clip(side / 35, -1.3, 1.3), 2.0, 0.5)
    if shot == "race_e":  # they touch: both jerk
        hit = np.maximum(0, t - 31 / 24)
        knock = np.where(hit > 0, np.exp(-hit * 9) * np.sin(hit * 46), 0) * (1 if k else -1)
        p = p + right * (0.035 * knock)[:, None]
        roll, slide = roll + 0.012 * knock, slide + 0.016 * knock
    heading = np.unwrap(np.arctan2(*np.gradient(p, axis=0).T))
    still = np.hypot(*np.gradient(p, axis=0).T) * HZ < 2
    heading = np.where(still, np.arctan2(way[:, 0], way[:, 1]), heading)
    slip = 1 + 0.5 * np.exp(-np.maximum(0, t + (0 if shot == "race_a" else 49 / 24)) / 0.5) if shot in ("race_a", "race_b") else 1.0 + 0 * t
    rear_speed = v * slip + (9 * (np.exp(-np.maximum(0, t) / 0.5) * (t > 0)) if shot == "race_a" else 0)
    gear = np.searchsorted((28, 38, 48, 57, 66, 75, 83), v)
    top = np.array((28, 38, 48, 57, 66, 75, 83, 94.0))[gear]
    wet = 0.0012 + 0.006 * np.clip(hum(s, 31, 0.09) - 0.15, 0, 1) * np.clip(np.abs(off - np.interp(s % length, np.arange(len(line)) * land.STEP, table["off"])) / 2.5, 0.25, 1)
    return {
        "t": t, "s": s, "d": off, "x": p[:, 0], "y": p[:, 1], "z": at[:, 2] + 0.05 + 0.10 * (1 - np.clip(off / 6.6, -1, 1) ** 2) + heave, "ground": at[:, 2] + 0.05 + 0.10 * (1 - np.clip(off / 6.6, -1, 1) ** 2), "yaw": heading + slide, "slide": slide, "pitch": pitch, "roll": roll, "v": v, "ax": push, "ay": side,
        "steer": np.clip(3.025 * bend * 1.3 - 0.8 * slide + np.radians(0.5) * hum(t, 61 + k, 3.0), -0.25, 0.25), "spin": np.cumsum(v) / HZ / RADIUS, "spin_rear": np.cumsum(rear_speed) / HZ / RADIUS,
        "gear": gear + 1, "rpm": 7000 + 5600 * np.clip(v / top, 0, 1.02) ** 1.2, "water": wet,
    }  # fmt: skip


KERBS = {"race_c": (1, (9, 13, 16, 19, 22))}  # which side, and on which pictures a wheel hits a block


def kerb(shot: str, k: int, out: float, f) -> np.ndarray:
    if k or shot not in KERBS or out * KERBS[shot][0] < 0:
        return 0 * f
    return sum(0.022 * np.exp(-(((f - h) / 0.7) ** 2)) for h in KERBS[shot][1])


def state(shot: str, k: int, f: float) -> dict[str, float]:
    """All numbers of a car at a picture of a shot."""
    r, t = run(shot, k), float(when(shot, f))
    return {n: float(np.interp(t, r["t"], v)) for n, v in r.items() if n != "t"}


def cars(shot: str) -> list[int]:
    return [0, *others(shot, np.zeros(1))]


if __name__ == "__main__":
    import sys
    from pathlib import Path

    land.FOLDER[0] = Path(sys.argv[1]).resolve().parent
    found = lap()
    print(f"lap {found['all']:.1f} s, slowest {found['v'].min() * 3.6:.0f}, fastest {found['v'].max() * 3.6:.0f} km/h")
    for shot, s in AT.items():
        a, b = state(shot, 0, 0), state(shot, 0, 30)
        print(shot, f"s {a['s']:.0f} to {b['s']:.0f}, {a['v'] * 3.6:.0f} to {b['v'] * 3.6:.0f} km/h, direction {math.degrees(a['yaw']) % 360:.0f} to {math.degrees(b['yaw']) % 360:.0f}, sideways {a['ay']:.0f} to {b['ay']:.0f}, pitch {math.degrees(b['pitch']):.2f}")
