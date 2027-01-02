"""Feather, flight over Silverstone, tunnel, race, wings and desk: everything that one hears and that is not the song or the watch.

python apps/team/cinema/mix3.py <sounds> <folder of silverstone.npz> <out.wav>          (numpy, scipy, ffmpeg, bpy for `land.py`)

Every time comes from the clock in `cut.py`, every engine from the drive in `drive3.py`: what one hears is what one sees.
Nobody who calculates can hear. The last word on each of these is Aditya's.
"""

import os
import sys
from functools import cache
from pathlib import Path

import cut
import drive3
import land
import motor
import numpy as np
from scipy.ndimage import gaussian_filter1d
from cut import FPS, V3
from mix import HERE, RATE, band, curve, endless, level_to, load, low
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, sosfilt

BEAT = 60 / cut.BPM
DATA = [Path()]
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
    end = (AT["reach"] - AT["wings"]) + 0.9
    m.lay(room(wings * curve(t, (0, 0), (1.2, 0.55), (last - 1.3, 1.0), (last - 0.5, 0.06), (last - 0.02, 0.0), (last + 0.04, 1.25), (last + 2.5, 1.0), (end - 1.6, 0.7), (end, 0), (99, 0))[:, None], 1.6, 0.25), AT["wings"])


# Aditya's own recording of the Ferrari F2002, cut like a sound editor cuts: (shot, second in the shot, from, to, level, under
# which pitch it is dull, side from -1 to 1 at its begin and its end, speed). Each piece does what the car in the picture does.
CUTS = (
    ("dive", 0.0, 105.35, 117.50, 1.0, None, 0.5, 0.0, 1.0),  # through the corner and out of it, up through the gears, until time stops
    ("race_k", 0.30, 95.40, 96.95, 1.0, None, -0.1, 0.3, 1.0),  # out of the tunnel: it is there at once
    ("race_m", 0.0, 102.60, 105.30, 0.95, None, 0.0, 0.5, 1.0),  # he comes, and goes down through the gears before the corner
    ("race_q", 0.0, 56.40, 59.75, 1.05, None, -0.7, 0.8, 1.0),  # inside the bend: nearer and nearer, and by
    ("race_r", 0.0, 93.05, 95.85, 1.10, None, -0.6, 0.5, 1.0),  # the foot goes down, out of the bend before them
    ("race_e", 0.0, 86.10, 88.20, 1.0, None, 0.2, -0.2, 1.0),
    ("race_f", 0.0, 26.00, 28.20, 1.0, 3000, 0.0, 0.0, 1.0),  # in the helmet
    ("race_g", 0.0, 46.50, 47.95, 1.1, None, 0.5, -0.4, 1.03),  # out of his slipstream and by
    ("race_s", 0.0, 120.00, 120.92, 1.1, None, 0.2, 0.2, 1.0),  # side by side, until the sound is taken away
    ("race_s", 46.5 / 24, 121.10, 122.20, 1.35, None, 0.2, 0.3, 1.0),  # and all of it is back
    ("race_j", 0.0, 97.00, 101.6, 0.95, None, 0.1, 0.0, 1.0),  # away
)
# the others, farther off and a little lower: no two cars are in the same gear
OTHERS = (("dive", 5.9, 43.6, 49.0, 0.42, 0.95), ("race_k", 0.5, 19.0, 20.3, 0.40, 0.95), ("race_m", 1.0, 83.2, 85.1, 0.38, 0.96), ("race_q", 0.0, 43.5, 47.0, 0.62, 0.94), ("race_r", 0.0, 86.0, 88.8, 0.45, 0.92), ("race_s", 0.0, 110.6, 111.5, 0.60, 0.92), ("race_s", 46.5 / 24, 112.0, 113.0, 0.60, 0.92), ("race_e", 0.3, 112.0, 113.9, 0.55, 0.93), ("race_g", 0.0, 110.5, 112.5, 0.55, 0.92))


@cache
def ferrari() -> np.ndarray:
    return load(DATA[0] / "f2002.mp3")


