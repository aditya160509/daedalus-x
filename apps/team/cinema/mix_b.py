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
        x = x[skip : skip + n - a]
        mix[a : a + len(x)] += x

    teeth, tick, heart, flight, open_ = (START[k] for k in ("teeth", "tick", "heart", "flight", "open"))
    close, lock, roar = START["close"], START["lock"], START["roar"]
    # The heart: at 0, one beat, and the third one is the cut: soft becomes metal.
    beat_shape = ((0, 1), (0.5, 1), (0.62, 0), (2.6, 0))
    put("heart", 0.0, 0.55, 260, 0.5, beat_shape)
    put("heart", teeth - 0.34, 0.7, 260, 0.5, beat_shape)
    # The tick, twice in a beat, left and right in turn. The one at 8 frames into `tick` is the clearest.
    clear = tick + 8 / FPS
    k0 = -int((clear - teeth) / (BEAT / 2))
    for k in range(k0, int((flight + 0.4 - clear) / (BEAT / 2)) + 1):
        at = clear + k * BEAT / 2
        if at >= teeth - 0.02:
            put("tick-near", at, 0.95 if k == 0 else 0.26 + 0.04 * (k % 2), None, 0.5 if k == 0 else (0.36, 0.64)[k % 2], None, 1.0 if k % 2 else 1.06)
    put("tick-near", teeth, 0.8, None, 0.5, None, 0.8)
    plate = endless(level_to(load(sounds / "ember.mp3"), 0.05), n)
    mix += low(plate, 240) * curve(t, (0, 0), (teeth, 0.0), (teeth + 1.0, 1), (flight, 1.0), (open_ - 0.05, 1.7), (open_ + 0.1, 0.2), (close, 0.5), (LONG, 0.5))[:, None]
    watch = endless(level_to(load(HERE / "watch.mp3"), 0.05), n)
    mix += watch * curve(t, (0, 0), (heart - 0.1, 0), (heart + 0.3, 1), (flight, 0.9), (flight + 1.2, 0), (LONG, 0))[:, None]
    put("winding", heart + 1.05, 0.20, 5000, 0.62)
    put("ratchet", START["train"], 0.20, None, 0.35, ((0, 1), (0.7, 0.8), (1.0, 0), (3, 0)))
    # The flight: air between wheels, faster and higher, until the last gear is our wheel. Then nothing.
    rush = endless(level_to(load(HERE / "rush.mp3"), 0.12), n)
    mix += rush * curve(t, (0, 0), (flight, 0.05), (flight + 1.5, 1.4), (open_ - 0.02, 2.2), (open_ + 0.02, 0), (LONG, 0))[:, None]
    for k, f in enumerate((9, 17, 23, 28, 33, 37, 41, 45)):  # each gate goes past one ear
        put("pass", flight + f / FPS, 0.16 + 0.02 * k, 5200, (0.12, 0.88)[k % 2], None, 1.5 + 0.06 * k, True)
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
    put("click", lock + 4 / FPS, 0.5)
    put("latch1", lock + 7 / FPS, 0.95)  # the bolt of the door in film A
    # The engine: a cough, then all of it, and it is cut by nobody: it goes out over the water.
    put("engine-start", roar + 0.02, 0.34, 3000, 0.5, ((0, 1), (1.6, 0.6), (4, 0)))
    put("engine-revs", roar + 0.45, 0.75, None, 0.5, ((0, 0.6), (0.2, 1), (0.85, 1), (1.05, 0), (6, 0)))
    put("engine-roar", roar + 0.22, 1.25, None, 0.5, ((0, 0.8), (0.1, 1), (1.0, 1), (1.32, 0.35), (8, 0)))
    put("rush", roar + 15 / FPS, 0.5, 3000, 0.5, ((0, 0), (0.25, 1), (0.9, 0.5), (8, 0.3)))
    mix = np.tanh(mix * 1.05) / np.tanh(1.05)
    mix *= 0.9 / np.abs(mix).max()
    mix[-RATE // 20 :] *= np.linspace(1, 0, RATE // 20)[:, None]
    wavfile.write(out, RATE, (mix * 32767).astype(np.int16))
    for (shot, a), b in zip(START.items(), [*list(START.values())[1:], LONG], strict=True):
        x = mix[round(a * RATE) : round(b * RATE)]
        print(f"{shot:8} {a:5.2f} s {20 * np.log10(np.sqrt((x**2).mean()) + 1e-9):6.1f} dB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
