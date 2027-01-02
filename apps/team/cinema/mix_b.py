"""The sound of film B: no music. A heart becomes a tick, five hits close a car, an engine wakes.

What is heard when follows the cue list of Leon Lin's Escapement (tools/make_cues.py, MIT), on our own beat and
with recordings that may be passed on (recordings/CREDITS.md).

FILM=b python apps/team/cinema/mix_b.py <sounds> <out.wav>          (numpy, scipy, ffmpeg)
"""

import os
import sys
from pathlib import Path

os.environ["FILM"] = "b"
import numpy as np
from cut import BPM, FPS, MACHINE, spans
from mix import HERE, RATE, curve, endless, level_to, load, low
from scipy.io import wavfile

LONG = sum(MACHINE.values()) / FPS
BEAT = 60 / BPM
START = {shot: first / FPS for shot, (first, _) in spans().items()}


def main(sounds: Path, out: Path) -> None:
    n = round(LONG * RATE)
    t, mix, pick = np.arange(n) / RATE, np.zeros((n, 2)), np.random.default_rng(2)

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
        at -= np.abs(x).max(axis=1).argmax() / RATE if peak else 0
        a = round(at * RATE)
        skip, a = max(0, -a), max(0, a)
        x = x[skip : skip + max(0, n - a)]
        mix[a : a + len(x)] += x

    still, into, click, tick, heart, names, teeth, anchor, balance, flight, open_ = (
        START[k] for k in ("still", "into", "click", "tick", "heart", "names", "teeth", "anchor", "balance", "flight", "open"))  # fmt: skip
    close, lock, roar, leaf = START["close"], START["lock"], START["roar"], START["leaf"]
    # The heart beats once, all the water falls, and with its splash the lights go out.
    beat_shape = ((0, 1), (0.5, 1), (0.62, 0), (2.6, 0))
    put("heart", still + 5 / FPS, 0.85, 260, 0.5, beat_shape)
    pour = pick.uniform(0, 1, (60, 3))
    for a, b, c in pour:  # sixty small strikes on wet floor, from what lies highest last
        k = int((0.004 + 0.03 * b) * RATE)
        x = pick.normal(0, 1, k) * np.exp(-np.arange(k) / k * 6)
        x = np.stack([x * (1 - c), x * c], 1) * (0.02 + 0.05 * b)
        at = round((still + (14 + 11 * a**1.6) / FPS) * RATE)
        mix[at : at + k] += low(x, 1800 + 5200 * b)[: max(0, n - at)]
    put("latch1", still + 22 / FPS, 0.75, 2600, 0.5, None, 0.8)  # the main switch
    # Two more beats while we fall into the wheel. The next one is the cut: soft becomes metal.
    put("heart", click - 2 * BEAT, 0.6, 260, 0.5, beat_shape)
    put("heart", click - BEAT, 0.8, 260, 0.5, beat_shape)
    rush0 = endless(level_to(load(HERE / "rush.mp3"), 0.10), n)
    mix += low(rush0, 1500) * curve(t, (0, 0), (into, 0), (click - 0.03, 1.8), (click, 0), (LONG, 0))[:, None]
    put("click", click, 0.9)
    put("tick-near", click, 0.95, None, 0.5, None, 0.8)
    # The tick, twice in a beat, left and right in turn. The one at 8 frames into `tick` is the clearest.
    clear = tick + 8 / FPS
    for k in range(-3, int((names - clear) / (BEAT / 2)) + 1):
        at = clear + k * BEAT / 2
        if click + 0.1 < at < names - 0.05:
            put("tick-near", at, 0.95 if k == 0 else 0.26 + 0.04 * (k % 2), None, 0.5 if k == 0 else (0.36, 0.64)[k % 2], None, 1.0 if k % 2 else 1.06)
    # Five names: the tick, and after it steel that cuts gold, stroke by stroke.
    for k in range(5):
        at = names + k * BEAT
        put("tick-near", at, 0.7, None, 0.5, None, 0.92)
        put("tick-near", at + BEAT / 2, 0.2, None, 0.6, None, 1.06)
        for q in range(9):
            a, long = at + 0.03 + q * 0.058, int(pick.uniform(0.028, 0.05) * RATE)
            x = pick.normal(0, 1, long) * np.sin(np.pi * np.arange(long) / long) ** 0.7
            x *= 1 + 0.6 * np.sign(np.sin(np.arange(long) * 2 * np.pi * pick.uniform(170, 260) / RATE))  # it chatters
            x = np.stack([x * 0.45, x * 0.55], 1) * 0.035
            p = round(a * RATE)
            mix[p : p + long] += (low(x, 7500) - low(x, 1700))[: max(0, n - p)]
    for k in range(int((flight + 0.4 - teeth) / (BEAT / 2)) + 1):
        at = teeth + k * BEAT / 2
        if abs(at - anchor - 8 / FPS) > 0.1:
            put("tick-near", at, 0.3, None, (0.36, 0.64)[k % 2], None, (0.9, 0.96)[k % 2])
    # The anchor lets one tooth go: here it is as large as a door. Then the spring breathes, once out and once back.
    put("tick-near", anchor + 8 / FPS, 1.0, None, 0.6, None, 0.62)
    put("latch0", anchor + 8 / FPS, 0.34, 2400, 0.55, None, 1.3, True)
    for k in (0, 1):
        put("pass", balance + (0.17 + 0.37 * k), 0.20, 2200, (0.25, 0.75)[k], None, 1.9, True)
    plate = endless(level_to(load(sounds / "ember.mp3"), 0.05), n)
    mix += low(plate, 240) * curve(t, (0, 0.5), (still + 0.9, 0.6), (still + 1.0, 0.1), (click, 0.1), (click + 0.6, 1), (names, 0.6), (teeth, 0.8), (flight, 1.0), (open_ - 0.05, 1.7), (open_ + 0.1, 0.2), (close, 0.5), (LONG, 0.5))[:, None]
    watch = endless(level_to(load(HERE / "watch.mp3"), 0.05), n)
    mix += watch * curve(t, (0, 0), (click - 0.02, 0), (click + 0.1, 0.8), (names, 0.9), (names + 0.3, 0.25), (teeth, 0.9), (flight + 1.8, 0), (LONG, 0))[:, None]
    put("winding", heart + 0.7, 0.20, 5000, 0.62)
    put("ratchet", START["train"], 0.16, None, 0.35, ((0, 0), (0.1, 1), (1.0, 0.8), (1.5, 0), (3, 0)), 0.8)
    # The flight: air between wheels, faster and higher, until the last gear is our wheel. Then nothing.
    rush = endless(level_to(load(HERE / "rush.mp3"), 0.12), n)
    mix += rush * curve(t, (0, 0), (flight, 0.05), (flight + 1.9, 1.2), (open_ - 0.02, 2.2), (open_ + 0.02, 0), (LONG, 0))[:, None]
    shown = np.array([47 * (0.81 * i / 65 + 0.19 * (i / 65) ** 3) for i in range(66)])  # `slower` in works.py
    for k, f in enumerate((3, 9, 15, 20, 25, 29, 33, 37)):  # each gate goes past one ear
        put("pass", flight + float(np.interp(f, shown, np.arange(66))) / FPS, 0.16 + 0.02 * k, 5200, (0.12, 0.88)[k % 2], None, 1.5 + 0.06 * k, True)
    put("rise", open_ - 0.02 - 0.05, 0.32, None, 0.5, None, 1.0, True)
    put("hit", open_, 0.65)
    put("hoist", open_ + 0.3, 0.12, 2600)
    # The hits, each a little louder, each of another metal.
    names = ("slam-heavy", "door", "slam-long", "slam-smash", "slam-heavy")
    for k, name in enumerate(names):
        at = close + round((k + 1) * BEAT * FPS) / FPS
        put(name, at, 0.42 + 0.08 * k, (3200, 1800, None, None, None)[k], 0.5, None, (0.9, 0.85, 1.1, 1.0, 0.8)[k], True)
        put("hit", at, 0.22 + 0.05 * k, 220)
        put("pass", at - 0.02, 0.10, 6000, 0.3 + 0.1 * k, None, 1.8, True)
        if k != 1:
            put("sparks", at, 0.10 + 0.02 * k, None, (0.3, 0.5, 0.7, 0.35, 0.6)[k], ((0, 1), (0.25, 0.7), (0.5, 0), (2, 0)))
    put("ratchet", lock + 5 / FPS, 0.25, None, 0.5, ((0, 1), (0.3, 0.8), (0.36, 0), (3, 0)))
    put("click", lock + 9 / FPS, 0.4)
    put("latch1", lock + 13 / FPS, 0.95)  # the bolt of the door in film A
    # The engine: a cough, then all of it, and it is cut by nobody: it goes out over the water.
    put("engine-start", roar + 0.02, 0.34, 3000, 0.5, ((0, 1), (1.6, 0.6), (4, 0)))
    put("engine-revs", roar + 0.45, 0.75, None, 0.5, ((0, 0.6), (0.2, 1), (0.85, 1), (1.05, 0), (6, 0)))
    put("engine-roar", roar + 0.22, 1.25, None, 0.5, ((0, 0.8), (0.1, 1), (1.0, 1), (1.32, 0.35), (8, 0)))
    put("rush", roar + 15 / FPS, 0.5, 3000, 0.5, ((0, 0), (0.25, 1), (0.9, 0.5), (8, 0.3)))
    # The dark lets go: a deep breath, and thousands of thin sheets of gold.
    put("rush", leaf + 0.75, 0.34, 2400, 0.5, ((0, 0), (0.5, 1), (1.2, 0.6), (3, 0)), 0.8)
    for _ in range(420):
        when = leaf + 0.2 + 1.45 * pick.beta(1.6, 1.9)
        k = int(pick.uniform(0.006, 0.03) * RATE)
        x, ear = pick.normal(0, 1, k) * np.exp(-np.arange(k) / k * 5), pick.uniform(0.1, 0.9)
        x = np.stack([x * (1 - ear), x * ear], 1) * pick.uniform(0.004, 0.022)
        p = round(when * RATE)
        x = (low(x, 9000) - low(x, 3200))[: max(0, n - p)]
        mix[p : p + len(x)] += x
    mix = np.tanh(mix * 1.05) / np.tanh(1.05)
    mix *= 0.9 / np.abs(mix).max()
    mix[-RATE // 20 :] *= np.linspace(1, 0, RATE // 20)[:, None]
    wavfile.write(out, RATE, (mix * 32767).astype(np.int16))
    for (shot, a), b in zip(START.items(), [*list(START.values())[1:], LONG], strict=True):
        x = mix[round(a * RATE) : round(b * RATE)]
        print(f"{shot:8} {a:5.2f} s {20 * np.log10(np.sqrt((x**2).mean()) + 1e-9):6.1f} dB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
