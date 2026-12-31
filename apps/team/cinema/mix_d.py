"""The sound of the two clips for the page: a watch is wound, tighter and tighter, and let go. Five lamps, each one felt
in the stomach, a breath that is held, and out.

FILM=d python apps/team/cinema/mix_d.py <sounds> <out.wav>          (numpy, scipy, ffmpeg)
"""

import os
import sys
from pathlib import Path

os.environ["FILM"] = "d"
import numpy as np
from cut import BPM, EXTRA, FPS, spans
from mix import HERE, RATE, curve, endless, level_to, load, low
from scipy.io import wavfile

LONG, BEAT = sum(EXTRA.values()) / FPS, 60 / BPM


def main(sounds: Path, out: Path) -> None:
    n = round(LONG * RATE)
    t, mix = np.arange(n) / RATE, np.zeros((n, 2))
    lamps = spans()["lamps"][0] / FPS

    def put(name, at, level, cut=None, speed=1.0, shape=None, peak=False) -> None:
        file = HERE / f"{name}.mp3"
        x = load(file if file.exists() else sounds / f"{name}.mp3")
        if speed != 1.0:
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

    put("tick-near", 0.12, 0.5)
    at, step = 0.55, 0.34
    while at < 82 / FPS:  # the crown is turned: each click closer to the next
        put("tick-near", at, 0.16 + 0.10 * at / 3.4, None, 0.75 + 0.14 * at)
        at, step = at + step, max(0.075, step * 0.90)
    air = endless(level_to(load(HERE / "rush.mp3"), 0.10), n)
    mix += low(air, 1400) * curve(t, (0, 0), (1.0, 0.0), (82 / FPS, 1.0), (82 / FPS + 0.08, 0.05), (95 / FPS, 2.4), (96 / FPS, 0), (LONG, 0))[:, None]
    put("click", 88 / FPS, 0.9, None, 1.0, None, True)
    # The lamps.
    hush = endless(level_to(load(HERE / "stadium.mp3"), 0.05), n)
    mix += low(hush, 700) * curve(t, (0, 0), (lamps, 0.0), (lamps + 0.3, 1.0), (lamps + 74 / FPS, 0.5), (lamps + 96 / FPS, 0.05), (LONG, 0))[:, None]
    for k in range(5):
        at = lamps + 8 / FPS + k * BEAT
        put("hit", at, 0.62 + 0.06 * k, 420)
        put("latch1", at, 0.34, 2600, 0.8, None, True)
        put("set0", at, 0.28, 5000, 1.0 + 0.05 * k)
    put("heart", lamps + 88 / FPS, 0.55, 240, 1.0, ((0, 1), (0.5, 1), (0.62, 0), (3, 0)))
    mix = np.tanh(mix * 1.05) / np.tanh(1.05)
    mix *= 0.85 / np.abs(mix).max()
    wavfile.write(out, RATE, (mix * 32767).astype(np.int16))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
