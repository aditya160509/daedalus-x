"""Out of the tunnel into the race: the light at its end bursts, cell by cell, and behind it is the road.

python apps/team/cinema/tear.py <folder with tunnel/ and race_k/> <folder for the joined pictures>

The lens of both shots stands at the same place over the halo. `LAP` pictures of both lie over each other. What opens is the
honeycomb: its cells break from the middle outwards, each with a bright edge; the halo and the car stay where they are. Before
it everything is drawn towards the light, after it everything streams away from it: one push, no pause.
"""

import sys
from pathlib import Path

import cut
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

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


def cells(high: int, wide: int, middle, size: float):
    """For each pixel: how far the middle of its cell is from the middle of the light, and how near the pixel is to its edge."""
    y, x = np.mgrid[0:high, 0:wide].astype(float)
    x, y = (x - middle[0]) / size, (y - middle[1]) / size
    best, second, where = np.full(x.shape, 9.0), np.full(x.shape, 9.0), np.zeros((*x.shape, 2))
    h = np.sqrt(3) / 2
    for off in (0, 1):
        row = 2 * np.round((y / h - off) / 2) + off
        col = np.round(x - 0.5 * off) + 0.5 * off
        for d in (-1, 0, 1):
            cx, cy = col + d, row * h
            far = np.hypot(x - cx, y - cy)
            new = far < best
            second = np.where(new, best, np.minimum(second, far))
            best = np.where(new, far, best)
            where[new] = np.stack([cx, cy], -1)[new]
    return np.hypot(where[..., 0], where[..., 1]) * size / wide, second - best, where


def joined(a: np.ndarray, b: np.ndarray, u: float, middle) -> np.ndarray:
    """Both as light. `u` runs from 0 to 1."""
    high, wide, _ = a.shape
    far, rim, where = cells(high, wide, middle, wide / 46)
    own = np.random.default_rng(3).random(4096)[(np.int64(where[..., 0] * 2 + 500) * 73 + np.int64(where[..., 1] * 3 + 500) * 151) % 4096]
    front = -0.05 + 0.80 * u**1.7
    opened = np.clip((front - far - 0.05 * own) / 0.035, 0, 1)
    opened = gaussian_filter(opened, wide / 1400)[..., None]
    edge = np.exp(-(((front - far - 0.05 * own - 0.01) / 0.030) ** 2)) * (0.35 + 0.65 * np.exp(-rim / 0.16))
    edge = gaussian_filter(edge, wide / 900) + 0.5 * gaussian_filter(edge, wide / 90)
    both = a * (1 - opened) + b * opened
    return both + edge[..., None] * np.array((1.9, 1.75, 1.55)) * (1 - 0.6 * u)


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
            b = drawn(b, middle, 0.15 * max(0.0, 1 - j / (LAP + 6)) ** 1.5)
        p = a if b is None else b if a is None else joined(a, b, (j + 0.5) / LAP, middle)
        p = np.where(p > 0.8, 0.8 + 0.2 * np.tanh((p - 0.8) / 0.2), p) ** (1 / 2.2)
        Image.fromarray(np.uint8(np.clip(p, 0, 1) * 255 + 0.5)).save(out / f"{n:04}.png")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:3]))