def piece(begin: float, end: float, speed=1.0, hold=0.10) -> np.ndarray:
    """A piece of the recording at an even loudness, with a little of what comes after it, so that two pieces can lie over each other."""
    x = ferrari()[round(begin * RATE) : round((end + hold) * RATE)].copy()
    if speed != 1.0:
        k = np.arange(0, len(x) - 1, speed)
        x = np.stack([np.interp(k, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)
    x = high(x, 60)
    n = round(0.5 * RATE)
    env = np.sqrt(fftconvolve((x**2).mean(1), np.hanning(n) / np.hanning(n).sum(), "same").clip(1e-9))
    return x * (0.20 / np.maximum(env, 0.02))[:, None] ** 0.55 * 0.20**0.45 / 0.20**0.45  # half of the swell stays: a pass must swell


def real_engine(m: Mix) -> None:
    def put(shot, at, x, level, dull, left, right):
        n = len(x)
        u = np.linspace(0, 1, n)
        side = left + (right - left) * u * u * (3 - 2 * u)
        edge = round(0.045 * RATE)
        fade = np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / edge)
        x = (low(x, dull) if dull else x) * np.stack([np.sqrt(0.5 - 0.40 * side), np.sqrt(0.5 + 0.40 * side)], 1) * 2.4 * (fade * level)[:, None]
        m.lay(x, AT[shot] + at)

    for shot, at, begin, end, level, dull, left, right, speed in CUTS:
        x = piece(begin, end, speed, 0.0 if shot == "dive" else 0.10)
        if shot == "dive":  # from high above only the low part of it reaches us; then it opens, and at the wheel it is all there
            t = np.arange(len(x)) / RATE
            near = np.interp(t, (0, 5.0, 6.6, 8.2, 10.5), (0, 0.05, 0.35, 0.80, 1.0))[:, None]
            x = low(x, 600) * np.sqrt(1 - near) * np.interp(t, (0, 3.5, 6.0), (0.10, 0.35, 0.8))[:, None] + x * near
        if shot == "race_j":
            t = np.arange(len(x)) / RATE
            far = np.interp(t, (0.4, 2.6), (0, 1))[:, None]
            x = (x * (1 - far) + low(x, 900) * far) * np.interp(t, (0, 0.6, 1.5, 4.4), (1, 1, 0.5, 0))[:, None]
        put(shot, at, x, level, dull, left, right)
    for shot, at, begin, end, level, speed in OTHERS:
        put(shot, at, low(piece(begin, end, speed), 5200), level, None, 0.7, -0.5)


def engine(m: Mix) -> None:
    """Tyres and water of the race. The engines are real ones: `real_engine`."""
    for shot in (s for s in AT if s.startswith("race_") or s == "dive"):
        n = round((V3[shot][1] - cut.LESS.get(shot, 0)) / FPS * RATE)
        f = np.arange(n) / RATE * FPS
        fade = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (0.006 * RATE))
        when = drive3.when(shot, f)
        water = np.interp(f, *{"race_q": ((0, 50, 82), (0.5, 1.0, 0.7)), "race_r": ((0, 60, 66), (0.25, 0.6, 0.5)), "race_s": ((0, 21, 46, 47, 72), (1.2, 1.2, 0.0, 1.4, 1.3)), "dive": ((0, 140, 195, 288, 292, 342), (0.0, 0.02, 0.5, 1.0, 0.0, 0.0)), "race_k": ((0, 3, 9, 40), (0.0, 0.0, 1.3, 1.1)), "race_m": ((0, 30, 50, 64), (0.05, 0.3, 1.1, 1.0)), "race_n": ((0, 12, 18, 30), (0.3, 0.9, 1.2, 0.5)), "race_a": ((0, 49), (0.1, 0.5)), "race_b": ((0, 50), (0.5, 1.1)), "race_c": ((0, 33), (0.5, 0.6)), "race_d": ((0, 82), (0.05, 0.05)), "race_e": ((0, 49), (0.8, 0.8)), "race_f": ((0, 66), (1.3, 1.4)),
                              "race_g": ((0, 12, 14, 50), (1.4, 1.3, 0.5, 0.6)), "race_h": ((0, 25, 49), (0.05, 0.3, 0.8)), "race_i": ((0, 33), (0.9, 0.5)), "race_j": ((0, 10, 22, 33), (0.5, 0.4, 0, 0))}[shot])  # fmt: skip
        made, begin = motor.road(shot, RATE)  # tyres on a wet road, calculated from the same drive
        x = np.interp((when - begin) * RATE, np.arange(len(made)), made) * np.clip(np.gradient(when) * RATE * 3, 0, 1)
        late = round(0.011 * RATE)
        spray = np.stack([x, np.r_[np.zeros(late), x[:-late]]], 1) * 0.15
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
    pass  # (the real engine is enough)
    m.put("hit", a + stop, 0.55, 150, peak=True)


def behind_the_door(m: Mix) -> None:
    """While the shutter climbs it already hears the race: far away, through steel, nearer with every slat. The room is silent."""
    a, drop = AT["n_door"], AT["n_crest"] + 33 / FPS - 0.16
    for k, (late, loud, hz, peak) in enumerate(((0.9, 0.5, 420, 9.25), (1.9, 0.8, 800, 58.55), (2.75, 1.1, 1500, 77.0), (3.55, 1.5, 2600, 95.35))):
        x = low(piece(peak - 0.75, peak + 0.75), hz) * loud
        n = len(x)
        side = np.clip(0.5 + (np.arange(n) / RATE - 0.75) * (0.9 if k % 2 else -0.9), 0.08, 0.92)
        x = x * np.stack([1 - side, side], 1) * np.hanning(n)[:, None] ** 0.3
        x = x[: max(0, round((drop - (a + late - 0.75)) * RATE))]
        m.lay(room(x, 1.1, 0.5, 1800), a + late - 0.75)


