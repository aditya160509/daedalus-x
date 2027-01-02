"""The storm is Garuda: the light of a flash in the clouds over the race, and the bird that stands in its way. Run once; the film reads the result.

python apps/team/cinema/storm.py <data folder> [--small]      ->  storm.exr (layers `wing` and `bird`), a piece of the sky

Light goes slice by slice through a cloud from behind and is softened on its way (half-angle slicing, after Kniss 2002); then the eye
goes through the same slices from the front. The bird is never drawn: it is only cloud so thick that no light comes through. What one
sees is its shadow in the cloud before it, and the edges that burn. The folds of the cloud come from the photographed sky of the race
(`overcast_soil`, Poly Haven, CC0), so the flash lights the same storm that was there before.
"""

import sys
from pathlib import Path

import numpy as np
import OpenEXR
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates, zoom

WIDE, LOW, HIGH = 140.0, -4.0, 72.0  # degrees of the sky: width, lowest and highest edge
HEADING, SUN = 207.0, 301.0  # the cars drive towards the bird; where the photograph has its sun
ACROSS, TALL, RAISED = 46.0, 41.0, 3.0  # degrees: all of it fits into the picture of a lens of 15 mm
SLICES, BEHIND, BEFORE = 34, 13, 6  # how many; the bird stands in the ones from BEFORE to BEHIND


def bird(w: int, h: int, side: int = 0) -> np.ndarray:
    """Its shape from 0 to 1, in the pose of the crest: wings raised, feathers fanned, the head bent down to the road.
    One unit across is `ACROSS` degrees to each side, one unit up is `TALL` degrees. `side` draws one wing alone."""
    k = 2
    sheet = Image.new("L", (w * k, h * k))
    draw = ImageDraw.Draw(sheet)
    px = lambda p: [((WIDE / 2 + x * ACROSS) / WIDE * w * k, (HIGH - RAISED - y * TALL) / (HIGH - LOW) * h * k) for x, y in p]  # noqa: E731

    def blade(root, tip, broad, bend):
        root, tip = np.array(root, float), np.array(tip, float)
        way = tip - root
        out = np.array((-way[1], way[0])) / np.hypot(*way)
        u = np.linspace(0, 1, 40)[:, None]
        spine = root + way * u + out * bend * np.sin(np.pi * u) * np.hypot(*way)
        half = broad * (0.42 + 0.58 * np.sin(np.pi * np.clip(u * 0.94 + 0.06, 0, 1)) ** 0.8) * np.clip((1 - u) * 7, 0, 1) ** 0.6
        return np.r_[spine + out * half, (spine - out * half)[::-1]]

    for s in (-1, 1) if not side else (side,):
        arm = np.array(((0.035, 0.40), (0.14, 0.52), (0.27, 0.56), (0.40, 0.66), (0.55, 0.80), (0.72, 0.93)))
        at = lambda u: np.array([np.interp(u * 5, range(6), arm[:, c]) for c in (0, 1)])  # noqa: B023, E731
        for j in range(11):  # the long fingers of the hand
            u = j / 10
            root, a = at(0.56 + 0.44 * u), np.radians(-58 + 104 * u)
            long = 0.36 + 0.10 * np.sin(np.pi * u) + 0.06 * u
            tip = root + long * np.array((np.cos(a) * 0.94, np.sin(a)))
            draw.polygon(px(blade(root, tip, 0.026, -0.10) * (s, 1)), fill=255)
        for j in range(13):  # the arm feathers hang down in a row
            u = j / 12
            root, a = at(0.08 + 0.52 * u), np.radians(-98 + 40 * u)
            tip = root + (0.24 + 0.13 * u) * np.array((np.cos(a), np.sin(a)))
            draw.polygon(px(blade(root, tip, 0.024, -0.08) * (s, 1)), fill=255)
        for row, (long, broad) in enumerate(((0.15, 0.034), (0.09, 0.034))):  # the coverts over them
            for j in range(18):
                u = j / 17
                root, a = at(0.06 + 0.90 * u), np.radians(-95 + 75 * u)
                draw.polygon(px(blade(root, root + long * np.array((np.cos(a), np.sin(a))), broad, -0.05) * (s, 1)), fill=255)
        u = np.linspace(0, 1, 60)
        spine = np.array([at(v) for v in u])
        out = np.stack([-np.gradient(spine[:, 1]), np.gradient(spine[:, 0])], -1)
        out /= np.hypot(*out.T)[:, None]
        broad = (0.050 - 0.030 * u)[:, None]
        draw.polygon(px(np.r_[spine + out * broad, (spine - out * broad)[::-1]] * (s, 1)), fill=255)
    if not side:
        t = np.linspace(0, 2 * np.pi, 80)
        draw.polygon(px(np.stack([0.088 * np.cos(t) * (1 + 0.16 * np.sin(t)), 0.345 + 0.155 * np.sin(t)], -1)), fill=255)  # breast
        for j in range(11):  # the tail, a fan
            a = np.radians(-90 + 6.4 * (j - 5))
            draw.polygon(px(blade((0.006 * (j - 5), 0.30), (0.31 * np.cos(a) * 1.1, 0.30 + 0.25 * np.sin(a)), 0.024, 0.0)), fill=255)
        t = np.linspace(0, 1, 30)
        draw.polygon(px(np.r_[np.c_[-0.140 + 0.072 * t**0.6, 0.44 + 0.28 * t], np.c_[0.070 + 0.080 * t**2, 0.76 - 0.32 * t]]), fill=255)  # the neck
        # the head, turned to its right and bent down to the road: crown, brow, the long hook of the beak, throat
        head = [(0.055, 0.560), (0.050, 0.612), (0.022, 0.648), (-0.018, 0.660), (-0.060, 0.650), (-0.088, 0.630), (-0.122, 0.612), (-0.152, 0.582), (-0.166, 0.544), (-0.160, 0.508), (-0.146, 0.536), (-0.126, 0.556), (-0.098, 0.562), (-0.070, 0.552), (-0.052, 0.530)]
        head = [(0.02 + (x - 0.02) * 1.42, 0.712 + (y - 0.545) * 1.42) for x, y in head]
        draw.polygon(px(head), fill=255)
    return np.asarray(sheet.resize((w, h), Image.LANCZOS), np.float32) / 255


