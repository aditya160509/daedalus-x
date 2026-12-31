"""The sound of the entrance: air under a feather, a heart, a pen that writes on stone, and the ground.

FILM=e python apps/team/cinema/mix_e.py <sounds> <out.wav>          (numpy, scipy, ffmpeg)
"""

import os
import sys
from pathlib import Path

os.environ["FILM"] = "e"
import numpy as np
from cut import BPM, ENTRANCE, FPS
from mix import HERE, RATE, band, curve, endless, level_to, load, low
from scipy.io import wavfile

LONG, BEAT = sum(ENTRANCE.values()) / FPS, 60 / BPM
FALL, WRITE, LET, TOUCH = (f / FPS for f in (54, 164, 178, 200))  # as in quill.py


def main(sounds: Path, out: Path) -> None:
    n = round(LONG * RATE)
    t, mix, pick = np.arange(n) / RATE, np.zeros((n, 2)), np.random.default_rng(8)

    def put(name, at, level, cut=None, speed=1.0, shape=None, peak=False) -> None:
        file = HERE / f"{name}.mp3"
        x = load(file if file.exists() else sounds / f"{name}.mp3")
        k = np.arange(0, len(x) - 1, speed)
        x = np.stack([np.interp(k, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)
        x = x / max(1e-9, np.abs(x).max()) * level
        x = low(x, cut) if cut else x
        if shape:
            x = x * curve(np.arange(len(x)) / RATE, *shape)[:, None]
        a = round((at - (np.abs(x).max(axis=1).argmax() / RATE if peak else 0)) * RATE)
        skip, a = max(0, -a), max(0, a)
        x = x[skip : skip + n - a]
        mix[a : a + len(x)] += x

    # It falls: a breath to the left, a breath to the right.
    air = band(pick.normal(0, 1, (n, 2)), 300, 2600)
    u = np.clip(t / FALL, 0, 1)
    swing = np.sin(8.2 * u + 0.4) * (1 - u)
    mix += air * (0.035 * np.abs(np.gradient(swing, 1 / RATE)) * (t < FALL))[:, None] * np.stack([0.5 - 0.5 * swing, 0.5 + 0.5 * swing], 1)
    for k in range(6):
        if 0.35 + 2 * k * BEAT < TOUCH - 0.5:
            put("heart", 0.35 + 2 * k * BEAT, 0.50, 240, 1.0, ((0, 1), (0.5, 1), (0.62, 0), (3, 0)))
    # It writes. The scratch follows the hand: as loud and as high as the point is fast.
    pen = np.load(Path(__file__).parent / "written.npz")["pen"]
    fast = np.linalg.norm(np.diff(pen * (4050, 825), axis=0), axis=1)
    fast = np.convolve(fast / np.percentile(fast, 95), np.ones(3) / 3, "same")
    at = np.clip((t - FALL) / (WRITE - FALL), 0, 1)
    loud = np.interp(at, np.linspace(0, 1, len(fast)), fast) * ((t > FALL) & (t < WRITE))
    grit = 0.55 + 0.45 * np.abs(low(pick.normal(0, 1, (n, 1)), 90) * 14).clip(0, 1)
    noise = pick.normal(0, 1, (n, 2))
    mix += (band(noise, 2200, 6500) * 0.050 + band(noise, 500, 1300) * 0.030) * (np.clip(loud, 0, 1.3) ** 0.7)[:, None] * grit
    for k in np.nonzero((fast[1:] > 0.45) & (fast[:-1] <= 0.45))[0]:  # each time it is set down
        put("tick-near", FALL + (k + 1) / len(fast) * (WRITE - FALL), 0.035, 4200, 1.7)
    # Something begins far below.
    deep = endless(level_to(load(sounds / "ember.mp3"), 0.07), n)
    mix += low(deep, 220) * curve(t, (0, 0), (FALL, 0.4), (WRITE, 1.0), (LET, 1.6), (TOUCH - 0.12, 2.4), (TOUCH - 0.05, 0), (LONG + 1, 0))[:, None]
    put("hit", TOUCH, 1.0)
    put("flash", TOUCH, 0.5)
    mix = np.tanh(mix * 1.05) / np.tanh(1.05)
    mix *= 0.9 / np.abs(mix).max()
    wavfile.write(out, RATE, (mix * 32767).astype(np.int16))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
