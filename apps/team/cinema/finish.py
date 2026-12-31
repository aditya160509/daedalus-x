"""What lens and film stock would have done: a little glow, a red edge, colour fringes, grain.

Nothing is softened. The frame number seeds the grain, so a frame always comes out the same.

python apps/team/cinema/finish.py <out folder> <picture> ...
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

BLOOM, HALATION, FRINGE, GRAIN = 0.07, 0.05, 0.0007, 0.05


def finish(rgb: np.ndarray, frame: int) -> np.ndarray:
    """`rgb` from 0 to 1 as it is shown; glow is added in linear light, grain on the picture."""
    high, wide, _ = rgb.shape
    light = rgb**2.2
    hot = light * np.clip((light.max(axis=2, keepdims=True) - 0.45) / 0.4, 0, 1)
    glow = sum(
        gaussian_filter(hot, (wide * s, wide * s, 0)) * w for s, w in ((0.004, 0.6), (0.02, 0.4))
    )
    red = gaussian_filter(hot.mean(axis=2), wide * 0.0022)
    light = light + BLOOM * glow + HALATION * red[..., None] * (1.0, 0.22, 0.06)
    # Red is drawn a hair larger than blue, more towards the corners.
    y, x = np.mgrid[0:high, 0:wide].astype(float)
    dy, dx = y - high / 2, x - wide / 2
    far = (dx**2 + dy**2) / (wide / 2) ** 2
    for channel, way in ((0, -1), (2, 1)):
        k = way * FRINGE * far
        light[..., channel] = map_coordinates(
            light[..., channel], (y + dy * k, x + dx * k), order=1, mode="nearest"
        )
    shown = np.clip(light, 0, 1) ** (1 / 2.2)
    # Silver clumps: about one and a half pixels at full HD, strongest in the middle greys.
    noise = np.random.default_rng(frame).standard_normal((high, wide, 3))
    noise = 0.75 * noise.mean(axis=2, keepdims=True) * 3**0.5 + 0.25 * noise
    size = 0.45 * wide / 1920
    noise = gaussian_filter(noise, (size, size, 0))
    noise /= noise.std()
    tone = shown @ np.array((0.2126, 0.7152, 0.0722))
    return np.clip(shown + GRAIN * (tone * (1.15 - tone) + 0.012)[..., None] * noise, 0, 1)


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for file in map(Path, sys.argv[2:]):
        picture = Image.open(file)
        rgb = np.asarray(picture.convert("RGB"), dtype=float) / 255
        frame = int(file.stem) if file.stem.isdigit() else 0
        Image.fromarray(np.uint8(finish(rgb, frame) * 255 + 0.5)).save(out / file.name)


if __name__ == "__main__":
    main()
