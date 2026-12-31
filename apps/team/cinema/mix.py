"""The sound of the entrance: the song is far away, comes closer, holds its breath, and lands.

Everything is placed from the moment the crest lights up: there the first beat of the song falls.

uv run --no-project --with numpy --with scipy python apps/team/cinema/mix.py <sounds> <out.wav>
"""

import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from cut import BPM, END, FPS, STARTS, frame
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

RATE = 44100
FIRST = frame(STARTS["lines"])
LONG = (frame(END) - FIRST) / FPS


def moment(shot: str, part=0.0) -> float:
    """Seconds into the film at which a shot is `part` of the way through."""
    names = [*STARTS, "end"]
    marks = [frame(b) for b in (*STARTS.values(), END)]
    k = names.index(shot)
    return (marks[k] + part * (marks[k + 1] - marks[k] - 1) - FIRST) / FPS


def load(file: Path) -> np.ndarray:
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    ask = [ffmpeg, "-v", "error", "-i", str(file), "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-"]
    raw = subprocess.run(ask, capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<f4").reshape(-1, 2).astype(float)


def low(x: np.ndarray, cut: float) -> np.ndarray:
    return sosfilt(butter(2, cut, fs=RATE, output="sos"), x, axis=0)


def curve(t: np.ndarray, *points: tuple[float, float]) -> np.ndarray:
    """A level that passes through (second, value) and moves smoothly between them."""
    at, value = zip(*points, strict=True)
    k = np.clip(np.searchsorted(at, t, "right") - 1, 0, len(at) - 2)
    a, v = np.array(at), np.array(value)
    u = np.clip((t - a[k]) / (a[k + 1] - a[k]), 0, 1)
    return v[k] + (v[k + 1] - v[k]) * u * u * (3 - 2 * u)


def main(sounds: Path, out: Path) -> None:
    n = round(LONG * RATE)
    t = np.arange(n) / RATE
    door, drop = moment("door"), moment("crest", 0.5)
    mix = np.zeros((n, 2))

    def put(name: str, at: float, level: float, cut: float | None = None) -> None:
        x = load(sounds / f"{name}.mp3") * level
        x = low(x, cut) if cut else x
        a = round(at * RATE)
        skip, a = max(0, -a), max(0, a)
        x = x[skip : skip + n - a]
        mix[a : a + len(x)] += x

    # The song, looped so that its first beat is the drop.
    whole, loop = load(sounds / "run.mp3"), 16 * 60 / BPM
    lead = max(0, len(whole) / RATE - loop) / 2
    one = whole[round(lead * RATE) : round((lead + loop) * RATE)]
    song = one[(np.arange(n) - round(drop * RATE)) % len(one)]
    # It is heard through walls that get thinner: one copy per wall, faded into each other.
    # A phone plays little below 500 Hz, so even the thickest wall lets something through.
    open_ = curve(t, (0, 0), (moment("wheel"), 1), (door, 2), (door + 0.9, 1), (drop - 0.2, 2.4))
    open_ = np.where(t >= drop, 3, open_)
    for k, cut in enumerate((650, 1500, 3800, None)):
        share = np.clip(1 - np.abs(open_ - k), 0, 1)[:, None]
        mix_level = curve(
            t,
            (0, 0.0),
            (1.6, 0.16),
            (moment("spine"), 0.26),
            (moment("above"), 0.46),
            (door - 0.45, 0.62),
            (door - 0.05, 0.0),
            (door + 0.55, 0.0),
            (door + 1.6, 0.3),
            (drop - 0.32, 0.5),
            (drop - 0.14, 0.0),
        )
        mix_level = np.where(t >= drop, 0.95, mix_level)[:, None]
        mix += (low(song, cut) if cut else song) * share * mix_level
    # Air: the room at first, then the hall behind the door.
    air = load(sounds / "air.mp3")
    air = air[np.arange(n) % len(air)]
    breath = (0, 0.3), (2, 0.5), (door - 0.4, 0.28), (door, 0.12), (door + 2.4, 0.95)
    mix += air * curve(t, *breath, (drop - 0.2, 1.1), (drop - 0.1, 0), (LONG, 0))[:, None]
    put("latch0", 0.12, 0.5)
    put("latch1", door, 0.9)
    put("roll", door + 0.1, 0.85, 4000)
    rise = len(load(sounds / "rise.mp3")) / RATE
    put("rise", drop - 0.14 - rise, 0.7)
    put("hit", drop, 0.9)

    mix = np.tanh(mix * 1.05) / np.tanh(1.05)
    mix *= 0.93 / np.abs(mix).max()
    mix[-RATE // 50 :] *= np.linspace(1, 0, RATE // 50)[:, None]
    wavfile.write(out, RATE, (mix * 32767).astype(np.int16))
    for a, b, what in (
        (0, moment("spine"), "lines"),
        (moment("above"), door - 0.5, "before the door"),
        (door + 0.0, door + 0.5, "door shut"),
        (drop - 0.13, drop - 0.01, "held breath"),
        (drop, LONG, "after the drop"),
    ):
        x = mix[round(a * RATE) : round(b * RATE)]
        print(f"{what:16} {20 * np.log10(np.sqrt((x**2).mean()) + 1e-9):6.1f} dB")
    print(f"door {door:.2f} s, drop {drop:.2f} s, long {LONG:.2f} s")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
