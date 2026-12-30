"""The music of the site and the film, written in code: 120 beats a minute, so half a second a beat.

uv run --no-project --with numpy python score.py <out folder>
"""

import sys
import wave
from pathlib import Path

import numpy as np

OUT = Path(sys.argv[1])
RATE, BEAT = 44100, 0.5
BARS = 8  # each loop is sixteen seconds
N = int(BARS * 4 * BEAT * RATE)
T = np.arange(N) / RATE
# D minor, two bars a chord: Dm9, Bbmaj7, Gm9, A sus
CHORDS = [(38, 53, 57, 60, 64), (34, 53, 57, 58, 62), (31, 50, 55, 58, 65), (33, 50, 57, 62, 64)]


def hz(note: float) -> float:
    return 440 * 2 ** ((note - 69) / 12)


def low(x: np.ndarray, cut: float) -> np.ndarray:
    """A gentle low-pass that wraps round, so a loop stays a loop."""
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    return np.fft.irfft(np.fft.rfft(x, axis=0).T * 1 / (1 + (f / cut) ** 4) ** 0.5, len(x)).T


def room(x: np.ndarray, seconds: float, wet: float, seed: int = 1) -> np.ndarray:
    """Reverberation from decaying noise, wrapped round as well."""
    rng = np.random.default_rng(seed)
    n = min(len(x), int(seconds * 1.6 * RATE))
    t = np.arange(n) / RATE
    tail = rng.standard_normal((n, 2)) * (10 ** (-3 * t / seconds))[:, None]
    tail = low(tail, 4200)
    tail /= np.sqrt((tail**2).sum(0))
    full = np.fft.rfft(x, axis=0) * np.fft.rfft(tail, len(x), axis=0)
    return x + wet * np.fft.irfft(full, len(x), axis=0)


def stereo(x: np.ndarray, pan: float = 0) -> np.ndarray:
    a = (pan + 1) * np.pi / 4
    return np.c_[x * np.cos(a), x * np.sin(a)]


def put(track: np.ndarray, sound: np.ndarray, at: float) -> None:
    i = np.arange(int(at * RATE), int(at * RATE) + len(sound)) % len(track)
    np.add.at(track, i, sound)


def pad() -> np.ndarray:
    out = np.zeros((N, 2))
    two = N // 4
    fade = int(1.2 * RATE)
    for c, chord in enumerate(CHORDS):
        n = two + fade
        t = np.arange(n) / RATE
        shape = np.minimum(1, t / 1.2) * np.minimum(1, (n / RATE - t) / 1.2)
        for k, note in enumerate(chord):
            for detune, pan in ((-0.06, -0.7), (0.05, 0.7), (0.0, 0.0)):
                phase = 2 * np.pi * hz(note + detune) * t
                voice = sum(np.sin(phase * h + k) / h**1.7 for h in range(1, 7 if k else 4))
                put(out, stereo(voice * shape * (0.5 if k == 0 else 0.2), pan), c * two / RATE)
    swell = 0.8 + 0.2 * np.sin(2 * np.pi * T / 8)
    return room(low(out * swell[:, None], 1500), 3.4, 0.9)


