"""What lens and film stock would have done: the star, a little glow, a red edge, fringes, grain.

Beside each picture lies a .json from `shoot.py`: where the lights are that burn into the lens.

Nothing is softened. The frame number seeds the grain, so a frame always comes out the same.

python apps/team/cinema/finish.py <out folder> <picture> ...
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

BLOOM, HALATION, FRINGE, GRAIN, CORNERS = 0.08, 0.05, 0.0007, 0.045, 0.16
# The great star: angle in degrees, length and strength of each ray. Level and long, one steep, the
# rest short and none alike.
RAYS = ((1.5, 1.0, 1.0), (61, 0.52, 0.75), (24, 0.17, 0.4), (-33, 0.22, 0.45), (-58, 0.15, 0.35))
RAYS += ((88, 0.24, 0.45), (-81, 0.12, 0.3), (42, 0.11, 0.3))
# Reflections inside the lens: where on the line through the middle, radius, colour, strength.
DISCS = ((-0.35, 0.030, (1.0, 0.62, 0.2), 0.05), (-0.8, 0.052, (1.0, 0.55, 0.16), 0.035))
DISCS += ((-1.35, 0.022, (0.2, 0.9, 0.75), 0.05), (-1.9, 0.068, (0.8, 0.1, 0.06), 0.028))


def ray(x, y, angle: float, long: float, thin: float) -> np.ndarray:
    """One streak through 0, 0: brightest inside, thinner and weaker to its ends."""
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    along, across = np.abs(x * c - y * s), np.abs(x * s + y * c)
    body = np.exp(-along / (0.26 * long)) * np.clip(1 - along / long, 0, 1)
    return body * np.exp(-((across / (thin * (0.35 + body))) ** 2))


def star(light: np.ndarray, u: float, v: float, power: float) -> None:
    """The crest answers. `power` is 1 in the first frame and halves every three."""
    high, wide, _ = light.shape
    y, x = np.mgrid[0:high, 0:wide] / wide
    x, y = x - u, y - v * high / wide
    far = np.hypot(x, y)
    spread = 0.45 + 0.55 * power  # the rays draw in from their ends
    light += (power * 0.055 * np.exp(-far / 0.26))[..., None] * (0.75, 0.88, 1.0)
    light += (power * 1.5 * np.exp(-((far / 0.03) ** 1.2)))[..., None] * (0.9, 0.96, 1.0)
    light += (min(1, 1.6 * power) * 6 * np.exp(-((far / 0.0125) ** 2)))[..., None]
    for angle, long, strong in RAYS:
        for channel, stretch in enumerate((1.05, 1.0, 0.94)):  # red reaches a little further
            body = ray(x, y, angle, long * spread * stretch, 0.0034)
            light[..., channel] += 2.4 * power * strong * body * (0.82, 0.95, 1.0)[channel]
        rainbow = ray(x, y, angle, long * spread, 0.0045) * np.clip((far / (long * spread) - 0.4) * 3, 0, 1)
        hue = 2 * np.pi * far / (0.30 * long * spread)
        for channel in range(3):
            light[..., channel] += 0.9 * power * strong * rainbow * (1 + np.cos(hue - channel * 2.1))
    middle = np.array((0.5 - u, (0.5 - v) * high / wide))
    drift = 1 + 0.35 * (1 - power)
    for place, radius, colour, strong in DISCS:
        cx, cy = middle * (1 - place * drift)
        dx, dy = x - cx, y - cy
        turn = np.arctan2(dy, dx) + 0.3
        side = np.pi / 9
        reach = np.hypot(dx, dy) * np.cos((turn % (2 * side)) - side) / np.cos(side)
        disc = 1 / (1 + np.exp((reach - radius) / 0.0012)) * (0.55 + 0.45 * np.clip(reach / radius, 0, 1) ** 3)
        light += (np.sqrt(power) * strong * disc)[..., None] * colour


def spark(light: np.ndarray, u: float, v: float, size: float, kind: str) -> None:
    """A lamp of the ring or a camera in the crowd: a small cold star."""
    high, wide, _ = light.shape
    cx, cy = u * wide, v * high
    long = size * wide * (1.1 if kind == "flash" else 1.6)
    reach = int(long * 2) + 2
    x0, x1, y0, y1 = int(cx) - reach, int(cx) + reach, int(cy) - reach, int(cy) + reach
    x0, x1, y0, y1 = max(0, x0), min(wide, x1), max(0, y0), min(high, y1)
    if x0 >= x1 or y0 >= y1:
        return
    y, x = np.mgrid[y0:y1, x0:x1].astype(float)
    x, y = x - cx, y - cy
    far = np.hypot(x, y)
    glow = 0.9 * np.exp(-((far / (0.12 * long)) ** 1.1)) + 0.07 * np.exp(-far / (0.4 * long))
    if kind == "flash":
        glow = 1.8 * glow + sum(0.7 * ray(x, y, a, long, wide * 0.0011) for a in (0, 90, 45, -45))
    else:
        glow = 0.6 * glow + 0.35 * ray(x, y, 0, 1.6 * long, wide * 0.0012)
    glow *= np.clip(1.6 - 1.6 * np.maximum(abs(x), abs(y)) / reach, 0, 1)  # gone before its square ends
    light[y0:y1, x0:x1] += glow[..., None] * (0.72, 0.88, 1.0)


def finish(rgb: np.ndarray, frame: int, lights=()) -> np.ndarray:
    """`rgb` from 0 to 1 as it is shown; glow is added in linear light, grain on the picture."""
    high, wide, _ = rgb.shape
    light = rgb**2.2
    raw = any(kind == "raw" for *_, kind in lights)  # its glow was made by `lens.py` from the light itself
    for u, v, size, kind in lights:
        if kind == "raw":
            continue
        if kind == "level":
            light *= size
        elif kind == "white":  # every camera at once: what was dark stays a little darker than the rest
            light = light * (1 - size) + size * (0.8 + 0.5 * light) * (0.93, 0.98, 1.0)
        elif kind == "star":
            star(light, u, v, size)
        else:
            spark(light, u, v, size, kind)
    hot = light * np.clip((light.max(axis=2, keepdims=True) - 0.45) / 0.4, 0, 1)
    glow = sum(
        gaussian_filter(hot, (wide * s, wide * s, 0)) * w for s, w in ((0.004, 0.6), (0.02, 0.4))
    )
    red = gaussian_filter(hot.mean(axis=2), wide * 0.0022)
    light = light + (0.2 if raw else 1.0) * (BLOOM * glow + HALATION * red[..., None] * (1.0, 0.22, 0.06))
    # Red is drawn a hair larger than blue, more towards the corners.
    y, x = np.mgrid[0:high, 0:wide].astype(float)
    dy, dx = y - high / 2, x - wide / 2
    far = (dx**2 + dy**2) / (wide / 2) ** 2
    for channel, way in ((0, -1), (2, 1)):
        k = way * FRINGE * far
        light[..., channel] = map_coordinates(
            light[..., channel], (y + dy * k, x + dx * k), order=1, mode="nearest"
        )
    light *= 1 - CORNERS * np.clip(far[..., None], 0, 1.2) ** 1.5
    # Bright light bends over into white instead of being cut off.
    light = np.where(light > 0.7, 0.7 + 0.3 * np.tanh((light - 0.7) / 0.3), light)
    shown = np.clip(light, 0, 1) ** (1 / 2.2)
    # Silver clumps: about one and a half pixels at full HD, strongest in the middle greys.
    noise = np.random.default_rng(frame).standard_normal((high, wide, 3))
    noise = 0.75 * noise.mean(axis=2, keepdims=True) * 3**0.5 + 0.25 * noise
    size = 0.45 * wide / 1920
    noise = gaussian_filter(noise, (size, size, 0))
    noise /= noise.std()
    tone = shown @ np.array((0.2126, 0.7152, 0.0722))
    return np.clip(shown + GRAIN * (tone * (1.15 - tone) + 0.012)[..., None] * noise, 0, 1)


def read(file: Path) -> np.ndarray:
    """A picture from 0 to 1, with all of its 16 bits."""
    size = ["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", file]
    wide, high = map(int, subprocess.run(size, capture_output=True, check=True, text=True).stdout.split(","))
    ask = ["ffmpeg", "-v", "error", "-i", file, "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"]
    raw = subprocess.run(ask, capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<u2").reshape(high, wide, 3) / 65535


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for file in map(Path, sys.argv[2:]):
        beside = file.with_suffix(".json")
        lights = json.loads(beside.read_text()) if beside.exists() else ()
        frame = int(file.stem) if file.stem.isdigit() else 0
        Image.fromarray(np.uint8(finish(read(file), frame, lights) * 255 + 0.5)).save(out / file.name)


if __name__ == "__main__":
    main()