def fields(w: int, h: int, seed: int, count: int) -> list[np.ndarray]:
    """Cloud noise, one sheet for each slice and each like its neighbour; flatter and longer towards the horizon."""
    pick, size = np.random.default_rng(seed), 1024
    up = np.radians(np.linspace(HIGH, LOW, h, dtype=np.float32))[:, None]
    side = np.radians(np.linspace(-WIDE / 2, WIDE / 2, w, dtype=np.float32))[None]
    far = 1 / (np.sin(np.clip(up, 0.02, None)) + 0.24)
    x, y = np.sin(side) * far * 1.3, np.cos(side) * far * 1.3
    made = []
    for j in range(count // 4 + 2):  # billows: the folds of a cloud are round outside and sharp inside
        total, much = np.zeros((h, w), np.float32), 0
        for octave in range(6):
            tile = gaussian_filter(pick.standard_normal((size, size)).astype(np.float32), 9, mode="wrap")
            tile /= tile.std()
            k = 46 * 2.03**octave
            v = map_coordinates(tile, [(y * k + 31 * j) % size, (x * k) % size], order=1, mode="wrap")
            total += 0.56**octave * (1 - np.abs(v) * 0.9)
            much += 0.56**octave
        total /= much
        made.append((total - total.mean()) / total.std())
    made = [m.astype(np.float32) for m in made]
    return [made[i // 4] * np.float32(1 - i % 4 / 4) + made[i // 4 + 1] * np.float32(i % 4 / 4) for i in range(count)]


def folds(data: Path, w: int, h: int) -> np.ndarray:
    """What is light and dark in the photographed storm, at the place where the bird comes: 0 dark, 1 light."""
    photo = OpenEXR.File(str(data / "skies" / "overcast_soil.exr")).channels()["RGB"].pixels.astype(np.float32).mean(-1)
    high, wide = photo.shape
    u = (0.5 + (HEADING - SUN + np.linspace(-WIDE / 2, WIDE / 2, w)) / 360) % 1 * wide
    v = (90 - np.linspace(HIGH, LOW, h)) / 180 * high
    seen = map_coordinates(photo, np.meshgrid(v, u, indexing="ij"), order=1, mode="grid-wrap")
    seen = np.log(np.maximum(seen, 1e-3))
    calm = seen - gaussian_filter(seen, w / 9)
    return (1 / (1 + np.exp(-calm / max(1e-6, calm.std()) * 1.25))).astype(np.float32)


def flash(shape: np.ndarray, cloud: list, fold: np.ndarray, where, wide: float, thick: float) -> np.ndarray:
    """Light from behind at `where` (degrees to the right, degrees up), through the cloud, past the shape, to the eye."""
    h, w = fold.shape
    side, up = np.linspace(-WIDE / 2, WIDE / 2, w, dtype=np.float32)[None], np.linspace(HIGH, LOW, h, dtype=np.float32)[:, None]
    far2 = ((side - where[0]) / wide) ** 2 + ((up - where[1]) / (wide * 0.72)) ** 2
    light = (1 / (1 + 2.2 * far2) ** 1.6 + 0.9 * np.exp(-far2 * 9)).astype(np.float32)
    dense, lit = [], []
    face = 0.96 * np.exp(-(((side + 2) / 10.0) ** 2 + ((up - 28) / 12.0) ** 2) ** 2)  # a hole in the cloud before its head
    for i in range(SLICES - 1, -1, -1):
        c = np.clip(0.50 + 0.62 * cloud[i] + (0.5 - fold) * 1.5, 0, 2.6)  # folds, with holes between them
        if i < BEFORE:
            c = c * (1 - face)
        inside = np.clip(min(i - BEFORE + 1, BEHIND - i + 1) / 3, 0, 1)
        body = shape * inside * (0.72 + 0.28 * np.clip(c, 0, 1))  # the bird is cloud too: uneven at its edges
        rho = (0.13 if i > BEHIND else 0.085) * c + thick * body
        through = np.exp(-rho)
        dense.append(rho)
        lit.append(light)
        passed = light * through
        light = 0.80 * gaussian_filter(passed, w / 1100) + 0.15 * gaussian_filter(passed, w / 190) + 0.045 * gaussian_filter(passed, w / 45)
    seen, clear = np.zeros((h, w), np.float32), np.ones((h, w), np.float32)
    for rho, here in zip(dense[::-1], lit[::-1], strict=True):
        part = 1 - np.exp(-rho)
        seen += clear * part * here
        clear *= 1 - part
    return seen + clear * np.minimum(lit[0], 1.2) * 0.3


def main() -> None:
    data, small = Path(sys.argv[1]), "--small" in sys.argv
    w = 1400 if small else 2900  # finer than the picture that looks at it
    h = round(w * (HIGH - LOW) / WIDE)
    fold, cloud = folds(data, w, h), fields(w, h, 17, SLICES)
    up = np.linspace(HIGH, LOW, h, dtype=np.float32)[:, None]
    fade = np.clip((up + 1.0) / 9, 0, 1) ** 0.8  # under the cloud there is only rain
    torn = [gaussian_filter(np.random.default_rng(s).standard_normal((h, w)).astype(np.float32), w / k) for s, k in ((1, 90), (2, 90), (3, 300), (4, 300))]
    torn = [t / t.std() for t in torn]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    at = [y + w * (0.0030 * torn[0] + 0.0005 * torn[2]), x + w * (0.0030 * torn[1] + 0.0005 * torn[3])]  # nothing in a cloud has a straight edge
    out = {}
    for name, side, where, wide in (("wing", -1, (-22, 34), 17.0), ("bird", 0, (3, 40), 38.0)):
        shape = map_coordinates(bird(w, h, side), at, order=1)
        shape = 0.7 * gaussian_filter(shape, w / 1500) + 0.3 * gaussian_filter(shape, w / 260)
        seen = flash(shape, cloud, fold, where, wide, 0.62) * fade * (0.45 + 1.0 * fold)
        out[name] = (seen / np.percentile(seen, 99.2)).astype(np.float16)
    OpenEXR.File({"type": OpenEXR.scanlineimage, "compression": OpenEXR.DWAA_COMPRESSION}, {"RGB": np.stack([out["wing"], out["bird"], 0 * out["bird"]], -1)}).write(str(data / "skies" / "storm.exr"))
    for name, v in out.items():
        Image.fromarray(np.uint8(np.clip(v.astype(np.float32), 0, 1) ** (1 / 2.2) * 255)).resize((1400, round(1400 * h / w))).save(data.parent / "out" / f"storm-{name}.png")


if __name__ == "__main__":
    main()
