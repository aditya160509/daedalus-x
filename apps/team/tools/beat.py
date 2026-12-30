"""The team's own track under the run: the team's remix without its drums, and drums of our own.

    uv run --no-project --with numpy --with scipy python beat.py <parts folder> <clean sounds> <out>

The parts folder holds other.wav, bass.wav and vocals.wav, split from the remix with Demucs. Its
drums.wav came from somebody else's record and is not used. The new drums are made here from sine
waves, noise and the CC0 door and metal recordings the site already has. They follow the groove of
the remix: when it hits and how hard, but nothing of how it was recorded.
"""

import subprocess
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt

PARTS, SOUNDS, OUT = map(Path, sys.argv[1:4])
RATE = 44100
BEAT = 60 / 87.4
BARS = 2
START = 1.03  # a first beat of the remix, seconds
N = round(BARS * 4 * BEAT * RATE)
rng = np.random.default_rng(5)


def load(path: Path) -> np.ndarray:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-"],  # noqa: S607
        capture_output=True,
        check=True,
    ).stdout
    return np.frombuffer(raw, "<f4").reshape(-1, 2).astype(float)


def band(x: np.ndarray, low: float | None, high: float | None) -> np.ndarray:
    if low:
        x = sosfiltfilt(butter(2, low, "high", fs=RATE, output="sos"), x, axis=0)
    if high:
        x = sosfiltfilt(butter(2, high, "low", fs=RATE, output="sos"), x, axis=0)
    return x


def tape(x: np.ndarray, drive: float) -> np.ndarray:
    """Pushed too hard into old tape, and a little uneven, as a real one is."""
    return (np.tanh(x * drive + 0.12) - np.tanh(0.12)) / np.tanh(drive)


def crush(x: np.ndarray, step: int, bits: int) -> np.ndarray:
    """An old sampler: few steps in time, few in height."""
    held = np.repeat(x[::step], step, axis=0)[: len(x)]
    return np.round(held * 2**bits) / 2**bits


def both(x: np.ndarray) -> np.ndarray:
    return np.c_[x, x]


