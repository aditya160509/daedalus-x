"""The sound of film C. A pin, gas, and an engine that rages until time stops: then it is gone at once. The wind alone,
feathers that lock with the tick of film B, the bell of the crest, our own `wings`, a quiet room, and a lamp that goes
out. In the dark the engine wakes again.

FILM=c python apps/team/cinema/mix_c.py <sounds> <out.wav>          (numpy, scipy, ffmpeg)
"""

import os
import sys
from pathlib import Path

os.environ["FILM"] = "c"
import numpy as np
from cut import BPM, FPS, RACE, spans
from mix import HERE, RATE, band, curve, endless, level_to, load, low
from scipy.io import wavfile

LONG, BEAT = sum(RACE.values()) / FPS, 60 / BPM
START = {shot: first / FPS for shot, (first, _) in spans().items()}


def bell(n: int, tone: float, long: float) -> np.ndarray:
    """A struck piece of gold: partials that do not fit together, and die one after the other."""
    t = np.arange(n) / RATE
    parts = ((1.0, 1.0), (2.76, 0.55), (5.40, 0.30), (8.93, 0.16), (0.5, 0.20))
    x = sum(a * np.sin(2 * np.pi * tone * k * t + k) * np.exp(-t * (1.3 + 0.9 * k) / long) for k, a in parts)
    ear = sum(a * np.sin(2 * np.pi * tone * k * 1.0013 * t + 2 * k) * np.exp(-t * (1.3 + 0.9 * k) / long) for k, a in parts)
    return np.stack([x, ear], 1) * np.clip(t / 0.0015, 0, 1)[:, None]