def tunnel(m: Mix) -> None:
    """The hall wakes up. What one hears are blades, air, a belt and a light that runs over metal; then five hits, nothing, a voice."""
    import tunnel as hall

    a, n = AT["tunnel"], round((cut.V3["tunnel"][1] - 4) / FPS * RATE)  # until the light bursts
    k_ = hall.HASTE
    f = hall.WARP(np.arange(n) / RATE * FPS)  # pictures as the take was thought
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
    air = low(gas, 900) * 0.060 + band(m.pick.normal(0, 1, (n, 2)), 900, 5200) * 0.040 * (np.minimum(2.3, wind) ** 1.7)[:, None]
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
        m.lay((tone[:, None] * 0.17 + sand) * up[:, None] * pan, a + float(np.interp(first, hall.WARP(np.arange(0, 240)), np.arange(0, 240))) / FPS - 0.25)
    end = a + (cut.V3["tunnel"][1] - 12) / FPS  # here the cells of the light begin to break
    # The real one wakes: short bursts of full throttle out of the corners of the recording, each higher than the last, and then it is
    # held, climbs through two gears, and comes at us with its highest scream just as the light bursts.
    whole = end + 0.24 - a
    at, bursts = 0.35, (23.45, 110.1, 47.05, 86.75, 24.25, 48.15, 111.4, 87.9, 113.9)
    for k, begin in enumerate(bursts):
        gap = (1.02, 0.98, 0.94, 0.90, 0.84, 0.76, 0.66, 0.56, 0.50)[k]
        if at + gap > whole - 4.9:
            break
        x = piece(begin, begin + 0.62 * gap + 0.25, 0.80 + 0.035 * k)
        t = np.arange(len(x)) / RATE
        x = x * (np.clip(t / 0.05, 0, 1) * np.exp(-np.maximum(0, t - 0.52 * gap) / 0.085))[:, None]
        m.lay(room(x * (1.5 + 0.10 * k), 1.5, 0.34, 2800), a + at)
        at += gap
    for begin, last, since, level, glide in ((27.60, 30.35, whole - 5.0, 1.7, 0.05), (92.75, 95.42, whole - 2.62, 2.4, 0.05)):
        x = piece(begin, last, 1.0, 0.12)
        t = np.arange(len(x)) / RATE
        m.lay(room(x * (level * np.clip(t / 0.12, 0, 1) * np.clip((t[-1] - t) / 0.10, 0, 1))[:, None], 1.5, 0.30, 3000), a + since)
    # And the air, which was behind everything, comes past the ear: gusts that open, from left to right, faster and faster
    at, gap = 0.55, 1.15
    while at < whole - 0.3:
        q = round((0.55 + gap) * RATE)
        t = np.arange(q) / q
        puff = band(m.pick.normal(0, 1, (q, 2)), 260, 2400) + 0.7 * band(m.pick.normal(0, 1, (q, 2)), 2400, 8000) * (t**0.5)[:, None]
        pan = np.stack([np.cos(t * np.pi / 2), np.sin(t * np.pi / 2)], 1)
        m.lay(puff * (np.sin(np.pi * t**0.8) ** 2)[:, None] * pan * (0.07 + 0.10 * at / whole), a + at - 0.25)
        at, gap = at + gap, max(0.34, gap * 0.87)
    m.put("burst", a + float(np.interp(hall.FIRES, hall.WARP(np.arange(0, 240)), np.arange(0, 240))) / FPS, 0.55, 5000)
    pass  # (the real engine is enough)
    for k in range(5):  # five lamps that nobody sees
        at = end - 0.55 - (4 - k) * 0.5 * BEAT
        m.put("hit", at, 0.62 + 0.07 * k, 420, peak=True)
        m.put("latch1", at, 0.36, 2600, 0.5, None, 0.8, True)
    say = level_to(load(HERE / "call-lights.mp3"), 0.24)
    wide = say.copy()
    for late, much in ((0.083, 0.40), (0.121, 0.30), (0.31, 0.16)):
        x = int(late * RATE)
        wide[x:] += much * low(say, 3000)[:-x]
    m.lay(high(wide, 200) * 1.25, end + 0.20 - 1.56)  # "go" falls on the picture on which the light bursts
    m.put("rise", end - 0.02, 0.40, None, 0.5, None, 1.0, True)
    # It bursts: everything is pulled into it, the lowest tone falls, a breath of nothing, and time runs again.
    over = end + 0.22
    m.put("rush", over, 1.0, None, 0.5, None, 0.9, True)
    m.put("rush", over + 0.05, 0.7, 700, 0.5, None, 0.5, True)
    q = round(1.5 * RATE)
    t = np.arange(q) / RATE
    fall = np.sin(2 * np.pi * np.cumsum(30 + 62 * np.exp(-t / 0.30)) / RATE) * np.exp(-t / 0.55)
    m.lay(np.stack([fall, fall], 1) * 0.62, over - 0.02)