def clean(name: str, seconds: float, speed: float) -> np.ndarray:
    """One of our recordings, slowed down so that it gets heavy."""
    x = load(SOUNDS / f"{name}.mp3")
    x = x / np.abs(x).max()
    loud = np.abs(x).max(1) > 0.08
    x = x[int(np.argmax(loud)) :]
    at = np.arange(0, min(len(x) - 1, seconds * RATE * speed), speed)
    x = np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)
    fade = min(len(x), 600)
    x[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return x


def kick() -> np.ndarray:
    t = np.arange(int(0.42 * RATE)) / RATE
    fall = 47 * t + 7.5 * (1 - np.exp(-t * 38))
    body = np.sin(2 * np.pi * fall) * np.exp(-t * 8.5)
    knock = band(rng.standard_normal(len(t)), 900, 3800) * np.exp(-t * 190) * 0.55
    x = both(tape(body * 1.1 + knock, 2.4))
    door = clean("close", 0.22, 0.62)
    x[: len(door)] += band(door, 70, 1500) * 0.5
    return x


def snare() -> np.ndarray:
    t = np.arange(int(0.36 * RATE)) / RATE
    skin = np.sin(2 * np.pi * (176 * t + 2.2 * (1 - np.exp(-t * 60)))) * np.exp(-t * 21)
    wires = band(rng.standard_normal((len(t), 2)), 1300, 7600) * np.exp(-t * 15)[:, None]
    x = both(skin * 0.75) + wires * 0.62
    for name, speed, level in (("latch0", 0.8, 0.75), ("metal0", 0.7, 0.28)):
        hit = clean(name, 0.26, speed)
        x[: len(hit)] += hit[: len(x)] * level
    return crush(tape(x, 2.0), 2, 9)


def hat(open_: float) -> np.ndarray:
    t = np.arange(int((0.05 + 0.2 * open_) * RATE)) / RATE
    x = (
        band(rng.standard_normal((len(t), 2)), 6200, 12500)
        * np.exp(-t * (75 - 58 * open_))[:, None]
    )
    tick = clean("tick", 0.05, 1.3)
    n = min(len(x), len(tick))
    x[:n] += band(tick[:n], 2500, None) * 0.35
    return crush(x, 2, 8) * 0.85


def groove() -> dict[str, list[tuple[float, float]]]:
    """When the team's remix hits, and how hard: only times and strengths, never its sound."""
    x = load(PARTS / "drums.wav").mean(1)
    hop = 128
    frame = np.lib.stride_tricks.sliding_window_view(np.pad(x, 512), 1024)[::hop] * np.hanning(1024)
    power = np.abs(np.fft.rfft(frame, axis=1))
    pitch = np.fft.rfftfreq(1024, 1 / RATE)
    bands = (("kick", 30, 120, 0.13), ("snare", 700, 3500, 0.2), ("hat", 6000, 14000, 0.09))
    found = {}
    for name, low, high, wait in bands:
        e = np.log1p(power[:, (pitch >= low) & (pitch < high)].sum(1))
        rise = np.maximum(0, e - np.roll(e, 4))
        hits: list[tuple[float, float]] = []
        for k in np.argsort(rise)[::-1]:
            t = k * hop / RATE - START
            strength = rise[k] / rise.max()
            if strength < 0.3:
                break
            if 0 <= t < N / RATE - 0.05 and all(abs(t - u) > wait for u, _ in hits):
                hits.append((t, float(strength)))
        found[name] = sorted(hits)
    return found


def tone(ours: np.ndarray, theirs: np.ndarray) -> np.ndarray:
    """Gives our drums the same balance of low and high, in broad strokes: a tone control."""
    f = np.fft.rfftfreq(len(ours), 1 / RATE)
    edges = np.geomspace(35, 15000, 15)
    middle = np.sqrt(edges[1:] * edges[:-1])

    def shape(x: np.ndarray) -> np.ndarray:
        p = np.abs(np.fft.rfft(x.mean(1), len(ours))) ** 2
        return np.array([p[(f >= a) & (f < b)].mean() for a, b in pairwise(edges)])

    gain = np.sqrt(shape(theirs) / (shape(ours) + 1e-9))
    gain = np.clip(gain / np.median(gain), 0.25, 4)
    curve = np.interp(np.log(np.maximum(f, 1)), np.log(middle), gain)
    return np.fft.irfft(np.fft.rfft(ours, axis=0) * curve[:, None], len(ours), axis=0)


drums = np.zeros((N, 2))
hits = groove()
for name, sound, loud in (("kick", kick(), 0.85), ("snare", snare(), 1.5), ("hat", hat(0.0), 0.6)):
    print(name, [(round(t / BEAT, 2), round(v, 1)) for t, v in hits[name]])
    for t, strength in hits[name]:
        at = int(t * RATE)
        np.add.at(drums, np.arange(at, at + len(sound)) % N, sound * loud * strength**0.8)

parts = {n: load(PARTS / f"{n}.wav") for n in ("other", "bass", "vocals")}
first, fade = int(START * RATE), int(0.02 * RATE)


def loop(x: np.ndarray) -> np.ndarray:
    """Exactly two bars, with the end melted into the start."""
    y = x[first : first + N].copy()
    ramp = np.linspace(0, 1, fade)[:, None]
    y[-fade:] = y[-fade:] * (1 - ramp) + x[first - fade : first] * ramp
    return y


music = loop(sum(parts.values()))
# The kick makes room for itself, so the low end hits instead of humming.
push = np.abs(band(drums.mean(1), None, 160))
push = band(push, None, 9)
room = 1 - 0.55 * np.clip(push / push.max(), 0, 1)
rms = lambda x: float(np.sqrt((x**2).mean()))  # noqa: E731
print("music", rms(music), "drums before", rms(drums))
first_drums = load(PARTS / "drums.wav")[first : first + N]
drums = tone(drums, first_drums)
# As far above the music as in the remix, and a little more.
drums *= rms(first_drums) / rms(drums) * 1.12
mix = tape((music * room[:, None] + drums) * 1.05, 1.9)
mix *= 0.26 / rms(mix)
mix = np.clip(mix, -0.97, 0.97)


def save(name: str, x: np.ndarray, times: int = 1) -> None:
    wavfile.write(OUT / f"{name}.wav", RATE, (np.tile(x, (times, 1)) * 32767).astype("<i2"))


OUT.mkdir(parents=True, exist_ok=True)
save("run", mix, 2)
save("drums-only", drums / np.abs(drums).max() * 0.9, 2)
print("loop seconds", N / RATE, "level", 20 * np.log10(rms(mix)))
