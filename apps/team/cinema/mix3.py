"""All the sound of version 3, 104.3 seconds: song, engines, water, steel, and the silences between them.

python apps/team/cinema/mix3.py <sounds> <folder of silverstone.npz> <out.wav>          (numpy, scipy, ffmpeg, bpy for `land.py`)

Every time comes from the clock in `cut.py`, every engine from the drive in `drive3.py`: what one hears is what one sees.
Nobody who calculates can hear. The last word on each of these is Aditya's.
"""

import sys
from pathlib import Path

import cut
import drive3
import land
import numpy as np
from cut import FPS, V3
from mix import HERE, RATE, band, curve, endless, level_to, load, low
from mix_c import bell
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, sosfilt

BEAT = 60 / cut.BPM
LONG = sum(n for _, n in V3.values()) / FPS
AT = {shot: a / FPS for shot, (a, _) in V3.items()}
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
    wings = level_to(load(m.sounds / "wings.mp3"), 0.15)
    t, last = np.arange(len(wings)) / RATE, 148 / FPS
    end = (AT["paper"] - AT["wings"]) + 0.6
    m.lay(room(wings * curve(t, (0, 0), (1.2, 0.55), (last - 1.3, 1.0), (last - 0.5, 0.06), (last - 0.02, 0.0), (last + 0.04, 1.25), (last + 2.5, 1.0), (end - 1.6, 0.7), (end, 0), (99, 0))[:, None], 1.6, 0.25), AT["wings"])