def real(name: str) -> np.ndarray | None:
    file = DATA[0] / f"{name}.mp3"
    return load(file) if file.exists() else None


def weather(m: Mix) -> None:
    """Rain that was recorded, and wind. Over the land it is wide, at the wheel it is near, in the helmet it drums; a storm far away."""
    a, rain, wind, storm = AT, real("rain"), real("wind"), real("thunder")
    stop, race, end = a["dive"] + 292 / FPS, a["race_k"], a["wings"]
    if rain is not None:
        bed = endless(level_to(rain, 0.11), N)
        m.out += high(bed, 180) * curve(T, (0, 0), (a["dive"], 0), (a["dive"] + 0.8, 0.45), (stop - 4, 0.60), (stop - 0.05, 1.0), (stop, 0), (race + 0.25, 0), (race + 0.6, 1.0), (a["race_j"], 0.9), (end, 0.5), (end + 3.0, 0.0), (LONG, 0))[:, None]
        drum = endless(level_to(band(rain, 900, 6000), 0.10), N)
        m.out += drum * curve(T, (0, 0), (a["race_f"] - 0.02, 0), (a["race_f"] + 0.03, 1.4), (a["race_g"] - 0.03, 1.4), (a["race_g"], 0), (LONG, 0))[:, None]
    if wind is not None:
        bed = endless(level_to(wind, 0.10), N)
        m.out += bed * curve(T, (0, 0), (a["dive"], 0), (a["dive"] + 0.6, 1.1), (stop - 5, 1.0), (stop - 2, 0.5), (stop, 0), (race, 0), (race + 0.5, 0.5), (a["race_g"], 0.7), (end, 0.8), (end + 4, 0.25), (a["reach"], 0), (LONG, 0))[:, None]
    if storm is not None:
        for at, level in ((a["dive"] + 1.0, 0.30), (a["race_m"] + 0.2, 0.35)):
            x = low(level_to(storm, 0.16), 420)[: round(7 * RATE)] * level * 2
            m.lay(x * np.interp(np.arange(len(x)) / RATE, (0, 0.5, 5, 7), (0, 1, 0.6, 0))[:, None], at)


def people(m: Mix) -> None:
    """Who sits on the stands and who cries out of the loudspeakers. The crowd swells as the cars come by and dies behind them (so it was
    done for the Silverstone of *F1*, a race without music). Our own voice, `commentator.py`: two fight, and a third goes through."""
    a = AT
    crowd = level_to(m.sound("stadium"), 0.16)
    bed = high(endless(crowd, N), 140)
    m.out += bed * curve(T, (0, 0), (a["race_m"] - 0.1, 0), (a["race_m"] + 0.6, 0.35), (a["race_q"] + 1.0, 0.8), (a["race_q"] + 2.6, 2.4), (a["race_r"] + 0.4, 2.0), (a["race_r"] + 2.3, 2.6), (a["race_e"] - 0.02, 1.2), (a["race_e"] + 0.3, 0.15), (a["race_f"], 0), (LONG, 0))[:, None]
    m.put("cheer", a["race_r"] - 0.15, 0.85, None, 0.5, ((0, 0), (0.5, 1), (1.9, 0.8), (3.2, 0.0), (99, 0)))
    cry = level_to(load(HERE / "call-through.mp3"), 0.30)
    for lo, hi, deep in ((1.05, 4.5, 0.72), (5.6, 8.8, 0.50)):  # whoever mixes a race pulls the engines down under the one sentence that counts
        u = a["race_m"]
        m.out *= curve(T, (0, 1), (u + lo - 0.12, 1), (u + lo, deep), (u + hi, deep), (u + hi + 0.35, 1), (LONG, 1))[:, None]
    m.lay(high(cry, 220), a["race_m"])


def slower(x: np.ndarray, speed: float) -> np.ndarray:
    """Lower and longer, as a tape does it: what is large has a deep and slow voice."""
    at = np.arange(0, len(x) - 1, speed)
    return np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)


