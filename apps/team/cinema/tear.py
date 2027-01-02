"""Out of the tunnel into the race, as it is when one drives out of a tunnel: the opening rushes at us, for a moment one is
blind, and then the eye closes and there is the evening, the rain and the car before us.

python apps/team/cinema/tear.py <folder with tunnel/ and race_k/> <folder for the joined pictures>

The lens of both shots stands at the same place over the halo. `LAP` pictures of both lie over each other, and the change from one
to the other happens where nothing can be seen. What was drawn towards the light streams away from it: one push, no pause.
"""

import sys
from pathlib import Path

import cut
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

LAP = 12  # pictures in which both are there
PULL = 16  # so many pictures before it begins, the hall is drawn in


def light(p: np.ndarray) -> np.ndarray:
    return np.clip(p, 0, 1) ** 2.2


def drawn(p: np.ndarray, middle, much: float, steps=14) -> np.ndarray:
    """Blur along the rays out of `middle`: 0 is none, 0.2 a fifth of the way."""
    if much < 0.004:
        return p
    high, wide, _ = p.shape
    y, x = np.mgrid[0:high, 0:wide].astype(float)
    out = np.zeros_like(p)
    for k in range(steps):
        z = 1 - much * k / (steps - 1)
        at = (middle[1] + (y - middle[1]) * z, middle[0] + (x - middle[0]) * z)
        for c in range(3):
            out[..., c] += map_coordinates(p[..., c], at, order=1, mode="nearest")
    return out / steps


def blinded(k: float) -> float:
    """How far the eye is over its measure, in stops, `k` pictures after the lens came out: wide open from the hall, then it closes."""
    return 3.7 * np.exp(-max(0.0, k) / 4.2)


def glare(high: int, wide: int, middle, size: float) -> np.ndarray:
    """The opening as the eye sees it: a core, and light that runs over its edge into the whole eye."""
    y, x = np.mgrid[0:high, 0:wide].astype(float)
    far = np.hypot((x - middle[0]) / wide, (y - middle[1]) / wide * 1.35)
    return np.clip((size - far) / (0.10 + 0.25 * size), 0, 1) ** 1.5 + 0.55 * size * np.exp(-far / (0.10 + 0.55 * size))


def joined(a: np.ndarray, b: np.ndarray, u: float, middle) -> np.ndarray:
    """Both as light. `u` runs from 0 to 1. The opening comes at us and is larger than the eye; what is behind it is there before one sees it."""
    high, wide, _ = a.shape
    grow = 0.06 * np.exp(3.1 * min(1.0, u / 0.52))
    out = glare(high, wide, middle, grow)[..., None]
    warm = np.array((1.00, 0.95, 0.88))
    here = a * (1 + 3.0 * u) * (1 - np.clip(out, 0, 1)) + out * warm * (1.3 + 3.2 * min(1.0, u / 0.5))
    there = seen(b, (u - 0.5) * LAP)
    w = np.clip((u - 0.40) / 0.16, 0, 1)
    return here * (1 - w) + there * w


def seen(b: np.ndarray, k: float) -> np.ndarray:
    """The race through an eye that is still used to the hall: too bright, without colour, with a veil that falls off."""
    over = blinded(k)
    veil = 0.55 * (2 ** (0.55 * over) - 1)
    grey = b.mean(-1, keepdims=True)
    pale = np.clip(over / 3.7, 0, 1) * 0.5
    return (b * (1 - pale) + grey * pale) * 2**over + veil * np.array((0.95, 0.96, 1.0))


def main(folder: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    first, last = cut.V3["tunnel"][1], cut.V3["race_k"][1]
    read = lambda s, k: light(np.asarray(Image.open(folder / s / f"{k:04}.png").convert("RGB"), float) / 255)  # noqa: E731
    for n in range(first - LAP - PULL, first - LAP + last):
        k, j = n, n - (first - LAP)
        have_a, have_b = k < first and (folder / f"tunnel/{k:04}.png").exists(), j >= 0 and (folder / f"race_k/{j:04}.png").exists()
        if not (have_a or have_b):
            continue
        a = read("tunnel", k) if have_a else None
        b = read("race_k", j) if have_b else None
        high, wide, _ = (a if a is not None else b).shape
        middle = (wide * 0.5, high * 0.475)
        if a is not None:
            pull = np.clip((n - (first - LAP - PULL)) / (PULL + LAP), 0, 1)
            a = drawn(a, middle, 0.16 * pull**2.2) * (1 + 1.6 * pull**3)
        if b is not None:
            b = drawn(b, middle, 0.17 * max(0.0, 1 - j / (LAP + 10)) ** 1.5)  # the threads of air are the threads of rain now
        p = a if b is None else seen(b, j + 0.5 - 0.5 * LAP) if a is None else joined(a, b, (j + 0.5) / LAP, middle)
        p = np.where(p > 0.8, 0.8 + 0.2 * np.tanh((p - 0.8) / 0.2), p) ** (1 / 2.2)
        Image.fromarray(np.uint8(np.clip(p, 0, 1) * 255 + 0.5)).save(out / f"{n:04}.png")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:3]))
