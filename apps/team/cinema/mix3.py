"""Feather, flight over Silverstone, tunnel, race, wings and desk: everything that one hears and that is not the song or the watch.

python apps/team/cinema/mix3.py <sounds> <folder of silverstone.npz> <out.wav>          (numpy, scipy, ffmpeg, bpy for `land.py`)

Every time comes from the clock in `cut.py`, every engine from the drive in `drive3.py`: what one hears is what one sees.
Nobody who calculates can hear. The last word on each of these is Aditya's.
"""

import sys
from pathlib import Path

import cut
import drive3
import land
import motor
import numpy as np
from cut import FPS, V3
from mix import HERE, RATE, band, curve, endless, level_to, load, low
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, sosfilt

BEAT = 60 / cut.BPM
AT, _sum = {}, 0
for _shot, _n in cut.THIRD:
    AT[_shot], _sum = _sum / FPS, _sum + _n
LONG = _sum / FPS
N = round(LONG * RATE)
T = np.arange(N) / RATE


def high(x: np.ndarray, hz: float) -> np.ndarray:
    return sosfilt(butter(2, hz, "high", fs=RATE, output="sos"), x, axis=0)


def room(x: np.ndarray, seconds: float, wet: float, dark=5000.0) -> np.ndarray:
    """An echo of a place: noise that dies away."""
    n = int(seconds * RATE)
    tail = np.random.default_rng(1).normal(0, 1, (n, 2)) * np.exp(-6.9 * np.arange(n) / n)[:, None]
    tail = low(tail, dark) / np.sqrt((tail**2).sum(0))
    out = np.pad(x, ((0, n), (0, 0)))
    for c in (0, 1):
        wash = fftconvolve(x[:, c], tail[:, c])
        out[: len(wash), c] += wet * wash
    return out