def bent(x: np.ndarray, seconds: float, *pitch) -> np.ndarray:
    """A voice made to sing another line: its own pitch is found every hundredth of a second, and the tape runs so that `pitch` comes out."""
    mono, step, size = x.mean(1), round(0.010 * RATE), 2048
    f = np.fft.rfftfreq(size, 1 / RATE)
    mask = (f > 1800) & (f < 5200)
    own = np.array([f[mask][np.abs(np.fft.rfft(mono[k : k + size] * np.hanning(size)))[mask].argmax()] for k in range(0, len(mono) - size, step)])
    from scipy.ndimage import median_filter

    own = gaussian_filter1d(median_filter(own, 9).astype(float), 3)
    loud = np.sqrt(np.convolve(mono**2, np.ones(step) / step, "same"))
    first, last = np.flatnonzero(loud > 0.12 * loud.max())[[0, -1]]
    n, at, out = round(seconds * RATE), float(first), []
    want = np.interp(np.arange(n) / RATE, *zip(*pitch, strict=True))
    for k in range(n):  # at the end of the breath it goes back a little and sings on
        out.append(at)
        at += want[k] / own[min(len(own) - 1, int(at / step))]
        if at > last:
            at -= 0.32 * RATE
    return np.stack([np.interp(out, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)


def cry(loud: float) -> np.ndarray:
    """Garuda. A true eagle only chirps; what films give it is the hawk. Built as the great screams of the cinema are (measured): it jumps
    up, holds one high note, is torn by its own breath, and falls. Our own hawk sings it, an octave lower hums another, under them a lion."""
    hawk, lion = level_to(load(HERE / "hawk.mp3"), 0.20), level_to(load(HERE / "lion.mp3"), 0.20)
    n = round(6.5 * RATE)
    t = np.arange(n) / RATE
    line = ((0.0, 1950), (0.10, 2080), (0.16, 2060), (0.22, 2330), (0.34, 2480), (1.05, 2500), (1.25, 2260), (1.50, 2080), (1.75, 1760))
    out = np.zeros((n, 2))
    for x, much in ((bent(hawk, 1.78, *line), 1.5), (bent(hawk, 1.80, *((a, b * 0.502) for a, b in line)), 0.75), (bent(hawk, 1.70, *((a, b * 1.497) for a, b in line)), 0.30), (slower(lion, 0.60), 0.85)):
        k = min(len(x), n)
        out[:k] += much * x[:k]
    shape = np.interp(t, (0, 0.03, 0.20, 0.35, 1.1, 1.6, 1.85), (0, 0.7, 0.75, 1, 1, 0.7, 0))
    rough = np.random.default_rng(8).normal(0, 1, (n, 2))
    breath = band(rough, 1500, 6200) * (0.55 + 0.45 * np.abs(drive3.hum(t, 210, 62)))[:, None]  # the throat flutters sixty times in a second
    out += breath * (shape * 0.17)[:, None]
    flutter = 1 - 0.22 * np.clip(drive3.hum(t, 211, 47), -1, 1)
    out = np.tanh(out * flutter[:, None] * 3.0) / 3.0
    out *= np.interp(t, (0, 0.02, 1.7, 1.95, 2.6), (0, 1, 1, 0.25, 0))[:, None]
    for late, much, top in ((0.13, 0.30, 5200), (0.29, 0.26, 4200), (0.52, 0.24, 3200), (0.88, 0.20, 2500), (1.4, 0.15, 1900), (2.1, 0.10, 1400), (3.0, 0.06, 1000)):  # from cloud to cloud
        i = round(late * RATE)
        out[i:] += much * low(out, top)[:-i]
    return out * loud


def gold_(m: Mix) -> None:
    """The entrance in liquid gold (`molten.py`): heavy, slow, hot. It falls as a thread, runs, breathes bubbles, hisses where it is fresh, and sets."""
    import entry
    import molten

    begin = AT["n_line"] + molten.HIT / FPS
    end = AT["n_crest"] + entry.DROP / FPS
    n = round((end - begin) * RATE)
    t = np.arange(n) / RATE
    swell = lambda *p: np.interp(t + begin, *zip(*p, strict=True))  # noqa: E731
    run = swell((begin, 0.25), (AT["n_name"], 0.55), (AT["n_wheel"] - 0.15, 0.95), (AT["n_wheel"] + 0.8, 0.5), (AT["n_number"] - 0.1, 1.0), (AT["n_number"] + 1.2, 0.85), (AT["n_door"] + 0.6, 0.5), (AT["n_door"] + 2.6, 0.8), (AT["n_crest"], 0.55), (end - 0.5, 0.35), (end, 0.0))
    thick = band(m.pick.normal(0, 1, (n, 2)), 55, 340) * (0.45 + 0.55 * np.abs(drive3.hum(t, 301, 5.2)))[:, None]
    wet = band(m.pick.normal(0, 1, (n, 2)), 340, 1500) * (np.abs(drive3.hum(t, 302, 11)) ** 1.6)[:, None]
    hiss = band(m.pick.normal(0, 1, (n, 2)), 3800, 9500) * (np.abs(drive3.hum(t, 303, 7)) ** 2)[:, None]
    m.lay((thick * 0.55 + wet * 0.26 + hiss * 0.055) * run[:, None] * 0.55, begin)
    for at in np.sort(m.pick.uniform(begin + 0.1, end - 0.3, 150)):  # thick bubbles, each goes up in pitch as it opens
        q = round(m.pick.uniform(0.035, 0.11) * RATE)
        u = np.arange(q) / RATE
        f0 = m.pick.uniform(110, 420)
        tone = np.sin(2 * np.pi * (f0 * u + f0 * 3.2 * u * u)) * np.sin(np.pi * np.arange(q) / q) ** 1.5
        side = m.pick.uniform(0.25, 0.75)
        m.lay(np.stack([tone * (1 - side), tone * side], 1) * m.pick.uniform(0.05, 0.19) * float(np.interp(at - begin, t, run)), at)
    q = round(0.5 * RATE)
    u = np.arange(q) / RATE
    m.lay(np.stack([np.sin(2 * np.pi * np.cumsum(42 + 60 * np.exp(-u / 0.05)) / RATE) * np.exp(-u / 0.14)] * 2, 1) * 0.5, begin)  # the first drop is heavy
    q = round(2.2 * RATE)
    u = np.arange(q) / RATE
    ring = band(m.pick.normal(0, 1, (q, 2)), 2600, 9000) * (np.exp(-u / 0.42) * np.clip(u / 0.02, 0, 1))[:, None]
    creak = band(m.pick.normal(0, 1, (q, 2)), 500, 2400) * (np.exp(-u / 0.5) * (np.abs(drive3.hum(u, 305, 60)) ** 5))[:, None]
    m.lay(ring * 0.16 + creak * 0.6, end + 0.02)  # and it sets, all at once


QUIET = (21.5 / FPS, 46.5 / FPS)  # of `race_s`: light is faster than sound


def storm_(m: Mix) -> None:
    """Zero. Then the thunder brings everything back at once."""
    at = AT["race_s"] + QUIET[1]
    q = round(2.6 * RATE)
    t = np.arange(q) / RATE
    crack = band(m.pick.normal(0, 1, (q, 2)), 900, 7000) * (np.exp(-t / 0.05) + 0.5 * np.exp(-((t - 0.11) / 0.03) ** 2) + 0.35 * np.exp(-((t - 0.19) / 0.05) ** 2))[:, None]
    roll = band(m.pick.normal(0, 1, (q, 2)), 28, 190) * (np.exp(-t / 0.9) * (0.7 + 0.3 * drive3.hum(t, 170, 9)))[:, None]
    deep = np.sin(2 * np.pi * np.cumsum(32 + 44 * np.exp(-t / 0.16)) / RATE) * np.exp(-t / 0.7)
    m.lay(crack * 0.55 + roll * 1.5 + np.stack([deep, deep], 1) * 0.85, at)
    m.lay(high(low(cry(0.22), 1500), 120), AT["wings"] + 2.2)  # once more, very far, when the car gets his wings
    thunder = real("thunder")
    if thunder is not None:
        x = level_to(thunder, 0.20)[: round(5 * RATE)]
        m.lay(x * np.interp(np.arange(len(x)) / RATE, (0, 0.01, 2, 5), (0, 1, 0.7, 0))[:, None] * 1.4, at)
    when = at + 0.42  # first the blow, then the voice; and while he cries all others are silent
    m.out *= curve(T, (0, 1), (when - 0.03, 1), (when + 0.05, 0.30), (when + 1.55, 0.34), (when + 2.1, 1), (LONG, 1))[:, None]
    m.lay(cry(2.3), when)


def hand_(m: Mix) -> None:
    """Something very large comes down very quietly; leather; then a sheet of paper as large as Silverstone is unrolled over the land."""
    import giant

    a = AT["reach"]
    n = round((cut.V3["reach"][1] / FPS + 0.6) * RATE)
    f = np.arange(n) / RATE * FPS
    for k in range(9):  # drops from the car, long apart
        q = int(0.05 * RATE)
        t = np.arange(q) / RATE
        m.lay(np.stack([np.sin(2 * np.pi * (1500 - 9000 * t) * t) * np.exp(-t / 0.008)] * 2, 1) * 0.05 * m.pick.uniform(0.4, 1), a + 0.25 + 0.26 * k + m.pick.uniform(0, 0.12))
    weight = np.sin(2 * np.pi * np.cumsum(27 + 9 * np.interp(f, (giant.COMES, giant.TAKES), (0, 1))) / RATE) * curve(f, (0, 0), (giant.COMES, 0), (giant.TAKES - 6, 0.34), (giant.TAKES + 2, 0.10), (giant.PASSES, 0.30), (120, 0), (999, 0))
    air = band(m.pick.normal(0, 1, (n, 2)), 60, 420) * curve(f, (0, 0.03), (giant.COMES, 0.04), (giant.TAKES - 8, 0.34), (giant.TAKES, 0.08), (giant.LIFTS + 8, 0.14), (130, 0.02), (999, 0))[:, None]
    m.lay(np.stack([weight, weight], 1) + air, a)
    # It lands. First the ground hums and everything loose begins to rattle, then one blow that is felt and not heard, and the land answers.
    shake = np.array([giant.quake(v) for v in f[:: RATE // 200]])
    shake = np.interp(np.arange(n), np.arange(len(shake)) * (RATE // 200), shake)
    hum_ = band(m.pick.normal(0, 1, (n, 2)), 22, 95)
    rattle = band(m.pick.normal(0, 1, (n, 2)), 700, 3600) * (np.abs(drive3.hum(f / FPS, 191, 34)) ** 3)[:, None]
    m.lay(hum_ * (shake * 1.5)[:, None] + rattle * (shake**1.3 * 0.20)[:, None], a)
    t = np.arange(round(2.4 * RATE)) / RATE
    blow = np.sin(2 * np.pi * np.cumsum(23 + 48 * np.exp(-t / 0.07)) / RATE) * np.exp(-t / 0.55)
    clap = band(m.pick.normal(0, 1, (len(t), 2)), 60, 520) * np.exp(-t / 0.10)[:, None]
    far = band(m.pick.normal(0, 1, (len(t), 2)), 30, 160) * (np.clip(t / 0.35, 0, 1) * np.exp(-t / 0.8))[:, None]
    m.lay(np.stack([blow, blow], 1) * 1.15 + clap * 0.55 + far * 0.6, a + giant.LANDS / FPS)
    for k in range(70):  # the water that leapt falls back on the road
        q = int(0.03 * RATE)
        u = np.arange(q) / RATE
        m.lay(band(m.pick.normal(0, 1, (q, 2)), 1800, 7500) * np.exp(-u / 0.004)[:, None] * m.pick.uniform(0.02, 0.10), a + giant.LANDS / FPS + 0.18 + m.pick.gamma(2.2, 0.085))
    crow = level_to(load(HERE / "crow.mp3"), 0.10)
    for at, much, speed, side in ((0.0, 0.75, 1.0, 0.3), (0.35, 0.5, 1.12, 0.75), (0.8, 0.35, 0.93, 0.5)):  # real ones, before one sees why
        x = high(slower(crow, speed), 500)[: round(1.5 * RATE)] * np.interp(np.arange(round(1.5 * RATE)) / RATE, (0, 0.02, 1.0, 1.5), (0, 1, 0.7, 0))[:, None]
        m.lay(x * (1 - side, side) * 2 * much, a + (giant.COMES + 1) / FPS + at)
    for k in range(26):  # wings out of the trees, before one sees why
        at, side = m.pick.exponential(0.5), m.pick.uniform(0.2, 0.8)
        for beat in range(7):
            q = int(0.055 * RATE)
            m.lay(band(m.pick.normal(0, 1, (q, 2)), 350, 2200) * np.hanning(q)[:, None] * (1 - side, side) * 0.035 * 0.8**beat, a + (giant.COMES + 2) / FPS + at + beat * 0.115)
    for at, level in ((giant.TAKES - 9, 0.7), (giant.TAKES, 1.0), (giant.LIFTS, 0.6)):  # a glove that closes
        q = int(0.30 * RATE)
        m.lay(band(m.pick.normal(0, 1, (q, 2)), 240, 1900) * np.hanning(q)[:, None] * level * 0.16, a + at / FPS)
    near = np.exp(-(((f - giant.PASSES) / 11) ** 2)) + 0.12 * (f > giant.ROLLS) * (f < giant.GONE)
    paper = band(m.pick.normal(0, 1, (n, 2)), 700, 6500) * (0.35 + 0.65 * np.abs(drive3.hum(f / FPS, 181, 26)) ** 1.5)[:, None] + 1.6 * band(m.pick.normal(0, 1, (n, 2)), 45, 260)
    m.lay(paper * (near * 0.42)[:, None], a)
    back = curve(f, (0, 0), (giant.GONE - 4, 0), (giant.GONE + 10, 0.10), (134, 0.04), (999, 0))  # and it lies, and slides a little
    m.lay(band(m.pick.normal(0, 1, (n, 2)), 900, 4200) * (back * (0.5 + 0.5 * drive3.hum(f / FPS, 183, 6)))[:, None], a)


def main(sounds: Path, data: Path, out: Path) -> None:
    land.FOLDER[0] = DATA[0] = data
    m = Mix(sounds)
    a = AT
    song(m)
    # The feather: an empty room, the air it moves, the point on stone.
    m.noise(60, 900, (0.2, 0.014), (7.0, 0.010), (7.6, 0))
    for k, (at, ear) in enumerate(((0.05, 0.3), (0.55, 0.7), (1.05, 0.35), (1.5, 0.55))):
        n = int(0.95 * RATE)
        m.lay(band(m.pick.normal(0, 1, (n, 2)), 300, 2600) * np.sin(np.pi * np.arange(n) / n)[:, None] ** 2 * (1 - ear, ear) * 0.05, at)
    n = round(4.85 * RATE)
    t = np.arange(n) / RATE
    pen = (0.42 + 0.58 * np.abs(drive3.hum(t, 90, 7)) ** 0.7) * (0.72 + 0.28 * drive3.hum(t, 91, 1.6)) * np.clip(t / 0.25, 0, 1) * np.clip((t[-1] - t) / 0.35, 0, 1)  # one breath: it gets softer between words and never stops
    m.lay(band(m.pick.normal(0, 1, (n, 2)), 1800, 6500) * (pen * 0.055)[:, None], 1.92)
    tunnel(m)
    behind_the_door(m)
    dive_(m)
    engine(m)
    real_engine(m)
    weather(m)
    # Stowe: he brakes. Carbon that rubs, and the engine that goes down through its gears, comes from the drive itself.
    n = round(1.5 * RATE)
    t = np.arange(n) / RATE
    rub = band(m.pick.normal(0, 1, (n, 2)), 1900, 3600) * (0.5 + 0.5 * np.abs(drive3.hum(t, 140, 31)))[:, None] * curve(t, (0, 0), (0.5, 0.3), (1.1, 1), (1.5, 0))[:, None]
    m.lay(rub * 0.11, a["race_m"] + 0.9)
    m.put("pass", a["race_q"] + 50 / FPS, 0.85, 7000, 0.55, None, 1.0, True)
    m.put("rush", a["race_r"] + 31 / FPS, 0.45, 3200, 0.5, None, 1.3, True)  # the mast
    pass  # (the real engine is enough)
    if os.environ.get("GOLD"):
        gold_(m)
    people(m)
    storm_(m)
    hand_(m)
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
    pass  # (the real engine is enough)
    # No sudden end: the engine goes away over the cut and is the wind that the wings are made of.
    pass  # (the real engine is enough)
    m.put("rush", a["wings"] + 0.35, 0.50, 2200, 0.5, ((0, 0), (0.8, 1), (2.4, 0.5), (4.5, 0), (99, 0)), 0.6)
    # Wind becomes wings. The last feather.
    m.noise(260, 2600, (a["race_j"] + 1.0, 0), (a["wings"], 0.03), (a["wings"] + 5.0, 0.05), (a["wings"] + 5.9, 0.005), (a["wings"] + 6.3, 0))
    ting = a["wings"] + 148 / FPS
    m.put("hit", ting, 0.75, 170, peak=True, echo=1.6)  # a deep soft beat and the music: nothing rings
    for k in range(5):
        m.put("tick-near", a["crest"] + (14 + 16.5 * k + 6) / FPS, 0.30, 3000, 0.3 + 0.1 * k)
    # The desk.
    m.noise(50, 420, (a["hand"] - 1.2, 0), (a["hand"] + 0.2, 0.034), (LONG - 0.9, 0.024), (LONG - 0.02, 0.003))
    n = round(2.0 * RATE)
    t = np.arange(n) / RATE
    m.lay(band(m.pick.normal(0, 1, (n, 2)), 900, 4200) * (np.abs(np.sin(2 * np.pi * 1.9 * t)) ** 0.5 * (0.6 + 0.4 * drive3.hum(t, 97, 9)) * curve(t, (0, 0.2), (0.15, 1), (1.4, 0.7), (1.9, 0)) * 0.060)[:, None], a["hand"] - 2.3 if "paper" not in a else a["paper"])
    for at, level in ((0.3, 0.35), (1.4, 0.5), (2.16, 0.9), (2.66, 0.6)):  # a glove
        n = int(0.15 * RATE)
        m.lay(band(m.pick.normal(0, 1, (n, 2)), 350, 2300) * np.hanning(n)[:, None] * level * 0.05, a["hand"] + at)
    m.put("set0", a["hand"] + 52 / FPS, 0.28, 3000, 0.45, None, 0.8, True, 0.5)
    m.put("click", a["click_off"] + 12 / FPS, 0.5, 5200, 0.66, None, 1.15, True, 0.4)
    for k, loud in ((1, 0.62), (2, 0.50)):  # a heart, slower, and it is off
        m.put("heart", a["click_off"] + 12 / FPS + (1.05 * k + 0.12 * k * k) * BEAT, loud, 240)
    # The last feather: an almost empty room. Each time it turns it moves a little air; it lies down, and one hears paper.
    import bench

    off = a["click_off"]
    for k, when in enumerate((0.2, 1.05, 1.9, 2.75)):
        n = int(0.85 * RATE)
        m.lay(band(m.pick.normal(0, 1, (n, 2)), 240, 1700) * np.sin(np.pi * np.arange(n) / n)[:, None] ** 2 * ((0.35, 0.65) if k % 2 else (0.25, 0.75)) * (0.060 - 0.008 * k), off + bench.FALLS / FPS + when)
    n = int(0.22 * RATE)
    m.lay(band(m.pick.normal(0, 1, (n, 2)), 700, 3800) * (np.hanning(n) ** 1.6)[:, None] * (0.4, 0.6) * 0.030, off + bench.LIES / FPS - 0.12)
    m.put("heart", off + (bench.LIES + 8) / FPS, 0.60, 200)
    m.put("heart", off + bench.BLINKS / FPS, 0.85, 220, peak=True)  # the last beat of its heart is the red lamp on the shelf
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
