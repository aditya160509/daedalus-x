"""The country round Silverstone as one sees it from a hundred metres: parcels with a hedge on each border, farms, camps, car
parks, and what stands on roofs. The map knows the circuit; of the land outside it knows nothing, so that is drawn here, from
one seed, the same in every picture.
"""

import math
import tempfile
from functools import cache
from pathlib import Path

import bpy
import land
import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import Voronoi, cKDTree

FAR, PIXEL = 7000.0, 4.0  # half the side of the drawn country, metres in a pixel


@cache
def parcels():
    """Cells of fields: outline, kind (0 to 1, the material turns it into a crop), the way it is ploughed."""
    pick = np.random.default_rng(77)
    # English fields: small near the villages, longer than wide, all of one street turned alike
    u, v = np.meshgrid(np.arange(-8400, 8400, 340.0), np.arange(-8400, 8400, 230.0))
    p = np.stack([u.ravel() + 170 * (np.arange(u.size) // u.shape[1] % 2), v.ravel()], -1) + pick.normal(0, 1, (u.size, 2)) * (88, 62)
    a = 0.42 + 0.35 * np.sin(p[:, 0] / 3100) * np.cos(p[:, 1] / 2700)
    p = np.stack([p[:, 0] * np.cos(a) - p[:, 1] * np.sin(a), p[:, 0] * np.sin(a) + p[:, 1] * np.cos(a)], -1)
    cells = Voronoi(p)
    shapes = []
    for k, r in enumerate(cells.point_region):
        region = cells.regions[r]
        if region and -1 not in region:
            shapes.append((cells.vertices[region], float(pick.random()), float(a[k] + (math.pi / 2) * (pick.random() < 0.4))))
    borders = [cells.vertices[list(pair)] for pair in cells.ridge_vertices if -1 not in pair]
    return shapes, [b for b in borders if 20 < np.hypot(*(b[1] - b[0])) < 1500 and np.abs(b).max() < 6900]


def picture() -> Path:
    """Three channels: which crop, the way of the plough, and how near the border is (grass that no machine reaches)."""
    file = Path(tempfile.gettempdir()) / "garuda-country-2.png"
    if file.exists():
        return file
    n = round(2 * FAR / PIXEL)
    sheets = [Image.new("L", (n, n), 128) for _ in range(3)]
    crop, way, rim = (ImageDraw.Draw(s) for s in sheets)
    put = lambda q: [((x + FAR) / PIXEL, (FAR - y) / PIXEL) for x, y in q]  # noqa: E731
    shapes, borders = parcels()
    for q, kind, turn in shapes:
        crop.polygon(put(q), fill=int(8 + 240 * kind))
        way.polygon(put(q), fill=int(255 * (turn % math.pi) / math.pi))
    rim.rectangle((0, 0, n, n), fill=0)
    for b in borders:
        rim.line(put(b), fill=255, width=3)
    half = file.with_suffix(".part.png")
    Image.merge("RGB", sheets).save(half, compress_level=1)
    half.replace(file)
    return file


@cache
def hedges() -> np.ndarray:
    """Place, height, width of what grows on the borders, and woods on one parcel in fourteen."""
    pick, rows = np.random.default_rng(78), []
    shapes, borders = parcels()
    known = lambda p: (p[:, 0] > land.WEST + 40) & (p[:, 0] < land.EAST - 40) & (p[:, 1] > land.SOUTH + 40) & (p[:, 1] < land.NORTH - 40)  # noqa: E731
    for a, b in borders:
        if pick.random() < 0.10:  # here somebody took the hedge away
            continue
        long, near = np.hypot(*(b - a)), np.abs((a + b) / 2).max() < 3600
        n = int(long / (3.4 if near else 7.5))
        t = np.sort(pick.random(n))[:, None]
        p = a + (b - a) * t + pick.normal(0, 0.7, (n, 2))
        tree = pick.random(n) < pick.choice((0.05, 0.16, 0.45))
        tall = np.where(tree, pick.uniform(7, 16, n), pick.uniform(2.0, 4.2, n))
        rows.append(np.c_[p, tall, np.where(tree, tall * pick.uniform(0.7, 0.95, n), pick.uniform(3.6, 5.2, n) * (1 if near else 1.7))][~known(p)])
    for q, kind, _ in shapes:
        if kind > 0.93 and np.abs(q).max() < 6800:
            low, high = q.min(0), q.max(0)
            p = pick.uniform(low, high, (min(2600, int(np.prod(high - low) / 62)), 2))
            p = p[land.inside(p, q)]
            p = p[~known(p)]
            rows.append(np.c_[p, pick.uniform(10, 19, len(p)), pick.uniform(9, 14, len(p))])
    return np.concatenate(rows)


def soil(p, known):
    """Crops: young wheat, old pasture, stubble, earth that was ploughed this week, rape. With tramlines, and wet hollows."""
    image = p.node("TexImage", p.node("VectorMath", p.node("VectorMath", p.place, (FAR, FAR, 0), operation="ADD").outputs[0], (0.5 / FAR, 0.5 / FAR, 0), operation="MULTIPLY").outputs[0], extension="EXTEND", interpolation="Closest")
    image.image = bpy.data.images.load(str(picture()), check_existing=True)
    image.image.colorspace_settings.name = "Non-Color"
    crop, way, rim = p.node("SeparateColor", image.outputs[0]).outputs[:3]
    ramp = p.node("ValToRGB", crop)
    ramp.color_ramp.interpolation = "CONSTANT"
    kinds = ((0.0, (0.020, 0.052, 0.010)), (0.20, (0.034, 0.066, 0.016)), (0.38, (0.110, 0.088, 0.040)), (0.50, (0.046, 0.030, 0.018)), (0.62, (0.026, 0.060, 0.014)), (0.78, (0.062, 0.078, 0.022)), (0.90, (0.016, 0.030, 0.008)))
    for _ in kinds[2:]:
        ramp.color_ramp.elements.new(0.5)
    for e, (at, c) in zip(ramp.color_ramp.elements, kinds, strict=True):
        e.position, e.color = at, (*c, 1)
    x, y, _ = p.node("SeparateXYZ", p.place).outputs
    turn = p.math("MULTIPLY", way, math.pi)
    across = p.math("SUBTRACT", p.math("MULTIPLY", y, p.math("COSINE", turn)), p.math("MULTIPLY", x, p.math("SINE", turn)))
    along = p.math("ADD", p.math("MULTIPLY", x, p.math("COSINE", turn)), p.math("MULTIPLY", y, p.math("SINE", turn)))
    track = p.math("FRACT", p.math("DIVIDE", across, 21.0))
    lines = p.math("MAXIMUM", p.between(p.math("ABSOLUTE", p.math("SUBTRACT", track, 0.46)), 0.010, 0.022, 1, 0), p.between(p.math("ABSOLUTE", p.math("SUBTRACT", track, 0.55)), 0.010, 0.022, 1, 0))
    rows = p.node("TexNoise", p.node("CombineXYZ", p.math("MULTIPLY", along, 0.012), p.math("MULTIPLY", across, 0.34), 0.0).outputs[0])
    rows.inputs["Detail"].default_value = 5
    uneven = p.noise(95, detail=7, warp=0.6)
    colour = p.mix(p.between(rows.outputs[0], 0.32, 0.68, 0, 0.55), ramp.outputs[0], (0.030, 0.030, 0.013))
    colour = p.mix(p.between(uneven, 0.52, 0.70, 0, 0.45), colour, (0.085, 0.080, 0.034))
    colour = p.mix(p.math("MULTIPLY", lines, 0.55), colour, (0.030, 0.024, 0.014))
    return p.mix(rim, colour, (0.024, 0.036, 0.011))


def boxes(name: str, rows: list, spot, looks) -> None:
    """Many boxes as one mesh: place (x, y, z), turn, long, wide, high, ridge (0 flat, else a gable of this height), look."""
    if not rows:
        return
    points, faces, kinds = [], [], []
    for x, y, z, a, long, wide, high, ridge, look in rows:
        c, s, n = math.cos(a), math.sin(a), len(points)
        at = lambda u, v, w: (x + c * u * long / 2 - s * v * wide / 2, y + s * u * long / 2 + c * v * wide / 2, z + w)  # noqa: B023, E731
        points += [at(u, v, w) for u in (-1, 1) for v in (-1, 1) for w in (0, high)] + [at(-1.03, 0, high + ridge), at(1.03, 0, high + ridge)]
        two = lambda *q: ((q[0], q[1], q[2]), (q[0], q[2], q[3]))  # noqa: E731
        walls = (*two(0, 1, 3, 2), *two(4, 6, 7, 5), *two(0, 4, 5, 1), *two(2, 3, 7, 6))
        top = (*two(1, 5, 9, 8), *two(3, 8, 9, 7)) if ridge else two(1, 5, 7, 3)
        if ridge:
            walls += ((1, 8, 3), (5, 7, 9))
        faces += [tuple(n + q for q in f) for f in (*walls, *top)]
        kinds += [look] * len(walls) + [look + (1 if ridge else 0)] * len(top)
    o = land.solid(name, np.array(points), faces, looks[0], spot)
    for look in looks[1:]:
        o.data.materials.append(look)
    o.data.polygons.foreach_set("material_index", kinds)


def farms(spot) -> None:
    """Villages and yards in the country, each window a guess: brick, slate, sheds of sheet metal."""
    pick, rows = np.random.default_rng(79), []
    brick, slate, tin = land.worn("brick", (0.20, 0.11, 0.075)), land.worn("slate", (0.085, 0.080, 0.085)), land.worn("tin", (0.24, 0.26, 0.26))
    for k in range(74):
        c = pick.uniform(-5600, 5600, 2)
        if land.WEST - 60 < c[0] < land.EAST + 60 and land.SOUTH - 60 < c[1] < land.NORTH + 60:
            continue
        a, many, wide = pick.uniform(0, math.pi), int(pick.integers(3, 8) if k % 6 else pick.integers(40, 90)), 24 if k % 6 else 130
        for _ in range(many):
            x, y = c + pick.normal(0, wide, 2)
            z, turn = float(land.height(x, y)), a + pick.choice((0, math.pi / 2)) + pick.normal(0, 0.06)
            if k % 6 and pick.random() < 0.4:
                rows.append((x, y, z, turn, pick.uniform(20, 46), pick.uniform(12, 22), pick.uniform(4.5, 7), 1.8, 2))
            else:
                rows.append((x, y, z, turn, pick.uniform(8, 14), pick.uniform(6, 8), pick.uniform(4.6, 6), 2.6, 0))
    boxes("farms", rows, spot, (brick, slate, tin, tin))


def camps(spot) -> None:
    """A Grand Prix day: caravans, tents and cars in rows on the meadows round the circuit, and no two rows alike."""
    pick, rows = np.random.default_rng(80), []
    near = cKDTree(land.survey()["line"][::8, :2])
    woods = cKDTree(land.planted()[:, :2])
    white, grey, blue, red, sand = (land.worn(f"camp{k}", c) for k, c in enumerate(((0.55, 0.55, 0.53), (0.16, 0.17, 0.18), (0.05, 0.09, 0.20), (0.26, 0.04, 0.03), (0.28, 0.24, 0.15))))
    taken = 0
    for shape, _, shut in land.things("field", "grass"):
        size = np.ptp(shape, axis=0)
        if not shut or min(size) < 55 or taken > 15:
            continue
        middle = shape.mean(0)
        if not 120 < near.query(middle)[0] < 750 or pick.random() < 0.35:
            continue
        taken += 1
        a = pick.uniform(0, math.pi)
        u, v = np.meshgrid(np.arange(-150, 150, 6.4), np.arange(-150, 150, 9.5))
        p = np.stack([u.ravel(), v.ravel()], -1) @ np.array(((math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)))) + middle + pick.normal(0, 0.7, (u.size, 2))
        p = p[land.inside(p, shape) & (land.gaussian_field(p) > -0.45) & (pick.random(len(p)) < 0.72)]
        p = p[(near.query(p)[0] > 45) & (woods.query(p)[0] > 5)] if len(p) else p
        for x, y in p:
            z, turn, r = float(land.height(x, y)), a + pick.normal(0, 0.10), pick.random()
            if r < 0.30:
                rows.append((x, y, z + 0.4, turn, 6.2, 2.3, 2.2, 0, 0))
            elif r < 0.66:
                t = pick.uniform(2.4, 5.0)
                rows.append((x, y, z, turn + 1.57, t, t * 0.8, 0.25, pick.uniform(1.3, 2.2), int(pick.integers(1, 4))))
            else:
                look = int(pick.choice((0, 1, 1, 2, 3)))
                rows += [(x, y, z + 0.3, turn, 4.3, 1.8, 0.65, 0, look), (x - 0.2 * math.cos(turn), y - 0.2 * math.sin(turn), z + 0.95, turn, 2.4, 1.55, 0.52, 0, 1)]
    boxes("camps", rows, spot, (white, grey, blue, red, sand))


def on_roofs(spot, roofs: list) -> None:
    """What nobody draws and every picture from the air shows: fans, ducts, skylights, rails, a hut over the stairs."""
    pick, rows = np.random.default_rng(81), []
    for p, z in roofs:
        size = np.ptp(p, axis=0)
        if min(size) < 9:
            continue
        d = np.roll(p, -1, 0) - p
        d = d[np.hypot(*d.T).argmax()]
        a, n = math.atan2(d[1], d[0]), min(46, int(np.prod(size) / 85))
        q = pick.uniform(p.min(0), p.max(0), (n, 2))
        q = q[land.inside(q, p.mean(0) + (p - p.mean(0)) * 0.86)]
        for x, y in q:
            r = pick.random()
            if r < 0.45:
                s = pick.uniform(0.9, 2.6)
                rows.append((x, y, z, a, s * pick.uniform(1, 1.8), s, pick.uniform(0.5, 1.5), 0, 0))
            elif r < 0.70:
                rows.append((x, y, z + 0.1, a + (1.571 if r < 0.55 else 0), pick.uniform(5, 15), 0.55, 0.5, 0, 0))
            elif r < 0.94:
                rows.append((x, y, z, a, 2.4, 1.2, 0.28, 0, 1))
            else:
                rows.append((x, y, z, a, 4.2, 3.0, 2.6, 0, 2))
    boxes("roof things", rows, spot, (land.worn("duct", (0.34, 0.35, 0.36)), land.worn("skylight", (0.06, 0.075, 0.09)), land.worn("hut", (0.20, 0.19, 0.18))))