def engine(m: Mix) -> None:
    """Eight engines from one rule: a beat for each cylinder that fires, harder with the throttle, and the pipe that colours it."""
    for shot in (s for s in V3 if s.startswith("race_")):
        n = round(V3[shot][1] / FPS * RATE)
        f = np.arange(n) / RATE * FPS
        fade = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (0.006 * RATE))
        for k in drive3.cars(shot):
            r, when = drive3.run(shot, k), drive3.when(shot, f)
            get = lambda name: np.interp(when, r["t"], r[name])  # noqa: B023, E731
            ours = {name: np.interp(when, drive3.run(shot, 0)["t"], drive3.run(shot, 0)[name]) for name in ("x", "y", "yaw")}
            rpm, push = get("rpm"), get("ax")
            stretch = np.gradient(when) * RATE  # when time sinks, every tone sinks with it
            if shot in ("race_a", "race_b"):
                rpm = np.maximum(rpm, 9800 - 300 * k) + 500 * drive3.hum(when, 70 + k, 6)
            tone = rpm / 60 * (3.0 if k == 0 else 1.5) * (1 - 0.02 * k) * stretch
            phase = 2 * np.pi * np.cumsum(tone) / RATE
            wobble = 0.35 * drive3.hum(when, 80 + k, 40)
            x = sum(a * np.sin(h * phase + wobble * h + k) for h, a in ((0.5, 0.35), (1, 1.0), (1.5, 0.28), (2, 0.62), (3, 0.42), (4, 0.25), (6, 0.16), (9, 0.08)))
            x = np.tanh((1.6 if k == 0 else 2.6) * x) + (0.10 if k == 0 else 0.32) * m.pick.normal(0, 1, n) * (0.6 + 0.4 * np.sin(phase * 0.5))
            x *= 0.62 + 0.38 * (push > -3)
            dx, dy = get("x") - ours["x"], get("y") - ours["y"]
            away = np.hypot(dx, dy)
            side = (dx * np.cos(ours["yaw"]) - dy * np.sin(ours["yaw"])) / np.maximum(1.5, away)
            # How near the lens is: bolted to us, or far away.
            lens = {"race_d": 190.0, "race_h": 0.0, "race_g": 3.2, "race_a": 0.0, "race_j": 5.0}.get(shot, 1.4)
            if shot == "race_h":
                lens = np.maximum(8, 165 - 78 * (f / FPS))
            if shot == "race_a":
                lens = 1.5 + np.hypot(ours["x"] - ours["x"][0], ours["y"] - ours["y"][0])
            loud = 1 / (1 + (np.hypot(away, lens) / 3.4) ** (0.85 if k else 1.0)) * (0.60 if k == 0 else 0.62)
            x = np.stack([x * np.sqrt(0.5 - 0.42 * side), x * np.sqrt(0.5 + 0.42 * side)], 1) * (loud * fade)[:, None]
            x = high(low(x, 6200 if k == 0 else 2100), 70)
            if shot == "race_f":
                x = low(x, 900) * 1.5
            if shot == "race_g":  # out of the grey: all the highs at once
                out = np.clip((f - 12) / 2, 0, 1)[:, None]
                x = low(x, 900) * (1 - out) * 1.3 + x * out
            if shot == "race_d":
                x = low(x, 1500) * 3.2
            if shot == "race_j":
                x *= np.clip(1 - (f - 10) / 12, 0, 1)[:, None]
            m.lay(x * 0.55, AT[shot])
        water = np.interp(f, *{"race_a": ((0, 49), (0.1, 0.5)), "race_b": ((0, 50), (0.5, 1.1)), "race_c": ((0, 33), (0.5, 0.6)), "race_d": ((0, 82), (0.05, 0.05)), "race_e": ((0, 49), (0.8, 0.8)), "race_f": ((0, 66), (1.3, 1.4)),
                              "race_g": ((0, 12, 14, 50), (1.4, 1.3, 0.5, 0.6)), "race_h": ((0, 25, 49), (0.05, 0.3, 0.8)), "race_i": ((0, 33), (0.9, 0.5)), "race_j": ((0, 10, 22, 33), (0.5, 0.4, 0, 0))}[shot])  # fmt: skip
        spray = band(m.pick.normal(0, 1, (n, 2)), 500, 900 if shot == "race_f" else 7500) * 0.075 + low(m.pick.normal(0, 1, (n, 2)), 180) * 0.10
        m.lay(spray * (water * fade)[:, None], AT[shot])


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
    # The garage.
    m.noise(40, 300, (a["g_line"], 0), (a["g_line"] + 0.5, 0.016), (a["door"] + 2, 0.010), (a["over"], 0))
    hum = sum(np.sin(2 * np.pi * 100 * h * T + h) / h**1.5 for h in (1, 2, 3, 5))
    for k, shot in enumerate(("g_line", "g_name", "g_wheel", "g_number", "g_crest")):
        ear, at = (0.5, 0.25, 0.3, 0.8, 0.65)[k], a[shot]
        for late, level in ((0, 0.5), (0.11 + 0.02 * k, 0.28), (0.24, 0.36)):
            m.put("click", at + late, level * (0.8, 1, 0.9, 0.55, 1)[k], 6000, ear, None, 0.85 + 0.07 * k, True, 0.8)
        m.out += (hum * curve(T, (0, 0), (at, 0), (at + 0.3, 0.0035), (a["over"], 0), (LONG, 0)))[:, None] * (1 - ear, ear)
    m.put("engine-start", a["g_crest"], 0.50, 2600, 0.6, ((0, 0), (0.1, 1), (4.5, 0.9), (6.4, 0.5), (7.0, 0), (99, 0)), echo=1.2)
    # The door: a jerk, then its motor, a flag rope, wind.
    m.put("door", a["door"], 0.8, 5000, echo=1.3)
    m.put("hoist", a["door"] + 0.15, 0.55, 4200, shape=((0, 0), (0.1, 1), (1.7, 1), (2.0, 0), (99, 0)))
    m.noise(200, 1600, (a["door"] + 0.5, 0), (a["out"], 0.030), (a["out"] + 1.3, 0.05), (a["over"] - 0.68, 0.012), (a["over"], 0.05), (a["down"], 0.07), (a["grid"], 0.03), (a["stop"] + 1, 0))
    m.put("engine-near", a["out"] + 0.3, 0.55, 3800, 0.5, ((0, 0), (0.2, 1), (1.2, 0.8), (1.36, 0), (99, 0)))
    for k in range(5):
        m.put("latch1", a["out"] + 0.2 + 0.37 * k, 0.05, None, 0.85, None, 1.9 + 0.1 * k)
    # Over Silverstone: the shadow of the hand, more felt than heard.
    shadow = a["over"] + 105 / FPS
    m.out += (np.sin(2 * np.pi * 41 * T) + 0.5 * np.sin(2 * np.pi * 47 * T))[:, None] * curve(T, (0, 0), (shadow - 0.6, 0), (shadow, 0.10), (shadow + 0.7, 0), (LONG, 0))[:, None]
    m.put("rush", a["down"] + 0.55, 0.55, 3500, peak=True)
    crowd = endless(level_to(load(HERE / "stadium.mp3"), 0.07), N)
    flash = 45 * BEAT
    m.out += low(crowd, 3200) * curve(T, (0, 0), (a["over"] + 0.5, 0), (a["over"] + 2, 0.5), (a["down"] + 1, 1.0), (flash, 1.3), (flash + 0.015, 0), (LONG, 0))[:, None]
    m.put("engine-revs", a["grid"] - 0.3, 0.42, 2400, 0.42, ((0, 0), (0.3, 1), (flash - a["grid"] + 0.29, 1), (flash - a["grid"] + 0.31, 0), (99, 0)), 0.8)
    for b in (flash,):  # all of it ends within fifteen thousandths
        m.out *= np.where((T > b + 0.012) & (T < b + 0.03), 0, 1)[:, None]
    m.put("flash", flash, 0.55)
    drop = a["stop"] + 27 / FPS
    m.put("rush", drop, 0.30, 320, peak=True, speed=0.6)
    m.noise(90, 260, (drop - 0.25, 0), (drop, 0.09), (drop + 0.25, 0))
    m.put("heart", a["into"] + 0.15, 0.95, 240)
    # The watch: near, dry, oil and steel.
    for b in range(49, 70):
        m.put("tick-near", b * BEAT - 0.012, 0.34 if b < 60 else 0.24, None, 0.5 + 0.12 * (-1) ** b)
    m.put("winding", a["click"], 0.20, 5000)
    for k in range(5):
        at, n = a["names"] + 0.05 + k * V3["names"][1] / FPS / 5, int(0.62 * RATE)
        x = band(m.pick.normal(0, 1, (n, 2)), 2400, 8200) * (np.abs(drive3.hum(np.arange(n) / RATE, 95 + k, 16)) * np.sin(np.pi * np.arange(n) / n) ** 0.4)[:, None]
        m.lay(x * 0.085, at)
        m.put("metal0", at, 0.10, 5200, 0.5, None, 0.9 + 0.06 * k)
    m.put("ratchet", a["teeth"] + 0.2, 0.30, 5200)
    m.put("watch", a["teeth"], 0.20, 4200, shape=((0, 0), (0.3, 1), (6.3, 1), (6.9, 0), (99, 0)))
    m.noise(45, 150, (a["teeth"], 0), (a["train"], 0.10), (a["flight"] + 2.2, 0.18), (a["open_back"], 0.02), (a["open_back"] + 0.5, 0))
    m.put("rush", a["open_back"], 0.55, 4000, peak=True)
    # The car, opened: one deep tone, each part has its own small sound as we pass it.
    deep = sum(np.sin(2 * np.pi * 55 * h * T + h) * w for h, w in ((1, 1), (2, 0.35), (1.502, 0.25), (3, 0.12)))
    m.out += deep[:, None] * curve(T, (0, 0), (a["open_back"], 0), (a["open_along"], 0.055), (a["open_still"] + 1.5, 0.070), (a["open_close"] - 0.05, 0.02), (a["open_close"] + 2, 0), (LONG, 0))[:, None]
    for k, f in enumerate((9, 18, 26, 34, 42)):
        at = a["open_close"] + f / FPS
        for name, level, under in (("hit", 0.85, 700), (("metal0", "set0", "slam-heavy", "latch0", "slam-heavy")[k], 0.6, None), ("slam-heavy", 0.35 + 0.05 * k, 1500)):
            m.put(name, at, level, under, 0.5, None, 1.0 - 0.03 * k, True, 0.9)
    # Five lights, rain on glass. Then nothing, and the call.
    m.noise(2500, 9000, (a["lights"], 0), (a["lights"] + 0.3, 0.009), (a["lights"] + 115 / FPS, 0.009), (a["lights"] + 115 / FPS + 0.01, 0))
    for k, f in enumerate((16, 33, 49, 66, 82)):
        m.put("hit", a["lights"] + f / FPS, 0.85, 420, peak=True)
        m.put("latch1", a["lights"] + f / FPS, 0.5, None, 0.3 + 0.1 * k, None, 0.8, True)
    idle = (0.25, 1), (115 / FPS - 0.01, 1.3), (115 / FPS, 0)
    m.put("engine-start", a["lights"], 0.16, 420, 0.5, ((0, 0), *idle, (99, 0)))
    say = level_to(load(HERE.parent / "call.mp3"), 0.16)
    wide = say.copy()
    for late, much in ((0.083, 0.45), (0.121, 0.34), (0.31, 0.16)):
        n = int(late * RATE)
        wide[n:] += much * low(say, 3000)[:-n]
    m.lay(high(wide, 220) * 1.15, a["lights"] + 117 / FPS)
    engine(m)
    m.put("engine-roar", a["race_a"] + 0.02, 0.75, None, 0.5, ((0, 1), (1.6, 0.8), (2.6, 0), (99, 0)), 1.05)
    m.put("burst", a["race_a"], 0.55)
    m.put("cheer", a["race_a"], 0.22, 4200, shape=((0, 0), (0.2, 1), (2.0, 0.4), (4, 0), (99, 0)))
    for f in (9, 13, 16, 19, 22):  # the kerb: in the picture and in the ear on the same frame
        m.put("hit", a["race_c"] + f / FPS, 0.50, 260, 0.62, None, 1.3, True)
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
    for tone, level, late in ((1174.7, 0.34, 0.0), (1760.0, 0.16, 0.012), (587.3, 0.22, 0.0)):
        m.lay(room(bell(int(4.0 * RATE), tone, 1.6) * level, 2.0, 0.4), ting + late)
    m.put("hit", ting, 0.5, 500, peak=True)
    for k in range(5):
        m.put("tick-near", a["crest"] + (14 + 16.5 * k + 6) / FPS, 0.30, 3000, 0.3 + 0.1 * k)
    # The desk.
    m.noise(50, 420, (a["paper"] - 0.4, 0), (a["paper"] + 0.4, 0.012), (LONG - 0.9, 0.010), (LONG - 0.02, 0.003))
    n = round(2.0 * RATE)
    t = np.arange(n) / RATE
    m.lay(band(m.pick.normal(0, 1, (n, 2)), 900, 4200) * (np.abs(np.sin(2 * np.pi * 1.9 * t)) ** 0.5 * (0.6 + 0.4 * drive3.hum(t, 97, 9)) * curve(t, (0, 0.2), (0.15, 1), (1.4, 0.7), (1.9, 0)) * 0.060)[:, None], a["paper"])
    for at, level in ((0.3, 0.35), (1.4, 0.5), (2.16, 0.9), (2.66, 0.6)):  # a glove
        n = int(0.15 * RATE)
        m.lay(band(m.pick.normal(0, 1, (n, 2)), 350, 2300) * np.hanning(n)[:, None] * level * 0.05, a["hand"] + at)
    m.put("set0", a["hand"] + 52 / FPS, 0.28, 3000, 0.45, None, 0.8, True, 0.5)
    m.put("click", a["click_off"] + 12 / FPS, 0.5, 5200, 0.66, None, 1.15, True, 0.4)
    for k, loud in ((1, 0.85), (2, 0.70)):  # a heart, slower, and it is off
        m.put("heart", a["click_off"] + 12 / FPS + (1.05 * k + 0.12 * k * k) * BEAT, loud, 240)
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