def pulse() -> np.ndarray:
    out = np.zeros((N, 2))
    rng = np.random.default_rng(2)
    n = int(0.42 * RATE)
    t = np.arange(n) / RATE
    kick = np.sin(2 * np.pi * (44 * t + 9 * (1 - np.exp(-t * 34)))) * np.exp(-t * 8.5)
    tick = low(rng.standard_normal(n), 12000) * np.exp(-t * 130) * 0.16
    for step in range(BARS * 8):
        at = step * BEAT / 2
        chord = CHORDS[step // 16]
        if step % 2 == 0:
            put(out, stereo(kick * 0.9), at)
        else:
            put(out, stereo(tick, 0.3), at)
        note = chord[0] + (12 if step % 4 == 3 else 0)
        phase = 2 * np.pi * hz(note) * t
        bass = sum(np.sin(phase * h) / h for h in range(1, 9)) * np.exp(-t * 7) * 0.26
        put(out, stereo(low(bass, 480)), at)
    return room(out, 0.7, 0.12, 3)


def spark() -> np.ndarray:
    out = np.zeros((N, 2))
    n = int(1.1 * RATE)
    t = np.arange(n) / RATE
    pattern = (1, 3, 2, 4, 3, 1, 4, 2)
    for step in range(BARS * 8):
        chord = CHORDS[step // 16]
        f = hz(chord[pattern[step % 8]] + 24)
        tone = np.sin(2 * np.pi * f * t + 1.6 * np.exp(-t * 9) * np.sin(4 * np.pi * f * t))
        put(out, stereo(tone * np.exp(-t * 6.5) * 0.24, np.sin(step * 1.9) * 0.8), step * BEAT / 2)
    echo = np.roll(out, int(0.375 * RATE), 0) * 0.42 + np.roll(out, int(0.75 * RATE), 0) * 0.2
    return room(low(out + echo[:, ::-1], 5200), 2.6, 0.6, 5)


def hit() -> np.ndarray:
    n = int(3.6 * RATE)
    t = np.arange(n) / RATE
    rng = np.random.default_rng(7)
    boom = np.sin(2 * np.pi * (36 * t + 16 * (1 - np.exp(-t * 9)))) * np.exp(-t * 1.9)
    crack = low(rng.standard_normal(n), 2600) * np.exp(-t * 26) * 0.6
    x = np.pad(stereo(np.tanh(1.6 * (boom + crack))), ((0, RATE), (0, 0)))
    return room(x, 2.8, 0.45, 8)


def rise(seconds: float = 3.0) -> np.ndarray:
    n = int(seconds * RATE)
    t = np.arange(n) / RATE / seconds
    rng = np.random.default_rng(9)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    for k in range(12):
        near = np.exp(-(((t * 12) - k) ** 2))
        out += low(noise, 300 * 1.38**k) * near * 0.6
    phase = 2 * np.pi * np.cumsum(70 * 2 ** (t * 2.6)) / RATE
    return stereo((out + 0.3 * np.sin(phase)) * t**2.2)


def pass_by() -> np.ndarray:
    """A car at 23 metres a second going past, two metres away. The pitch falls as it leaves."""
    n = int(2.4 * RATE)
    t = np.arange(n) / RATE - 0.9
    far = np.hypot(23.4 * t, 2.0)
    toward = -(23.4**2) * t / far
    speed = 1 / (1 - toward / 343)
    phase = 2 * np.pi * np.cumsum(210 * speed) / RATE
    rng = np.random.default_rng(11)
    whine = sum(np.sin(phase * h) / h for h in (1, 2, 3, 5))
    body = low(rng.standard_normal(n), 1800) * 1.6 + 0.35 * whine
    level = (2 / far) ** 1.25
    x = np.c_[
        body * level * (0.62 - 0.38 * np.tanh(t * 5)), body * level * (0.62 + 0.38 * np.tanh(t * 5))
    ]
    return x * np.minimum(1, np.arange(n) / 2000)[:, None]


def save(name: str, x: np.ndarray, level: float) -> None:
    x = x / np.sqrt((x**2).mean()) * 10 ** (level / 20)
    x = np.tanh(x * 1.05) * 0.94
    with wave.open(str(OUT / f"{name}.wav"), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((x * 32767).astype("<i2").tobytes())
    print(name, round(len(x) / RATE, 2), "s, peak", round(float(np.abs(x).max()), 2))


OUT.mkdir(parents=True, exist_ok=True)
save("pad", pad(), -20)
save("pulse", pulse(), -17)
save("spark", spark(), -22)
save("hit", hit(), -16)
save("rise", rise(), -18)
save("pass", pass_by(), -16)


# ---- the theme of the film: one note at the start, whole only when the wings are ----
def bowed(note: float, seconds: float, soft: float = 0.35, bright: float = 1.6) -> np.ndarray:
    """A small string section: seven players, none quite in tune, each with a slow hand."""
    n = int((seconds + 0.9) * RATE)
    t = np.arange(n) / RATE
    shape = np.minimum(1, t / soft) * np.minimum(1, np.maximum(0, (seconds + 0.9 - t) / 0.9)) ** 1.5
    rng = np.random.default_rng(int(note * 10))
    out = np.zeros((n, 2))
    for k in range(7):
        wander = (
            0.05 * np.sin(2 * np.pi * (4.7 + 0.3 * k) * t + rng.random() * 6) * np.minimum(1, t)
        )
        phase = 2 * np.pi * np.cumsum(hz(note + rng.normal(0, 0.05) + wander)) / RATE
        voice = sum(np.sin(phase * h + rng.random() * 6) / h**bright for h in range(1, 11))
        out += stereo(voice * shape, (k - 3) / 4)
    return out * 0.12


def ember() -> np.ndarray:
    """The first scene: a single low D, breathing."""
    swell = 0.72 + 0.28 * np.sin(2 * np.pi * T / 8 - 1.2)
    phase = 2 * np.pi * T
    # Whole numbers of turns in sixteen seconds, so the loop has no seam.
    deep = sum(np.sin(phase * round(hz(26) * h * 16) / 16 + h) / h**1.5 for h in (1, 2, 3, 4, 6))
    shiver = np.sin(phase * round(hz(62) * 16) / 16) * (0.5 + 0.5 * np.sin(phase / 16 * 3)) * 0.12
    return room(low(np.c_[deep * swell + shiver, deep * swell - shiver], 700), 3.0, 0.5, 12)


def chase() -> np.ndarray:
    """The run: strings in sixteenths that climb a step with every chord."""
    out = np.zeros((N, 2))
    steps = BARS * 16
    for i in range(steps):
        chord = CHORDS[i // (steps // 4)]
        note = (chord[1], chord[2], chord[3], chord[2])[i % 4] + (12 if i % 8 > 3 else 0)
        accent = 1.25 if i % 4 == 0 else 0.75 + 0.1 * (i % 3)
        put(out, bowed(note, 0.07, 0.012, 1.25)[: int(0.34 * RATE)] * accent, i * BEAT / 4)
    return room(low(out, 5200), 1.1, 0.25, 14)


def wings() -> np.ndarray:
    """The end: the note from the start becomes a melody, over all four chords, turned to major."""
    out = np.zeros((N, 2))
    chords = [
        (38, 50, 57, 62, 66),
        (43, 50, 59, 62, 67),
        (35, 54, 59, 62, 66),
        (33, 52, 57, 61, 64),
    ]
    for c, chord in enumerate(chords):
        for k, note in enumerate(chord):
            put(out, bowed(note, 3.9, 0.7) * (1.5 if k == 0 else 0.8), c * 4)
    tune = [(74, 0, 3), (76, 3, 1), (78, 4, 3), (74, 7, 1), (81, 8, 3), (78, 11, 1), (76, 12, 4)]
    for note, at, long in tune:
        put(out, bowed(note, long, 0.25) * 1.5, at)
        put(out, bowed(note - 12, long, 0.3) * 0.9, at)
    return room(low(out, 6500), 3.6, 0.8, 16)


save("ember", ember(), -21)
save("chase", chase(), -19)
save("wings", wings(), -17)