def main(sounds: Path, out: Path) -> None:
    n = round(LONG * RATE)
    t, mix, pick = np.arange(n) / RATE, np.zeros((n, 2)), np.random.default_rng(3)

    def lay(x, at) -> None:
        a = round(at * RATE)
        skip, a = max(0, -a), max(0, a)
        x = x[skip : skip + n - a]
        mix[a : a + len(x)] += x

    def put(name, at, level, cut=None, ear=0.5, shape=None, speed=1.0, peak=False) -> None:
        file = HERE / f"{name}.mp3"
        x = load(file if file.exists() else sounds / f"{name}.mp3")
        if speed != 1.0:
            k = np.arange(0, len(x) - 1, speed)
            x = np.stack([np.interp(k, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)
        x = x / max(1e-9, np.abs(x).max()) * level * np.array((2 - 2 * ear, 2 * ear)).clip(0, 1)
        x = low(x, cut) if cut else x
        if shape:
            x = x * curve(np.arange(len(x)) / RATE, *shape)[:, None]
        lay(x, at - (np.abs(x).max(axis=1).argmax() / RATE if peak else 0))

    gone, beside, over, wind, five, card, desk, near, off = (START[k] for k in ("gone", "beside", "over", "wind", "five", "card", "desk", "low", "off"))
    strike = BEAT
    # The pin: a thin tremble of steel, drawn back, then the blow, and all the gas at once.
    k = round((strike - 0.02) * RATE)
    shiver = pick.normal(0, 1, (k, 2)) * (0.6 + 0.4 * np.sin(np.arange(k) / RATE * 2 * np.pi * 23))[:, None]
    lay(band(shiver, 2600, 5200) * 0.03 * curve(np.arange(k) / RATE, (0, 0.2), (strike - 0.12, 1), (strike - 0.05, 0), (strike, 0))[:, None], 0)
    put("ratchet", strike - 0.21, 0.16, None, 0.6, ((0, 1), (0.1, 1), (0.14, 0), (3, 0)))
    put("click", strike - 0.01, 0.9, None, 0.5, None, 1.0, True)
    put("hit", strike, 0.8, 900)
    put("burst", strike, 1.0, None, 0.5, None, 0.8)
    gas = pick.normal(0, 1, (n, 2))
    hiss = band(gas, 900, 9000) * 0.20 + low(gas, 500) * 0.35
    mix += hiss * curve(t, (0, 0), (strike, 0), (strike + 0.03, 1), (gone + 0.3, 0.55), (beside, 0.16), (over, 0.12), (wind + 1.0, 0.08), (wind + 1.9, 0), (LONG, 0))[:, None]
    # The ride: wheels on the track, and each lamp goes past like a breath, closer and closer together.
    roll = endless(level_to(load(sounds / "roll.mp3"), 0.12), n)
    mix += roll * curve(t, (0, 0), (gone + 0.2, 0), (beside, 0.8), (over, 1.4), (wind, 0.9), (wind + 1.3, 1.0), (wind + 2.0, 0), (LONG, 0))[:, None]
    rush = endless(level_to(load(HERE / "rush.mp3"), 0.14), n)
    mix += rush * curve(t, (0, 0), (gone, 0.0), (gone + 0.5, 0.4), (beside, 0.8), (over - 0.05, 1.6), (over, 0.25), (over + 0.2, 0.5), (over + 0.35, 0.3), (wind, 0.6), (wind + 1.2, 1.3), (wind + 2.0, 0.05), (LONG, 0))[:, None]
    # The engine. It fires with the gas, climbs beside us, screams over us, and dies in the moment time stops.
    stop = wind + 1.85 * BEAT
    put("engine-roar", strike + 0.04, 0.95, None, 0.5, ((0, 0.9), (0.12, 1), (0.9, 0.8), (1.5, 0.35), (2.2, 0), (99, 0)))
    put("engine-revs", gone + 0.25, 0.62, None, 0.58, ((0, 0), (0.1, 1), (1.6, 0.9), (2.1, 0), (99, 0)), 1.06)
    climb = load(HERE / "engine-climb.mp3")
    climb = climb / np.abs(climb).max()
    k = np.clip(np.cumsum(np.interp(np.arange(round((over + 0.3 - beside) * RATE)) / RATE, (0, over - beside), (0.9, 1.5))), 0, len(climb) - 2)
    climb = np.stack([np.interp(k, np.arange(len(climb)), climb[:, c]) for c in (0, 1)], 1)  # higher and higher
    lay(climb * 0.80 * curve(np.arange(len(climb)) / RATE, (0, 0), (0.12, 1), (over - beside, 1.15), (over - beside + 0.25, 0.4), (99, 0.4))[:, None] * (0.8, 1.2), beside)
    put("engine-pass", over + 6 / FPS, 1.2, None, 0.5, None, 1.05, True)
    put("engine-gone", over + 8 / FPS, 0.6, None, 0.5, ((0, 1), (0.7, 0.6), (1.1, 0), (99, 0)))
    put("engine-near", wind + 0.75, 0.95, None, 0.45, ((0, 0.2), (0.25, 1), (stop - wind - 0.80, 1), (stop - wind - 0.70, 0), (99, 0)), 1.0)
    put("engine-roar", stop - 0.05, 0.30, 700, 0.5, ((0, 1), (0.25, 0.4), (0.8, 0), (99, 0)), 0.45)  # what is left of it sinks away
    put("pass", over + 6 / FPS, 1.0, None, 0.5, None, 1.15, True)  # over us
    put("hit", over + 6 / FPS, 0.4, 300)
    put("pass", wind + 1.05, 0.75, 7000, 0.45, None, 0.9, True)
    # Time almost stops. Everything is drawn out and sinks away. One beat of the heart.
    slow = wind + 2 * BEAT
    put("rush", slow, 0.55, 1300, 0.5, ((0, 0), (0.15, 1), (1.6, 0.3), (2.6, 0), (9, 0)), 0.42)
    put("heart", slow + BEAT, 0.8, 240, 0.5, ((0, 1), (0.5, 1), (0.62, 0), (2.6, 0)))
    # The wind that is left: it turns with us from one ear to both.
    air = endless(level_to(load(sounds / "air.mp3"), 0.10), n)
    swing, wings, last, ting = (wind + b * BEAT for b in (4, 7, 10, 12))
    mix += low(air, 2600) * curve(t, (0, 0), (slow + 0.4, 0), (swing, 0.7), (wings, 1.2), (last - 0.1, 1.5), (last + 0.25, 0.0), (LONG, 0))[:, None]
    # Our own `wings`, low at first; it holds its breath for the last feather.
    song = load(sounds / "wings.mp3")
    song = level_to(song, 0.13)
    lay(song * curve(np.arange(len(song)) / RATE, (0, 0), (0.8, 0.7), (last - swing - 0.2, 1.1), (last - swing + 0.15, 0.05), (ting - swing - 0.02, 0.0), (ting - swing + 0.05, 1.25), (card - swing + 0.1, 1.0), (desk - swing + 0.5, 0.32), (near - swing, 0.30), (near - swing + 1.4, 0.75), (off - swing + 0.25, 0.5), (off - swing + 0.36, 0), (99, 0))[:, None], swing)
    # Each feather locks: the tick of the watch.
    for side in (0, 1):
        for k in range(6):
            if (side, k) == (1, 2):
                continue
            at = wings + (2 + 5.0 * k + 2 * side + 17) / FPS
            put("tick-near", at, 0.22 + 0.03 * k, None, (0.75, 0.25)[side], None, 1.0 + 0.05 * k)
            m = int(0.16 * RATE)
            x = band(pick.normal(0, 1, (m, 2)), 1500, 7000) * np.sin(np.pi * np.arange(m) / m)[:, None] ** 2 * 0.05
            lay(x * ((0.4, 1.0) if side == 0 else (1.0, 0.4)), at - 0.12)
    # One is missing. It rocks down through nothing: a breath left, a breath right.
    for k, (at, ear) in enumerate(((0.22, 0.2), (0.58, 0.8), (0.9, 0.3), (1.12, 0.6))):
        m = int(0.42 * RATE)
        x = band(pick.normal(0, 1, (m, 2)), 700, 3800) * np.sin(np.pi * np.arange(m) / m)[:, None] ** 2 * (0.034 - 0.005 * k)
        lay(x * (1 - ear, ear), last + at - 0.2)
    put("tick-near", ting - 0.012, 0.8)
    for tone, level, late in ((1174.7, 0.34, 0.0), (1760.0, 0.16, 0.012), (587.3, 0.22, 0.0)):
        lay(bell(int(4.5 * RATE), tone, 1.7) * level, ting + late)
    put("hit", ting, 0.55, 500)
    # Five names, five smaller bells going up.
    for k, tone in enumerate((587.3, 659.3, 880.0, 987.8, 1174.7)):
        at = five + k * 0.75 * BEAT
        lay(bell(int(2.6 * RATE), tone, 1.0) * 0.12, at)
        put("tick-near", at, 0.2, None, 0.3)
    # The desk: a quiet room, leather, the car stands, and the hand goes.
    room = level_to(low(pick.normal(0, 1, (n, 2)), 420), 0.0045)
    mix += room * curve(t, (0, 0), (card, 0), (card + 0.5, 1), (LONG, 1))[:, None]
    put("rush", card + 0.42, 0.42, 3800, 0.5, ((0, 0), (0.12, 1), (0.6, 0.5), (1.3, 0), (99, 0)), 1.2, False)  # back from the card
    put("set0", card + 0.98, 0.16, 2600, 0.4, None, 0.8)
    # Low over the desk: air again, and far away, as a memory, the engine.
    put("rush", near, 0.40, 2600, 0.5, ((0, 0), (0.35, 1), (1.0, 0.7), (1.7, 0), (99, 0)), 0.85)
    put("engine-climb", near + 0.1, 0.10, 420, 0.5, ((0, 0), (0.7, 1), (1.5, 0), (99, 0)))
    # The lamp goes out. A heart. And then, very low, it dreams again.
    dark = off + round(BEAT * FPS / 2) / FPS
    put("click", dark, 0.42, 5200, 0.62, None, 1.15, True)
    for k in (1, 2):
        put("heart", dark + k * BEAT, 0.55 + 0.1 * k, 240, 0.5, ((0, 1), (0.5, 1), (0.62, 0), (2.6, 0)))
    wake = dark + 1.55 * BEAT
    put("engine-start", wake, 0.75, 520, 0.5, ((0, 0), (0.25, 0.8), (LONG - wake - 0.22, 1), (LONG - wake, 0), (99, 0)))
    for at, level in ((0.12, 0.5), (1.02, 0.6), (2.0, 1.0), (2.22, 0.8), (2.75, 0.4)):  # leather gives
        m = int(pick.uniform(0.09, 0.2) * RATE)
        x = band(pick.normal(0, 1, (m, 2)), 350, 2300) * (np.sin(np.pi * np.arange(m) / m) ** 1.5 * (1 + 0.8 * np.sin(np.arange(m) / RATE * 2 * np.pi * pick.uniform(55, 90))))[:, None]
        lay(x * 0.030 * level, desk + at)
    put("set0", desk + 1.27, 0.55, 5000, 0.45)
    put("set0", desk + 1.34, 0.30, 4000, 0.55, None, 1.2)
    mix = np.tanh(mix * 1.05) / np.tanh(1.05)
    mix *= 0.9 / np.abs(mix).max()
    mix[-RATE // 4 :] *= np.linspace(1, 0, RATE // 4)[:, None]
    wavfile.write(out, RATE, (mix * 32767).astype(np.int16))
    for (shot, a), b in zip(START.items(), [*list(START.values())[1:], LONG], strict=True):
        x = mix[round(a * RATE) : round(b * RATE)]
        print(f"{shot:8} {a:5.2f} s {20 * np.log10(np.sqrt((x**2).mean()) + 1e-9):6.1f} dB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