class Mix:
    def __init__(self, sounds: Path) -> None:
        self.sounds, self.out, self.pick = sounds, np.zeros((N, 2)), np.random.default_rng(3)

    def lay(self, x, at) -> None:
        a = round(at * RATE)
        skip, a = max(0, -a), max(0, a)
        x = x[skip : skip + max(0, N - a)]
        self.out[a : a + len(x)] += x

    def sound(self, name: str, speed=1.0) -> np.ndarray:
        file = HERE / f"{name}.mp3"
        x = load(file if file.exists() else self.sounds / f"{name}.mp3")
        if speed != 1.0:
            k = np.arange(0, len(x) - 1, speed)
            x = np.stack([np.interp(k, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)
        return x / max(1e-9, np.abs(x).max())

    def put(self, name, at, level, under=None, ear=0.5, shape=None, speed=1.0, peak=False, echo=0.0) -> None:
        x = self.sound(name, speed) * level * np.array((2 - 2 * ear, 2 * ear)).clip(0, 1.4)
        x = low(x, under) if under else x
        if shape:
            x = x * curve(np.arange(len(x)) / RATE, *shape)[:, None]
        late = np.abs(x).max(axis=1).argmax() / RATE if peak else 0
        self.lay(room(x, echo, 0.5) if echo else x, at - late)

    def noise(self, lo, hi, *shape) -> None:
        self.out += band(self.pick.normal(0, 1, (N, 2)), lo, hi) * curve(T, (0, 0), *shape, (LONG, 0))[:, None]


def song(m: Mix) -> None:
    """Not the song: that has its one place in `mix4.py`. Here are our own `wings`, which hold their breath for the last feather."""
    wings = level_to(load(m.sounds / "wings.mp3"), 0.21)
    t, last = np.arange(len(wings)) / RATE, 148 / FPS
    end = (AT["paper"] - AT["wings"]) + 0.6
    m.lay(room(wings * curve(t, (0, 0), (1.2, 0.55), (last - 1.3, 1.0), (last - 0.5, 0.06), (last - 0.02, 0.0), (last + 0.04, 1.25), (last + 2.5, 1.0), (end - 1.6, 0.7), (end, 0), (99, 0))[:, None], 1.6, 0.25), AT["wings"])


def engine(m: Mix) -> None:
    """Eight engines from one rule: a beat for each cylinder that fires, harder with the throttle, and the pipe that colours it."""
    for shot in (s for s in AT if s.startswith("race_") or s == "dive"):
        n = round((V3[shot][1] - cut.LESS.get(shot, 0)) / FPS * RATE)
        f = np.arange(n) / RATE * FPS
        fade = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (0.006 * RATE))
        for k in drive3.cars(shot):
            r, when = drive3.run(shot, k), drive3.when(shot, f)
            get = lambda name: np.interp(when, r["t"], r[name])  # noqa: B023, E731
            ours = {name: np.interp(when, drive3.run(shot, 0)["t"], drive3.run(shot, 0)[name]) for name in ("x", "y", "yaw")}
            made, begin = motor.sound(shot, k, RATE)
            x = np.stack([np.interp((when - begin) * RATE, np.arange(len(made)), made[:, c]) for c in (0, 1)], 1)  # when time sinks, every tone sinks with it
            if shot in ("dive", "race_k"):
                x = x * np.clip(np.gradient(when) * RATE * 3, 0, 1)[:, None]
            dx, dy = get("x") - ours["x"], get("y") - ours["y"]
            away = np.hypot(dx, dy)
            side = (dx * np.cos(ours["yaw"]) - dy * np.sin(ours["yaw"])) / np.maximum(1.5, away)
            # How near the lens is: bolted to us, or far away.
            lens = {"race_0": 3.4, "race_k": 1.2, "race_n": 6.0, "race_h": 0.0, "race_g": 3.2, "race_a": 0.0, "race_j": 5.0}.get(shot, 1.4)
            if shot == "race_h":
                lens = np.maximum(8, 165 - 78 * (f / FPS))
            if shot == "race_m":
                lens = np.interp(f, (0, 30, 44, 56, 64), (165, 95, 62, 30, 24))
            if shot == "dive":  # from the sky down to the wheel: this is how near our ear is
                lens = np.interp(f, *far_from())
            if shot == "race_a":
                lens = 1.5 + np.hypot(ours["x"] - ours["x"][0], ours["y"] - ours["y"][0])
            loud = 1 / (1 + (np.hypot(away, lens) / 3.4) ** (0.85 if k else 1.0)) * (0.60 if k == 0 else 0.62)
            x = x * np.stack([np.sqrt(0.5 - 0.42 * side), np.sqrt(0.5 + 0.42 * side)], 1) * (loud * fade)[:, None]
            x = high(low(x, 9500 if k == 0 else 2600), 42)
            if shot == "race_f":
                x = low(x, 1700) * 1.5
            if shot == "race_g":  # out of the grey: all the highs at once
                out = np.clip((f - 12) / 2, 0, 1)[:, None]
                x = low(x, 900) * (1 - out) * 1.3 + x * out
            if shot == "dive":  # far away only the low throb comes through the air
                u = np.clip((f - 128) / 74, 0, 1)[:, None]
                x = low(x, 650) * (1 - u) * 1.8 + x * u
            if shot == "race_j":
                x *= np.clip(1 - (f - 10) / 12, 0, 1)[:, None]
            m.lay(np.tanh(x * {"dive": 2.6, "race_f": 5.5, "race_h": 4.6, "race_m": 4.8}.get(shot, 3.4)) * 0.95, AT[shot])
        water = np.interp(f, *{"dive": ((0, 140, 195, 288, 292, 342), (0.0, 0.02, 0.5, 1.0, 0.0, 0.0)), "race_k": ((0, 3, 9, 40), (0.0, 0.0, 1.3, 1.1)), "race_m": ((0, 30, 50, 64), (0.05, 0.3, 1.1, 1.0)), "race_n": ((0, 12, 18, 30), (0.3, 0.9, 1.2, 0.5)), "race_a": ((0, 49), (0.1, 0.5)), "race_b": ((0, 50), (0.5, 1.1)), "race_c": ((0, 33), (0.5, 0.6)), "race_d": ((0, 82), (0.05, 0.05)), "race_e": ((0, 49), (0.8, 0.8)), "race_f": ((0, 66), (1.3, 1.4)),
                              "race_g": ((0, 12, 14, 50), (1.4, 1.3, 0.5, 0.6)), "race_h": ((0, 25, 49), (0.05, 0.3, 0.8)), "race_i": ((0, 33), (0.9, 0.5)), "race_j": ((0, 10, 22, 33), (0.5, 0.4, 0, 0))}[shot])  # fmt: skip
        made, begin = motor.road(shot, RATE)  # tyres on a wet road, calculated from the same drive
        x = np.interp((when - begin) * RATE, np.arange(len(made)), made) * np.clip(np.gradient(when) * RATE * 3, 0, 1)
        late = round(0.011 * RATE)
        spray = np.stack([x, np.r_[np.zeros(late), x[:-late]]], 1) * 0.34
        if shot == "race_f":
            spray = low(spray, 1100) * 1.3
        m.lay(spray * (water * fade)[:, None], AT[shot])


def far_from():
    """How many metres the lens of the dive is away from our car, picture by picture."""
    import dive
    import lap
    from mathutils import Vector

    f = np.arange(0, cut.V3["dive"][1], 2)
    return f, [(dive.eye(float(g))[0] * 0.025 - lap.stand("dive", 0, float(g), leaning=False) @ Vector((1.3, 0, 0.4))).length for g in f]


def dive_(m: Mix) -> None:
    """The air of the height, the people under the roof as we go over them, and in one picture nothing."""
    import dive

    a, stop = AT["dive"], dive.STOPS / FPS
    wind = band(m.pick.normal(0, 1, (N, 2)), 90, 1400) * curve(T, (0, 0), (a, 0.0), (a + 0.5, 0.05), (a + 4.0, 0.11), (a + 6.1, 0.34), (a + 7.1, 0.14), (a + stop - 0.05, 0.24), (a + stop, 0), (LONG, 0))[:, None]
    m.out += wind
    people = endless(level_to(m.sound("stadium"), 0.16), N)
    m.out += people * curve(T, (0, 0), (a, 0.06), (a + 4.4, 0.30), (a + 5.95, 2.6), (a + 7.2, 1.2), (a + 9.4, 0.35), (a + stop - 0.02, 0.25), (a + stop, 0), (LONG, 0))[:, None]
    m.put("cheer", a + 5.1, 0.55, None, 0.5, ((0, 0), (0.7, 1), (1.8, 0.6), (3.4, 0.0), (99, 0)))
    m.put("rush", a + 5.95, 0.95, 3800, 0.5, None, 0.8, True)  # the roof goes by
    m.put("engine-pass", a + 8.0, 0.60, None, 0.5, None, 0.95, True)
    m.put("hit", a + stop, 0.55, 150, peak=True)


def behind_the_door(m: Mix) -> None:
    """While the shutter climbs it already hears the race: far away, through steel, nearer with every slat. The room is silent."""
    a, drop = AT["n_door"], AT["n_crest"] + 33 / FPS - 0.16
    made, begin = motor.sound("race_c", 0, RATE)
    for k, (late, loud, hz) in enumerate(((0.9, 0.16, 420), (1.9, 0.28, 800), (2.75, 0.42, 1500), (3.55, 0.60, 2600))):
        n = round(1.5 * RATE)
        t = np.arange(n) / RATE - 0.75
        away = np.hypot(5.0, t * 75.0)
        when = t - away / 343.0  # Doppler: one hears where it was
        x = np.interp((when + 1.0 - begin) * RATE, np.arange(len(made)), made.mean(1)) * (5.0 / away) ** 0.8 * np.hanning(n) ** 0.3
        side = np.clip(0.5 + t * (0.9 if k % 2 else -0.9), 0.08, 0.92)
        x = low(np.stack([x * (1 - side), x * side], 1) * 1.5, hz) * loud
        x = x[: max(0, round((drop - (a + late - 0.75)) * RATE))]
        m.lay(room(x, 1.1, 0.5, 1800), a + late - 0.75)


def tunnel(m: Mix) -> None:
    """The hall wakes up. What one hears are blades, air, a belt and a light that runs over metal; then five hits, nothing, a voice."""
    import tunnel as hall

    a, n = AT["tunnel"], round((cut.V3["tunnel"][1] - 4) / FPS * RATE)  # until the light bursts
    k_ = hall.HASTE
    f = np.arange(n) / RATE * FPS * k_  # pictures as the take was thought
    coarse = np.arange(0, 400, 1.0)
    wind = np.interp(f, coarse, [hall.wind("tunnel", x) for x in coarse])
    angle = np.cumsum((0.02 + 0.30 * np.minimum(wind, 2.0) ** 1.3) * FPS * k_ / RATE)
    blade = (angle * 9 / (2 * np.pi)) % 1.0  # nine times in a turn a blade goes past the light: dhoom
    thump = np.exp(-blade / 0.16) * (1 - np.exp(-blade / 0.012))
    low_ = np.sin(2 * np.pi * np.cumsum(38 + 34 * np.exp(-blade / 0.10)) / RATE) * thump
    gas = m.pick.normal(0, 1, (n, 2))
    whoosh = band(gas, 110, 620) * (0.25 + 0.95 * thump)[:, None]
    inside = curve(f, (0, 0), (275, 0), (310, 0.35), (400, 0.35))  # under a helmet: dull and near
    there = curve(f, (0, 0), (6, 0.9), (70, 1.0), (262, 1.15), (340, 1.3), (366, 1.5), (400, 1.5))
    m.lay((np.stack([low_, low_], 1) * 0.60 + whoosh * 0.14) * (there * np.minimum(1, 0.35 + wind))[:, None], a)
    # The air itself: it opens with the speed, and it is never still.
    gust = 0.75 + 0.25 * drive3.hum(f / FPS, 120, 2.2)
    air = low(gas, 900) * 0.085 + band(m.pick.normal(0, 1, (n, 2)), 900, 5200) * 0.085 * (np.minimum(2.3, wind) ** 1.7)[:, None]
    m.lay(air * (there * wind * gust * (1 - 0.55 * inside))[:, None], a)
    belt_ = band(m.pick.normal(0, 1, (n, 2)), 45, 260) * 0.085
    m.lay(belt_ * (there * np.minimum(2.4, wind) ** 1.5)[:, None], a)
    for k, (first, _) in enumerate(hall.SWEEPS):  # the laser: a deep tone that slides, a breath of sand on metal. No bell
        q = round(1.35 * RATE)
        t = np.arange(q) / RATE
        up = np.exp(-(((t - 0.62) / 0.36) ** 2))
        tone = np.sin(2 * np.pi * np.cumsum((58 + 9 * k) * (1 + 0.55 * t / 1.35)) / RATE) + 0.35 * np.sin(2 * np.pi * np.cumsum((116.5 + 18 * k) * (1 + 0.55 * t / 1.35)) / RATE)
        sand = band(m.pick.normal(0, 1, (q, 2)), 2600, 9000) * 0.05
        pan = np.stack([1 - 0.75 * t / 1.35, 0.25 + 0.75 * t / 1.35], 1)
        m.lay((tone[:, None] * 0.17 + sand) * up[:, None] * pan, a + first / k_ / FPS - 0.25)
    end = a + (cut.V3["tunnel"][1] - 12) / FPS  # here the cells of the light begin to break
    # The V10. It catches as the lamps come on, he plays with the pedal while the air grows: vroom, vroom, vroom. Then it is held
    # against the brake, screams into the limiter, and the floor shakes.
    import v10

    whole = end + 0.24 - a
    feet, at = [(0, 0), (0.10, 0), (0.18, 0.55), (0.50, 0.04)], 0.95
    for k in range(9):
        gap = (1.02, 0.98, 0.94, 0.90, 0.84, 0.76, 0.66, 0.56, 0.50)[k]
        if at + gap > whole - 2.5:
            break
        down = min(1.0, 0.52 + 0.08 * k)
        feet += [(at, 0.03), (at + 0.07, down), (at + 0.40 * gap, down), (at + 0.40 * gap + 0.05, 0.0)]
        at += gap
    feet += [(whole - 2.35, 0.05), (whole - 2.15, 0.62), (whole - 1.3, 0.80), (whole - 0.9, 1.0), (whole, 1.0), (whole + 0.2, 1.0)]
    x = v10.revving(tuple(feet), whole, RATE, motor.HIGHER)
    u = np.arange(len(x)) / RATE
    x = x * np.interp(u, (0, 1, 0.55 * whole, whole - 2.3, whole - 0.2, whole), (0.55, 0.62, 0.75, 0.85, 1.25, 1.35))[:, None]
    m.lay(room(np.tanh(1.7 * x) * 0.95, 1.5, 0.34, 2600), a)
    growl = np.stack([low(np.tanh(4 * x[:, c : c + 1]), 120)[:, 0] for c in (0, 1)], 1)
    m.lay(growl * 0.45, a)  # the floor
    # And the air, which was behind everything, comes past the ear: gusts that open, from left to right, faster and faster
    at, gap = 0.55, 1.15
    while at < whole - 0.3:
        q = round((0.55 + gap) * RATE)
        t = np.arange(q) / q
        puff = band(m.pick.normal(0, 1, (q, 2)), 260, 2400) + 0.7 * band(m.pick.normal(0, 1, (q, 2)), 2400, 8000) * (t**0.5)[:, None]
        pan = np.stack([np.cos(t * np.pi / 2), np.sin(t * np.pi / 2)], 1)
        m.lay(puff * (np.sin(np.pi * t**0.8) ** 2)[:, None] * pan * (0.11 + 0.17 * at / whole), a + at - 0.25)
        at, gap = at + gap, max(0.34, gap * 0.87)
    m.put("burst", a + hall.FIRES / k_ / FPS, 0.55, 5000)
    m.put("engine-roar", end - 1.5, 0.55, 6500, 0.5, ((0, 0), (0.5, 1), (1.7, 0.8), (2.1, 0), (99, 0)), 1.0)
    for k in range(5):  # five lamps that nobody sees
        at = end - 0.55 - (4 - k) * 0.5 * BEAT
        m.put("hit", at, 0.62 + 0.07 * k, 420, peak=True)
        m.put("latch1", at, 0.36, 2600, 0.5, None, 0.8, True)
    say = level_to(load(HERE.parent / "call.mp3"), 0.20)
    wide = say.copy()
    for late, much in ((0.083, 0.40), (0.121, 0.30), (0.31, 0.16)):
        x = int(late * RATE)
        wide[x:] += much * low(say, 3000)[:-x]
    m.lay(high(wide, 200) * 1.25, end - 0.62)
    m.put("rise", end - 0.02, 0.40, None, 0.5, None, 1.0, True)
    # It bursts: everything is pulled into it, the lowest tone falls, a breath of nothing, and time runs again.
    over = end + 0.22
    m.put("rush", over, 1.0, None, 0.5, None, 0.9, True)
    m.put("rush", over + 0.05, 0.7, 700, 0.5, None, 0.5, True)
    q = round(1.5 * RATE)
    t = np.arange(q) / RATE
    fall = np.sin(2 * np.pi * np.cumsum(30 + 62 * np.exp(-t / 0.30)) / RATE) * np.exp(-t / 0.55)
    m.lay(np.stack([fall, fall], 1) * 0.62, over - 0.02)


def main(sounds: Path, data: Path, out: Path) -> None:
    land.FOLDER[0] = data
    m = Mix(sounds)
    a = AT
    song(m)
    # The feather: an empty room, the air it moves, the point on stone.
    m.noise(60, 400, (0.2, 0.010), (5.2, 0.010), (5.6, 0))
    for k, (at, ear) in enumerate(((0.15, 0.2), (0.55, 0.8), (0.95, 0.4))):
        n = int(0.5 * RATE)
        m.lay(band(m.pick.normal(0, 1, (n, 2)), 300, 2600) * np.sin(np.pi * np.arange(n) / n)[:, None] ** 2 * (1 - ear, ear) * 0.05, at)
    n = round(3.4 * RATE)
    t = np.arange(n) / RATE
    pen = np.abs(drive3.hum(t, 90, 7)) ** 0.7 * (drive3.hum(t, 91, 2.3) > -0.55)
    m.lay(band(m.pick.normal(0, 1, (n, 2)), 1800, 6500) * (pen * 0.055)[:, None], 1.28)
    m.put("rush", 5.5, 0.35, 5000, shape=((0, 0), (0.1, 1), (0.9, 0), (9, 0)), peak=True)
    tunnel(m)
    behind_the_door(m)
    dive_(m)
    engine(m)
    # Stowe: he brakes. Carbon that rubs, and the engine that goes down through its gears, comes from the drive itself.
    n = round(1.5 * RATE)
    t = np.arange(n) / RATE
    rub = band(m.pick.normal(0, 1, (n, 2)), 1900, 3600) * (0.5 + 0.5 * np.abs(drive3.hum(t, 140, 31)))[:, None] * curve(t, (0, 0), (0.5, 0.3), (1.1, 1), (1.5, 0))[:, None]
    m.lay(rub * 0.11, a["race_m"] + 0.9)
    m.put("pass", a["race_n"] + 14 / FPS, 0.85, 7000, 0.5, None, 1.0, True)
    m.put("engine-pass", a["race_n"] + 14 / FPS, 0.6, None, 0.5, None, 1.05, True)
    for f in (9, 13, 16, 19, 22):  # the kerb: in the picture and in the ear on the same frame
        m.put("hit", a["race_c"] + f / FPS, 0.50, 260, 0.62, None, 1.3, True)
    # Inside the helmet: his breath, short and hard, rain on the visor, the wheel in his hands.
    begin, long = a["race_f"], (V3["race_f"][1] - 14) / FPS
    for k, at in enumerate(np.arange(0.1, long - 0.3, 0.52)):
        q = round(0.44 * RATE)
        t = np.arange(q) / RATE
        out_ = k % 2
        m.lay(band(m.pick.normal(0, 1, (q, 2)), 420 if out_ else 800, 1500 if out_ else 2700) * (np.sin(np.pi * t / 0.44) ** 1.6)[:, None] * (0.16 if out_ else 0.11), begin + at)
    for at in np.sort(m.pick.uniform(0, long, 90)):
        q = int(m.pick.uniform(0.004, 0.011) * RATE)
        m.lay(band(m.pick.normal(0, 1, (q, 2)), 1400, 7000) * np.exp(-np.arange(q) / q * 5)[:, None] * m.pick.uniform(0.05, 0.22), begin + at)
    touch = a["race_e"] + 31 / FPS
    n = int(0.09 * RATE)
    m.lay(band(m.pick.normal(0, 1, (n, 2)), 350, 2600) * np.hanning(n)[:, None] * 0.9, touch)
    m.put("hit", touch, 0.5, 500, peak=True)
    m.put("pass", a["race_h"] + 30 / FPS, 0.8, 7000, 0.55, None, 1.0, True)
    m.put("engine-pass", a["race_h"] + 30 / FPS, 0.75, None, 0.5, None, 1.05, True)
    # No sudden end: the engine goes away over the cut and is the wind that the wings are made of.
    m.put("engine-gone", a["race_j"] + 8 / FPS, 0.55, 1500, 0.5, ((0, 0), (0.15, 1), (1.4, 0.6), (3.2, 0), (99, 0)), 0.8, echo=1.4)
    m.put("rush", a["wings"] + 0.35, 0.50, 2200, 0.5, ((0, 0), (0.8, 1), (2.4, 0.5), (4.5, 0), (99, 0)), 0.6)
    # Wind becomes wings. The last feather.
    m.noise(260, 2600, (a["race_j"] + 1.0, 0), (a["wings"], 0.03), (a["wings"] + 5.0, 0.05), (a["wings"] + 5.9, 0.005), (a["wings"] + 6.3, 0))
    ting = a["wings"] + 148 / FPS
    m.put("hit", ting, 0.75, 170, peak=True, echo=1.6)  # a deep soft beat and the music: nothing rings
    for k in range(5):
        m.put("tick-near", a["crest"] + (14 + 16.5 * k + 6) / FPS, 0.30, 3000, 0.3 + 0.1 * k)
    # The desk.
    m.noise(50, 420, (a["paper"] - 0.4, 0), (a["paper"] + 0.4, 0.030), (LONG - 0.9, 0.024), (LONG - 0.02, 0.003))
    n = round(2.0 * RATE)
    t = np.arange(n) / RATE
    m.lay(band(m.pick.normal(0, 1, (n, 2)), 900, 4200) * (np.abs(np.sin(2 * np.pi * 1.9 * t)) ** 0.5 * (0.6 + 0.4 * drive3.hum(t, 97, 9)) * curve(t, (0, 0.2), (0.15, 1), (1.4, 0.7), (1.9, 0)) * 0.060)[:, None], a["paper"])
    for at, level in ((0.3, 0.35), (1.4, 0.5), (2.16, 0.9), (2.66, 0.6)):  # a glove
        n = int(0.15 * RATE)
        m.lay(band(m.pick.normal(0, 1, (n, 2)), 350, 2300) * np.hanning(n)[:, None] * level * 0.05, a["hand"] + at)
    m.put("set0", a["hand"] + 52 / FPS, 0.28, 3000, 0.45, None, 0.8, True, 0.5)
    m.put("click", a["click_off"] + 12 / FPS, 0.5, 5200, 0.66, None, 1.15, True, 0.4)
    for k, loud in ((1, 0.62), (2, 0.50)):  # a heart, slower, and it is off
        m.put("heart", a["click_off"] + 12 / FPS + (1.05 * k + 0.12 * k * k) * BEAT, loud, 240)
    # The feather at the end: our own wings once more, from far away and slow, the air of the evening, one deep soft touch.
    at, long = a["last"], LONG - a["last"]
    far = m.sound("wings", 0.80)
    t = np.arange(len(far)) / RATE
    m.lay(low(room(far * curve(t, (0, 0), (1.6, 0.50), (4.6, 0.85), (long - 0.9, 0.35), (long - 0.05, 0), (99, 0))[:, None] * 0.5, 2.2, 0.5, 3200), 3600), at)
    m.noise(90, 900, (at - 0.3, 0), (at + 1.2, 0.030), (long + at - 1.0, 0.022), (LONG - 0.03, 0))
    for k, when in enumerate((0.8, 1.9, 3.1, 4.3)):  # it turns in the air
        n = int(0.9 * RATE)
        m.lay(band(m.pick.normal(0, 1, (n, 2)), 250, 1500) * np.sin(np.pi * np.arange(n) / n)[:, None] ** 2 * ((0.7, 0.3) if k % 2 else (0.3, 0.7)) * 0.07, at + when)
    m.put("heart", at + 128 / FPS, 0.55, 130, peak=True, echo=1.8)
    x = m.out - m.out.mean(0)
    x = high(x, 26)
    peak = np.abs(x).max(1)
    hold = np.maximum(1, peak / 0.72)  # a soft hand on what is too loud, 5 ms before and 120 ms after
    n = int(0.005 * RATE)
    hold = np.array([hold[i : i + n].max() for i in range(0, len(hold), n)])
    for i in range(1, len(hold)):
        hold[i] = max(hold[i], 1 + (hold[i - 1] - 1) * 0.96)
    x = np.tanh(x / np.interp(np.arange(len(x)), np.arange(len(hold)) * n, np.r_[hold[1:], hold[-1:]])[:, None] * 1.05) * 0.86
    wavfile.write(out, RATE, np.int16(np.clip(x, -1, 1) * 32767))
    print(f"{len(x) / RATE:.2f} s, loudest {np.abs(x).max():.2f}")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:4]))
