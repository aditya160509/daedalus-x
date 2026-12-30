"""The sound of the launch film: our score and the recordings, laid out on the film's own clock.

uv run --no-project --with numpy python mix.py <score wavs> <recorded sounds> <out.wav>
"""

import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SCORE, SOUND, OUT = map(Path, sys.argv[1:4])
RATE, LONG = 44100, 37.0
N = int(LONG * RATE)
T = np.arange(N) / RATE
dry, wet = np.zeros((N, 2)), np.zeros((N, 2))


def load(path: Path) -> np.ndarray:
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(path),
        "-f",
        "f32le",
        "-ac",
        "2",
        "-ar",
        str(RATE),
        "-",
    ]
    raw = subprocess.run(command, capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<f4").reshape(-1, 2).astype(float)


def curve(*points: tuple[float, float]) -> np.ndarray:
    at, level = zip(*points, strict=True)
    return np.interp(T, at, level)[:, None]


def low(x: np.ndarray, cut: float) -> np.ndarray:
    f = np.fft.rfftfreq(len(x), 1 / RATE)[:, None]
    return np.fft.irfft(np.fft.rfft(x, axis=0) / (1 + (f / cut) ** 4) ** 0.5, len(x), axis=0)


def layer(path: Path, level: np.ndarray, cut: float = 0) -> None:
    x = load(path)
    if len(x) < 14 * RATE:  # a recording: overlap its ends so that the loop has no seam
        k = RATE // 4
        fade = np.linspace(0, 1, k)[:, None]
        x[:k] = x[:k] * fade**0.5 + x[-k:] * (1 - fade) ** 0.5
        x = x[:-k]
    x = np.resize(x, (N, 2)) * level
    dry[:] += low(x, cut) if cut else x


def once(
    path: Path, at: float, level: float, rate: float = 1, pan: float = 0, send: float = 0.35
) -> None:
    x = load(path)
    grid = np.arange(0, len(x) - 1, rate)
    x = np.c_[tuple(np.interp(grid, np.arange(len(x)), x[:, i]) for i in (0, 1))]
    i = int(at * RATE)
    x = x[: N - i] * level * np.array([1 - max(0, pan), 1 + min(0, pan)])
    dry[i : i + len(x)] += x
    wet[i : i + len(x)] += x * send


pad, pulse, spark = (SCORE / f"{n}.wav" for n in ("pad", "pulse", "spark"))
hit, rise, pass_by = (SCORE / f"{n}.wav" for n in ("hit", "rise", "pass"))


def rec(name: str) -> Path:
    return SOUND / f"{name}.mp3"


layer(
    pad,
    curve(
        (0, 0),
        (3, 0.7),
        (22.7, 0.8),
        (23.1, 0.12),
        (26, 0.12),
        (27.4, 0),
        (28.6, 0.6),
        (35, 0.8),
        (37, 0),
    ),
)
layer(
    pulse,
    curve(
        (7.99, 0),
        (8, 0.75),
        (18.4, 0.85),
        (18.5, 0),
        (18.99, 0),
        (19, 0.95),
        (22.95, 0.95),
        (23, 0),
        (37, 0),
    ),
)
layer(
    spark,
    curve(
        (12.9, 0),
        (13, 0.6),
        (18.4, 0.7),
        (18.6, 0.05),
        (19, 0.5),
        (22.9, 0.5),
        (23, 0),
        (28, 0),
        (28.8, 0.55),
        (35, 0.6),
        (36.8, 0),
    ),
)
layer(rec("cutter"), curve((8.9, 0), (9.1, 0.34), (12.2, 0.3), (12.6, 0), (37, 0)), 4200)
layer(
    rec("air"),
    curve(
        (18.9, 0),
        (19.4, 0.4),
        (22.6, 0.4),
        (23, 0),
        (25.99, 0),
        (26.1, 0.85),
        (26.9, 0.7),
        (27.15, 0),
        (37, 0),
    ),
)
layer(rec("roll"), curve((25.99, 0), (26.1, 0.5), (26.9, 0.35), (27.3, 0), (37, 0)))

for at, level, rate in (
    (0.5, 0.5, 0.7),
    (4, 0.7, 1),
    (6, 0.6, 1.12),
    (8, 0.8, 0.9),
    (13, 0.75, 1),
    (18.94, 1, 0.95),
    (26, 1.15, 0.85),
    (33.2, 0.9, 0.9),
):
    once(hit, at, level, rate)
names = ("latch0", "metal0", "latch1", "metal1", "set0")
for k in range(15):  # parts letting go of each other, thinning out as they drift
    at = 13.2 + 1.5 * (k / 15) ** 1.35
    once(
        rec(names[k % 5]),
        at,
        0.5 - 0.014 * k,
        0.8 + (k * 7 % 6) * 0.09,
        (k * 3 % 5) / 2.5 - 0.8,
        0.7,
    )
for k in range(9):  # and coming back, faster and faster
    once(
        rec(names[k % 4]),
        18.25 + 0.66 * (k / 9) ** 0.6,
        0.3 + 0.03 * k,
        1 + 0.04 * k,
        0.7 - k * 0.17,
        0.4,
    )
once(rec("close"), 18.92, 1.3)
once(rise, 22.75, 0.5, 1.02)
once(rec("latch1"), 25.1, 0.8, 0.8)
once(rec("burst"), 25.98, 1.6)
once(pass_by, 26.0, 1.0)
for name, at, level, rate, pan in (
    ("set0", 30.24, 0.7, 1, -0.1),
    ("metal1", 30.5, 0.4, 0.7, 0.1),
    ("coin", 30.72, 1, 1, 0.5),
):
    once(rec(name), at, level, rate, pan, 0.6)
once(rise, 30.3, 0.2, 1.05)

rng = np.random.default_rng(4)
n = 2 * RATE
room = low(rng.standard_normal((n, 2)) * (10 ** (-3 * np.arange(n) / n))[:, None], 5200)
room /= np.sqrt((room**2).sum(0))
size = N + n
wet = np.fft.irfft(np.fft.rfft(wet, size, axis=0) * np.fft.rfft(room, size, axis=0), size, axis=0)[
    :N
]
x = (dry + wet) * curve((0, 0), (0.05, 1), (36, 1), (37, 0))
x = np.tanh(x / np.abs(x).max() * 2.1) * 0.89
with wave.open(str(OUT), "wb") as f:
    f.setnchannels(2)
    f.setsampwidth(2)
    f.setframerate(RATE)
    f.writeframes((x * 32767).astype("<i2").tobytes())
