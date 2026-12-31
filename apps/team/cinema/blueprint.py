"""Draws the blueprint of our car from its CAD: above, side and front, all in real size, so that the car can stand on it.

python apps/team/cinema/blueprint.py <car.npz> <blueprint.png>          (numpy, scipy, Pillow)

The sheet is 420 by 297 mm at 10 points for a millimetre. White is ink. `race.py` lays it on the desk.
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter, maximum_filter, median_filter, minimum_filter, sobel

DOT, WIDE, HIGH = 10, 420, 297
TOP = (108.0, 118.0)  # mm from the left and the top: here lies the front axle of the view from above


def view(data, across, up, deep, sign) -> tuple[np.ndarray, tuple]:
    """Edges of the car seen along one axis: where the surface or its part changes."""
    step, pad = 1 / DOT, 4.0
    parts = sorted({k.split("/")[0] for k in data.files})
    p = np.concatenate([data[f"{n}/p"] for n in parts])
    lo = np.array((min(across(p)), min(up(p)))) - pad
    size = np.ceil((np.array((max(across(p)), max(up(p)))) + pad - lo) / step).astype(int)
    depth, tone, part = np.full(size[::-1], -1e9), np.zeros((*size[::-1], 3)), np.zeros(size[::-1])
    for k, name in enumerate(parts):
        q, t, n = (data[f"{name}/{c}"] for c in "ptn")
        a, b, c = q[t[:, 0]], q[t[:, 1]], q[t[:, 2]]
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
        count = np.maximum(3, (area / step**2 * 3).astype(int))
        pick = np.random.default_rng(k)
        tri = np.repeat(np.arange(len(t)), count)
        u, v = pick.random((2, len(tri)))
        flip = u + v > 1
        u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
        s = a[tri] + u[:, None] * (b - a)[tri] + v[:, None] * (c - a)[tri]
        m = n[t[tri, 0]] * (1 - u - v)[:, None] + n[t[tri, 1]] * u[:, None] + n[t[tri, 2]] * v[:, None]
        i, j = ((across(s) - lo[0]) / step).astype(int), ((up(s) - lo[1]) / step).astype(int)
        d = sign * deep(s)
        order = np.argsort(d)
        i, j, d, m = i[order], j[order], d[order], m[order]
        near = d > depth[j, i]
        depth[j[near], i[near]] = d[near]
        better = d >= depth[j, i] - 0.15
        tone[j[better], i[better]], part[j[better], i[better]] = m[better], k + 1
    # Points leave holes and let what lies behind shine through: the nearest of its neighbours covers it.
    front = maximum_filter(depth, 5)
    through = depth < front - 0.6
    for c in range(3):
        near = np.where(through, np.nan, tone[..., c])
        fill = median_filter(np.nan_to_num(near), 5)
        tone[..., c] = median_filter(np.where(through, fill, tone[..., c]), 7)
    depth = minimum_filter(median_filter(front, 5), 5)
    solid = depth > -1e8
    edge = np.zeros(part.shape)
    for c in range(3):
        g = gaussian_filter(tone[..., c], 1.6)
        edge += np.hypot(sobel(g, 0), sobel(g, 1))
    d = gaussian_filter(np.where(solid, depth, depth[solid].min() - 20), 0.8)
    jump = np.hypot(sobel(d, 0), sobel(d, 1)) > 9
    ink = np.clip((edge - 1.0) / 1.2, 0, 0.8) * solid
    return np.maximum(ink, jump)[::-1], (lo, size * step)


def main() -> None:
    data = np.load(sys.argv[1])
    sheet = np.zeros((HIGH * DOT, WIDE * DOT))
    x, y, z = (lambda p: p[:, 0]), (lambda p: p[:, 1]), (lambda p: p[:, 2])
    views = (
        (lambda p: x(p), lambda p: y(p), z, 1, TOP[0], TOP[1]),
        (lambda p: x(p), lambda p: z(p), y, -1, TOP[0], 226),
        (lambda p: -y(p), lambda p: z(p), x, -1, 344, 226),
    )
    for across, up, deep, sign, left, down in views:
        ink, (lo, size) = view(data, across, up, deep, sign)
        a, b = round((left + lo[0]) * DOT), round((down - lo[1] - size[1]) * DOT)
        spot = sheet[b : b + ink.shape[0], a : a + ink.shape[1]]
        np.maximum(spot, ink[: spot.shape[0], : spot.shape[1]], out=spot)
    im = Image.fromarray((sheet * 255).astype(np.uint8)).convert("L")
    d = ImageDraw.Draw(im)

    def line(*p, w=2, tone=170):
        d.line([v * DOT for v in p], fill=tone, width=w)

    def arrowed(x0, y0, x1, y1, text):
        line(x0, y0, x1, y1, tone=150)
        for a, b, s in ((x0, y0, 1), (x1, y1, -1)):
            if y0 == y1:
                line(a, b, a + 2.4 * s, b - 0.8, tone=150)
                line(a, b, a + 2.4 * s, b + 0.8, tone=150)
        d.text(((x0 + x1) / 2 * DOT, (y0 - 4.6) * DOT), text, fill=190, font_size=34, anchor="mm")

    for m, w in ((6, 6), (10, 2)):
        d.rectangle([m * DOT, m * DOT, (WIDE - m) * DOT, (HIGH - m) * DOT], outline=200, width=w)
    for k in range(int(WIDE / 5)):
        line(5 * k, 10, 5 * k, HIGH - 10, w=1, tone=22 if k % 5 else 40)
    for k in range(int(HIGH / 5)):
        line(10, 5 * k, WIDE - 10, 5 * k, w=1, tone=22 if k % 5 else 40)
    im = Image.fromarray(np.maximum(np.asarray(im), (sheet * 255).astype(np.uint8)))
    d = ImageDraw.Draw(im)
    long = (float(min(data["nose/p"][:, 0])), float(max(data["rearwing/p"][:, 0])))
    for axle in (0, 121):  # centre lines
        for k in range(-52, 52, 7):
            line(TOP[0] + axle, TOP[1] + k, TOP[0] + axle, TOP[1] + k + 4, tone=120)
    for k in range(-60, 176, 7):
        line(TOP[0] + k, TOP[1], TOP[0] + k + 4, TOP[1], tone=120)
    arrowed(TOP[0] + long[0], 64, TOP[0] + long[1], 64, f"{long[1] - long[0]:.1f}")
    arrowed(TOP[0], 74, TOP[0] + 121, 74, "121.0")
    d.text((302 * DOT, 262 * DOT), "GARUDA", fill=215, font_size=92, anchor="lm")
    d.text((302 * DOT, 272 * DOT), "1 : 1     mm     No. 26", fill=170, font_size=38, anchor="lm")
    d.rectangle([298 * DOT, 252 * DOT, 410 * DOT, 287 * DOT], outline=190, width=3)
    im = im.filter(ImageFilter.GaussianBlur(0.6)).resize((WIDE * DOT * 4 // 5, HIGH * DOT * 4 // 5), Image.LANCZOS)
    im.save(Path(sys.argv[2]), optimize=True)


if __name__ == "__main__":
    main()
