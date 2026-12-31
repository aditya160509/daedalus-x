"""The sentences the feather writes, as pictures of *when* each spot is written.

uv run --no-project --with numpy --with scipy --with scikit-image --with pillow python apps/team/tools/write.py

For each line a PNG: red and green are the moment (0 to 65535 over the whole line), blue is how thick the gold lies
there. The page only has to show what is earlier than now. `words.json`: where the pen is at each moment.
A pen does not draw a letter from left to right: inside each letter the ink runs along the stroke, from where the
letter begins (`skimage.graph`: the shortest way inside the shape). The hand is Herr Von Muellerhoff (OFL, `fonts/`).
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from skimage.graph import MCP_Geometric

HERE = Path(__file__).resolve().parents[1]
LINES = ("Some wings are built.",)
FINE = "--film" in sys.argv  # twice as fine, for the feather in Blender: cinema/written.npz
SIZE, EDGE, STEPS = (660, 120, 480) if FINE else (330, 60, 240)
font = ImageFont.truetype(str(HERE / "fonts" / "HerrVonMuellerhoff-Regular.ttf"), SIZE)


def letter(c: str) -> tuple[np.ndarray, int, int]:
    """Its picture, and where that lies from the pen's place."""
    im = Image.new("L", (1800, 1800))
    ImageDraw.Draw(im).text((600, 600), c, font=font, fill=255)
    a = np.asarray(im, float) / 255
    y, x = np.nonzero(a > 0.02)
    return a[y.min() : y.max() + 1, x.min() : x.max() + 1], int(x.min()) - 600, int(y.min()) - 600


def strokes(a: np.ndarray, start: tuple[int, int]) -> tuple[np.ndarray, float]:
    """For each spot of a letter how far the pen has gone when it comes there."""
    inside = a > 0.35
    deep = ndimage.distance_transform_edt(inside)
    when, gone = np.full(a.shape, np.inf), 0.0
    parts, n = ndimage.label(inside, np.ones((3, 3)))
    sizes = ndimage.sum(inside, parts, range(1, n + 1))
    for k in np.argsort(-np.asarray(sizes)):  # the letter first, then the dot on the i
        here = parts == k + 1
        if sizes[k] < 12:
            continue
        ys, xs = np.nonzero(here)
        near = np.argmin((ys - start[0]) ** 2 + (xs - start[1]) ** 2)
        cost = np.where(here, 1 + 1.6 / (0.6 + deep), -1)  # it keeps to the middle of the stroke
        far = MCP_Geometric(cost, fully_connected=True).find_costs([(int(ys[near]), int(xs[near]))])[0]
        far = np.where(here, far, np.inf)
        when = np.minimum(when, far + gone)
        gone += float(far[here].max()) + 25
        start = (int(ys[near]), int(xs[near]))
    # The soft rim of each stroke belongs to the nearest spot inside.
    _, at = ndimage.distance_transform_edt(~np.isfinite(when), return_indices=True)
    return when[tuple(at)], gone


out = []
for n, line in enumerate(LINES, 1):
    long = int(font.getlength(line))
    wide, high = long + 2 * EDGE + 160, int(SIZE * 1.25)
    when, ink = np.full((high, wide), np.inf), np.zeros((high, wide))
    pen, clock, last = EDGE + 60.0, 0.0, None
    for k, c in enumerate(line):
        if c == " ":
            clock += 130
        else:
            a, dx, dy = letter(c)
            x, y = round(pen + dx), round(dy + SIZE * 0.10)
            start = (last[0] - y, last[1] - x) if last else (int(a.shape[0] * 0.7), 0)
            t, gone = strokes(a, start if line[k - 1] != " " or not k else (int(a.shape[0] * 0.75), 0))
            y0, x0 = max(0, y), max(0, x)
            a, t = a[y0 - y : high - y, x0 - x : wide - x], t[y0 - y : high - y, x0 - x : wide - x]
            box = (slice(y0, y0 + a.shape[0]), slice(x0, x0 + a.shape[1]))
            first = a > 0.02
            when[box] = np.where(first, np.minimum(when[box], t + clock), when[box])
            ink[box] = np.maximum(ink[box], a)
            clock += gone * (0.62 if c.islower() else 0.8)  # capitals are drawn slower
            ys, xs = np.nonzero(a > 0.5)
            right = np.argmax(xs)
            last = (int(ys[right]) + y0, int(xs[right]) + x0)
        pen = EDGE + 60 + font.getlength(line[: k + 1])
    total = float(when[np.isfinite(when)].max())
    code = np.where(np.isfinite(when), np.clip(when / total, 0, 1) * 65000, 65535).astype(int)
    height = ndimage.gaussian_filter(np.minimum(ndimage.distance_transform_edt(ink > 0.5), 9 * SIZE / 330) / (9 * SIZE / 330), 1.2 * SIZE / 330)
    blue = np.clip(ink * (0.35 + 0.65 * height), 0, 1) * 255
    if FINE:
        np.savez_compressed(HERE / "cinema" / "written.npz", when=(code / 65000).astype(np.float32), high=np.clip(ink * (0.25 + 0.75 * height), 0, 1).astype(np.float32))
    else:
        Image.fromarray(np.stack([code >> 8, code & 255, blue], 2).astype(np.uint8)).save(HERE / "public" / "words" / f"{n}.png", optimize=True)
    way = []
    for i in range(STEPS):
        lo, hi = i / STEPS * 65000, (i + 1) / STEPS * 65000
        ys, xs = np.nonzero((code >= lo) & (code < hi) & (ink > 0.5))
        if len(xs):  # where most of the fresh ink is, not between two strokes
            m = np.argmin((xs - np.median(xs)) ** 2 + (ys - np.median(ys)) ** 2)
            way.append((xs[m] / wide, ys[m] / high))
        else:
            way.append(way[-1] if way else (0, 0.5))
    way = np.stack([ndimage.gaussian_filter1d(np.array(way)[:, c], 1.6) for c in (0, 1)], 1)
    out.append({"text": line, "wide": wide, "high": high, "long": round(total), "end": [last[1] / wide, last[0] / high], "pen": np.round(way, 4).tolist()})
    print(line, wide, high, round(total), last)
if FINE:
    file = HERE / "cinema" / "written.npz"
    np.savez_compressed(file, **np.load(file), pen=np.array(out[0]["pen"], np.float32))
else:
    (HERE / "content" / "words.json").write_text(json.dumps(out) + "\n")
