"""The great transition: the same lens, the same car, and a wave of white air that carries the hall away and leaves the race.

python apps/team/cinema/wave.py <folder with rage/ and race_0/> <folder for the joined pictures>

`rage` picture 40 is `race_0` picture 0. The front runs over the car from nose to tail in a second; its edge is torn by noise
that moves with it, its crest is bright, and what it touches is drawn out along its way.
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d, zoom

FIRST, BEGIN, END = 40, 43, 67  # where the race picture 0 lies in `rage`; where the front enters and leaves
ALL = 100  # pictures of both together


def cloud(high: int, wide: int, cells: tuple, seed: int, move: float) -> np.ndarray:
    """Noise that runs to the right by `move` widths. Between -1 and 1, soft."""
    table = np.random.default_rng((5, seed)).standard_normal((cells[0] + 3, 4 * cells[1]))
    big = zoom(table, (high / cells[0], wide / cells[1]), order=3)
    off = int((3 * cells[1] * 0.33 - move * cells[1]) * wide / cells[1]) % (big.shape[1] - wide)
    out = big[:high, off : off + wide]
    return np.clip(out / 2.2, -1, 1)


def joined(a: np.ndarray, b: np.ndarray, f: int) -> np.ndarray:
    """Both pictures as light between 0 and 1, and the picture number in `rage`."""
    high, wide, _ = a.shape
    u = (f - BEGIN) / (END - BEGIN)
    u = -0.34 + 1.75 * (0.35 * u + 0.65 * u * u)  # it gathers speed
    x = np.linspace(0, 1, wide)[None]
    y = np.linspace(0, 1, high)[:, None]
    move = (f - BEGIN) * 0.055
    torn = 0.11 * cloud(high, wide, (5, 7), 1, move) + 0.055 * cloud(high, wide, (13, 9), 2, move * 1.5) + 0.022 * cloud(high, wide, (46, 14), 3, move * 2.1)
    front = u + torn + 0.10 * np.sin(np.pi * y) - 0.05  # nearer the car it is faster
    away = front - x  # above 0: the race
    share = np.clip(away / 0.10, 0, 1)
    share = (share * share * (3 - 2 * share))[..., None]
    near = np.exp(-((away / 0.17) ** 2))
    near = gaussian_filter(near, wide / 320)
    drawn = lambda p: gaussian_filter1d(p, wide / 26, axis=1)  # noqa: E731
    pull = np.clip(near * 1.1, 0, 1)[..., None]
    both = (a * (1 - pull) + drawn(a) * pull) * (1 - share) + (b * (1 - pull) + drawn(b) * pull) * share
    wisps = 0.62 + 0.38 * cloud(high, wide, (30, 5), 4, move * 1.8)
    white = np.clip(np.exp(-(((away - 0.01) / 0.085) ** 2)) * wisps + 0.35 * np.exp(-((np.maximum(0, away) / 0.30) ** 2)) * (away > 0) * wisps, 0, 1)
    # Vapour has no edge: it is drawn out along its way, thin in front and thick behind, and only its heart is white.
    fog = gaussian_filter1d(gaussian_filter(white, wide / 190), wide / 30, axis=1)
    white = (0.30 * gaussian_filter(white, wide / 260) + 0.95 * fog * (0.75 + 0.25 * cloud(high, wide, (70, 6), 6, move * 2.6))).clip(0, 1)[..., None] * np.array((1.0, 0.97, 0.93))
    return 1 - (1 - both) * (1 - white * 0.93)


def main(folder: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    read = lambda p: np.asarray(Image.open(p).convert("RGB"), float) / 255  # noqa: E731
    for f in range(ALL):
        a, b = folder / f"rage/{f:04}.png", folder / f"race_0/{f - FIRST:04}.png"
        if f < FIRST or not b.exists():
            if a.exists():
                Image.open(a).save(out / f"{f:04}.png")
            continue
        new = read(b)
        picture = joined(read(a), new, f) if a.exists() and f <= END + 10 else new
        Image.fromarray(np.uint8(np.clip(picture, 0, 1) * 255 + 0.5)).save(out / f"{f:04}.png")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:3]))
