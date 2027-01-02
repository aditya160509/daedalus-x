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
ACROSS, TALL, RAISED = 41.0, 35.0, 13.0  # degrees: all of it fits into the picture of a lens of 15 mm
SLICES, BEHIND, BEFORE = 34, 13, 6  # how many; the bird stands in the ones from BEFORE to BEHIND


def bird(w: int, h: int, side: int = 0, gold: bool = False) -> np.ndarray:
    """Its shape from 0 to 1, in the pose of the crest: wings raised, feathers fanned, the head bent down to the road.
    One unit across is `ACROSS` degrees to each side, one unit up is `TALL` degrees. `side` draws one wing alone.
    `gold`: only the edge and the shaft of each feather, as light from behind draws them; what lies in front covers what lies behind."""
    k = 2
    sheet = Image.new("L", (w * k, h * k))
    draw = ImageDraw.Draw(sheet)
    px = lambda p: [((WIDE / 2 + x * ACROSS) / WIDE * w * k, (HIGH - RAISED - y * TALL) / (HIGH - LOW) * h * k) for x, y in p]  # noqa: E731

    line = max(2, round(w * k / 1500))

    def lay(p, edge=True) -> None:
        if not gold:
            draw.polygon(p, fill=255)
            return
        draw.polygon(p, fill=5)
        if not edge:
            return
        if len(p) != 80:  # arm and head: only the edge that the light grazes
            draw.line([*p, p[0]], fill=150, width=max(1, line // 2))
            return
        long = np.hypot(p[39][0] - p[0][0], p[39][1] - p[0][1]) > 0.19 * ACROSS / WIDE * w * k  # the small ones lie in layers: no light comes through
        for n in range(39):  # a feather is thin at its tip and thick at its root: there light comes through, here it does not
            u = n / 38
            shine = 4 + (225 if long else 62) * u**2.4
            draw.polygon([p[n], p[n + 1], p[78 - n], p[79 - n]], fill=round(shine))
        draw.line([((p[n][0] + p[79 - n][0]) / 2, (p[n][1] + p[79 - n][1]) / 2) for n in range(0, 39, 3)], fill=12, width=max(1, line // 2))  # its shaft is dark
        side = p[:40] if p[20][1] < p[59][1] else p[79:39:-1]  # the upper edge takes the light
        draw.line(side, fill=60, width=1)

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
            lay(px(blade(root, tip, 0.026, -0.10) * (s, 1)))
        for j in range(13):  # the arm feathers hang down in a row
            u = j / 12
            root, a = at(0.08 + 0.52 * u), np.radians(-98 + 40 * u)
            tip = root + (0.24 + 0.13 * u) * np.array((np.cos(a), np.sin(a)))
            lay(px(blade(root, tip, 0.024, -0.08) * (s, 1)))
        for row, (long, broad) in enumerate(((0.15, 0.034), (0.09, 0.034))):  # the coverts over them
            for j in range(18):
                u = j / 17
                root, a = at(0.06 + 0.90 * u), np.radians(-95 + 75 * u)
                lay(px(blade(root, root + long * np.array((np.cos(a), np.sin(a))), broad, -0.05) * (s, 1)))
        u = np.linspace(0, 1, 60)
        spine = np.array([at(v) for v in u])
        out = np.stack([-np.gradient(spine[:, 1]), np.gradient(spine[:, 0])], -1)
        out /= np.hypot(*out.T)[:, None]
        broad = (0.050 - 0.030 * u)[:, None]
        lay(px(np.r_[spine + out * broad, (spine - out * broad)[::-1]] * (s, 1)))
    if not side:
        t = np.linspace(0, 2 * np.pi, 80)
        lay(px(np.stack([0.088 * np.cos(t) * (1 + 0.16 * np.sin(t)), 0.345 + 0.155 * np.sin(t)], -1)), False)  # breast
        for j in range(11):  # the tail, a fan
            a = np.radians(-90 + 6.4 * (j - 5))
            lay(px(blade((0.006 * (j - 5), 0.30), (0.31 * np.cos(a) * 1.1, 0.30 + 0.25 * np.sin(a)), 0.024, 0.0)))
        t = np.linspace(0, 1, 30)
        lay(px(np.r_[np.c_[-0.140 + 0.072 * t**0.6, 0.44 + 0.28 * t], np.c_[0.070 + 0.080 * t**2, 0.76 - 0.32 * t]]), False)  # the neck
        # the head, turned to its right and bent down to the road: crown, brow, the long hook of the beak, throat
        head = [(0.055, 0.560), (0.050, 0.612), (0.022, 0.648), (-0.018, 0.660), (-0.060, 0.650), (-0.088, 0.630), (-0.122, 0.612), (-0.152, 0.582), (-0.166, 0.544), (-0.160, 0.508), (-0.146, 0.536), (-0.126, 0.556), (-0.098, 0.562), (-0.070, 0.552), (-0.052, 0.530)]
        head = [(0.02 + (x - 0.02) * 1.42, 0.712 + (y - 0.545) * 1.42) for x, y in head]
        lay(px(head))
        if not gold:  # the swarm that circles it: small birds, and at once one knows how large the other is
            pick = np.random.default_rng(31)
            for _ in range(5200):
                mid = np.array((pick.uniform(-1.52, 1.52), pick.uniform(-0.12, 1.45)))
                wide = abs(mid[0])
                hole = 0.34 + 0.30 * min(1.0, wide) ** 1.5 if wide < 0.95 else 0.64 + 1.9 * (wide - 0.95)  # he flies in a hole of their swarm
                much = 1 / (1 + np.exp((mid[1] - hole + 0.20) / 0.075)) * (0.55 + 0.45 * np.sin(5.1 * mid[0] + 3.3 * mid[1]) * np.sin(7.7 * mid[1] - 2.2 * mid[0])) + 0.012
                if pick.random() > much:
                    continue
                near = max(0.0, 0.28 - mid[1])  # the lowest are the nearest to us
                size, tilt, lift = (0.0058 + 0.012 * near) * pick.lognormal(0, 0.42), pick.normal(0.5, 0.8), pick.uniform(-0.25, 0.9)
                ahead, out = np.array((np.cos(tilt), np.sin(tilt))) * size, np.array((-np.sin(tilt), np.cos(tilt))) * size
                up_ = np.array((0, size * lift))
                draw.polygon(px([mid + ahead * 0.75, mid + out * 0.10, mid - ahead * 0.85, mid - out * 0.10]), fill=235)
                for w_ in (-1, 1):
                    knee, tip = mid + w_ * out * 0.75 + ahead * 0.28 + up_ * 0.6, mid + w_ * out * 1.75 - ahead * 0.25 + up_
                    draw.polygon(px([mid + ahead * 0.35, knee, tip, mid + w_ * out * 0.7 - ahead * 0.12 + up_ * 0.5, mid - ahead * 0.20]), fill=235)
    return np.asarray(sheet.resize((w, h), Image.LANCZOS), np.float32) / 255


ARCS = (  # what comes after the first strike: degrees to the right and up, thickness. Sideways over the whole sky, then from wing to wing, then low
    (((-66, 26), (-33, 41), 3.4), ((66, 50), (31, 36), 3.8), ((-58, 52), (-35, 44), 2.2), ((52, 30), (36, 41), 2.4)),
    (((-35, 50), (1, 47), 1.9), ((1, 47), (35, 50), 1.9), ((-40, 41), (-30, 24), 1.5), ((40, 41), (27, 23), 1.6), ((-9, 44), (-26, 36), 1.3), ((9, 40), (24, 33), 1.3)),
    (((-64, 15), (-22, 9), 2.6), ((64, 13), (19, 10), 2.8), ((-30, 27), (-52, 7), 2.0), ((33, 25), (55, 6), 2.0)),
)


def strokes(w: int, h: int, paths=(((21, 56), (37, 1.5), 4.6), ((-17, 54), (-43, 1.5), 3.2), ((2, 58), (21, 52), 2.2), ((-4, 60), (-38, 50), 2.0)), seed=58) -> np.ndarray:
    """Lightning: a way that breaks at each half again (midpoint displacement) and throws off thinner arms that never come back."""
    pick = np.random.default_rng(seed)
    knots = np.zeros((h, w), np.float32)
    k = 2
    sheet = Image.new("L", (w * k, h * k))
    draw = ImageDraw.Draw(sheet)
    px = lambda p: ((WIDE / 2 + p[0]) / WIDE * w * k, (HIGH - p[1]) / (HIGH - LOW) * h * k)  # noqa: E731

    def way(a, b, rough):
        p = [np.array(a, float), np.array(b, float)]
        while np.hypot(*(p[1] - p[0])) > 0.22:
            q = []
            for u, v in zip(p, p[1:], strict=False):
                d = v - u
                q += [u, (u + v) / 2 + np.array((-d[1], d[0])) * pick.normal(0, rough * min(1.0, 0.35 + np.hypot(*d) / 9))]  # wide swings, calm in the small
            p = [*q, p[-1]]
        return p

    def bolt(a, b, thick, rough=0.17, depth=0):
        p = way(a, b, rough)
        for n, (u, v) in enumerate(zip(p, p[1:], strict=False)):
            fade = 1 - (0.25 if depth == 0 else 0.85) * n / len(p)
            draw.line([px(u), px(v)], fill=round(255 * fade * 0.62**depth), width=max(1, round(thick * fade * w * k / 2900)))
            if depth < 1 and pick.random() < 0.011:  # where it bends it is hotter: a knot
                i, j = int((HIGH - u[1]) / (HIGH - LOW) * h), int((WIDE / 2 + u[0]) / WIDE * w)
                if 0 <= i < h and 0 <= j < w:
                    knots[i, j] += pick.uniform(0.15, 0.55) * thick / 3
            if depth < 3 and pick.random() < (0.013, 0.010, 0.010)[depth]:
                d = np.array(b, float) - np.array(a, float)
                turn = pick.choice((-1, 1)) * pick.uniform(0.35, 1.0)
                c, s = np.cos(turn), np.sin(turn)
                arm = np.array((c * d[0] - s * d[1], s * d[0] + c * d[1])) * pick.uniform(0.25, 0.75) * 0.8**depth
                bolt(v, v + arm, thick * 0.5, rough * 1.1, depth + 1)

    for a, b, thick in paths:
        bolt(a, b, thick)
    sharp = np.asarray(sheet.resize((w, h), Image.LANCZOS), np.float32) / 255
    sharp = sharp + gaussian_filter(knots, w / 1300) * 60 + gaussian_filter(knots, w / 420) * 170
    return sharp + 1.6 * gaussian_filter(sharp, w / 900) + 2.6 * gaussian_filter(sharp, w / 260) + 5.0 * gaussian_filter(sharp, w / 70)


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
    face = 0.96 * np.exp(-(((side + 2) / 10.0) ** 2 + ((up - 25) / 11.0) ** 2) ** 2)  # a hole in the cloud before its head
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
    out, old = {}, data / "skies" / "storm.exr"
    if "--gold" in sys.argv:
        had = next(iter(OpenEXR.File(str(old)).channels().values())).pixels
        out = {"wing": had[..., 0], "bird": had[..., 1]}
    for name, side, where, wide in () if out else (("wing", -1, (-20, 30), 16.0), ("bird", 0, (2, 33), 30.0)):
        shape = map_coordinates(bird(w, h, side), at, order=1)
        shape = 0.7 * gaussian_filter(shape, w / 1500) + 0.3 * gaussian_filter(shape, w / 260)
        seen = flash(shape, cloud, fold, where, wide, 0.62) * fade * (0.45 + 1.0 * fold)
        out[name] = (seen / np.percentile(seen, 99.2)).astype(np.float16)
    # Gold: the light stands behind it, so each feather burns at its edge, most towards the light, and it is broken by the cloud before it.
    lines = map_coordinates(bird(w, h, gold=True), [y + w * 0.0011 * torn[0], x + w * 0.0011 * torn[1]], order=1)
    side = np.linspace(-WIDE / 2, WIDE / 2, w, dtype=np.float32)[None]
    near = 0.10 + 1.0 / (1 + ((side + 25) / 17) ** 2 + ((up - 36) / 17) ** 2)  # one wing takes the light, the other stays dark: that makes the gold strong
    veil = np.clip(0.10 + 1.25 * fold + 0.35 * torn[0], 0.03, 1.5)  # cloud lies before him
    glow = 1.0 * lines + 0.12 * gaussian_filter(lines, w / 130)
    out["gold"] = (glow * near * veil * fade / np.percentile(glow * near * veil, 99.6)).astype(np.float16)
    bodies = gaussian_filter(map_coordinates(bird(w, h), at, order=1), w / 1500)
    out["bolt"] = (strokes(w, h) * (1 - 0.97 * np.clip(bodies, 0, 1)) * np.clip(0.35 + 0.9 * fold + 0.25 * torn[1], 0.15, 1.4)).astype(np.float16)
    veil_ = (1 - 0.90 * np.clip(bodies, 0, 1)) * np.clip(0.45 + 0.8 * fold + 0.2 * torn[1], 0.2, 1.4)
    more = [(strokes(w, h, paths, seed) * (veil_ if k != 1 else np.clip(veil_ + 0.5, 0, 1.3))).astype(np.float16) for k, (paths, seed) in enumerate(zip(ARCS, (71, 83, 97), strict=True))]
    OpenEXR.File({"type": OpenEXR.scanlineimage, "compression": OpenEXR.DWAA_COMPRESSION}, {"RGB": np.stack(more, -1)}).write(str(data / "skies" / "arcs.exr"))
    OpenEXR.File({"type": OpenEXR.scanlineimage, "compression": OpenEXR.DWAA_COMPRESSION}, {"RGBA": np.stack([out["wing"], out["bird"], out["gold"], out["bolt"]], -1)}).write(str(data / "skies" / "storm.exr"))
    for name, v in out.items():
        Image.fromarray(np.uint8(np.clip(v.astype(np.float32), 0, 1) ** (1 / 2.2) * 255)).resize((1400, round(1400 * h / w))).save(data.parent / "out" / f"storm-{name}.png")


if __name__ == "__main__":
    main()
