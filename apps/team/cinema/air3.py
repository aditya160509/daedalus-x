"""Puts air, lens, colour, bars and grain on a raw picture. numpy only; the whole film again in an hour, without Blender.

python apps/team/cinema/air3.py <out folder> <shot folder or picture .exr> ...      (numpy, scipy, pillow, OpenEXR)

Order (F10 of the build book): mist by depth, glow of lamps in it, rays, water on the lens, glow of the lens, fringes, corners,
exposure, look, grain, bars. The way to put air on afterwards is that of First Tracks by Robin Witzner (MIT), the drops on the
lens that of Window Seat by elcronos (MIT), both written anew.
"""

import json
import sys
from pathlib import Path

import numpy as np
import OpenEXR
from PIL import Image
from finish import star
from scipy.ndimage import gaussian_filter, map_coordinates, median_filter, zoom

SLICES = 26
WET_LENS = {"race_a": 26, "race_b": 60, }  # the visor in `race_f` has real water: `visor()`  # drops on the glass
OPEN = ("reach", "dive", "rage", "out", "over", "down", "grid", "stop", "into", "race", "lights", "wings", "crest", "last")  # full screen; the others have bars
MIST = {"reach": 0.55, "race_q": 0.13, "race_r": 0.085, "race_s": 0.10, "dive": 0.045, "race_k": 0.085, "race_m": 0.045, "race_n": 0.14, "race_a": 0.8, "race_b": 1.3, "race_c": 0.13, "race_0": 0.16, "tunnel": 1.0, "rage": 1.0, "n_door": 0.13, "race_d": 0.045, "race_e": 0.065, "race_f": 0.36, "race_g": 0.12, "race_h": 0.070, "race_i": 0.45, "race_j": 0.30, "out": 1.0, "down": 0.8, "grid": 1.0, "stop": 0.9, "into": 0.6}
COLOUR = {  # mist in the light, mist in the shade
    "race": ((1.55, 0.88, 0.40), (0.150, 0.168, 0.200)),
    "reach": ((1.9, 0.95, 0.50), (0.34, 0.25, 0.25)),
}


def read(file: Path) -> dict[str, np.ndarray]:
    """The layers of a raw picture: light, depth."""
    with OpenEXR.File(str(file), separate_channels=True) as raw:  # every pass is a part of its own
        c = {name: np.asarray(channel.pixels, np.float32) for part in raw.parts for name, channel in part.channels.items()}
    light = np.stack([next(v for n, v in c.items() if n.endswith(f"Combined.{k}")) for k in "RGB"], -1)
    deep = next(v for n, v in c.items() if ".Depth." in n or n.endswith((".Z.Z", "Depth.Z")))
    car = next((v for n, v in c.items() if n.endswith(("car.X", "car.V")) or ".car." in n or n == "car"), None)
    return {"light": np.nan_to_num(light).clip(0, 400), "deep": deep} | ({"car": np.clip(car, 0, 1)} if car is not None else {})

def noise(shape, cells: int, seed: int) -> np.ndarray:
    small = np.random.default_rng(seed).standard_normal((cells * shape[0] // shape[1] + 2, cells + 2))
    return zoom(small, (shape[0] / small.shape[0], shape[1] / small.shape[1]), order=3)[: shape[0], : shape[1]]


def clean(light, deep, side, shot, car):
    """Mist round a thing that moves: the picture is misted twice, once with the depth of the land and once with the depth of our
    car alone, and the soft mask of the car puts them together. So no drop before it and no blurred edge can eat into it."""
    if car is None or car.max() < 0.5:
        return misted(light, deep, side, shot)
    hard = (car > 0.85).astype(np.float32)
    size = light.shape[1] / 90
    share = gaussian_filter(hard, size) + 1e-4
    log = np.log(np.clip(deep, 0.05, 1e4))
    own = np.exp(gaussian_filter(np.where(hard > 0, log, 0), size) / share)
    far = np.median(deep[hard > 0]) if hard.any() else 1e4
    own = np.where(share > 0.01, own, far)
    land = np.where(car > 0.02, np.maximum(deep, far * 1.02), deep)  # behind it, what one would see without it
    a = car[..., None]
    return misted(light, land.astype(np.float32), side, shot) * (1 - a) + misted(light, own.astype(np.float32), side, shot) * a


def misted(light: np.ndarray, deep: np.ndarray, side: dict, shot: str) -> np.ndarray:
    """The fine spray as 26 sheets one behind the other: what is before a thing covers it, what is behind does not."""
    much = MIST.get(shot, 0.0)
    if not much or "mist" not in side or not len(side["mist"]):
        return light
    high, wide = deep.shape
    h, w = high // 4, wide // 4
    eye, turn, lens = side["eye"], side["turn"], float(side["lens"])
    p = (side["mist"][:, :3] - eye) @ turn
    far = -p[:, 2]
    ok = far > {"race_e": 1.7, "race_c": 2.0, "race_b": 2.5, "race_f": 2.2, "race_i": 3.0, "race_j": 8.5, "race_s": 9.0}.get(shot, 0.6)  # what is nearer would only be a veil
    p, far, size, mass = p[ok], far[ok], side["mist"][ok, 3], side["mist"][ok, 4]
    scale = lens / 36 * w
    x, y = p[:, 0] / far * scale + w / 2, h / 2 - p[:, 1] / far * scale
    edges = np.geomspace(0.45, 160, SLICES + 1)
    which = np.clip(np.searchsorted(edges, far) - 1, 0, SLICES - 1)
    sun = (side["sun"] @ turn) if "sun" in side else np.array((0, 0, -1.0))
    u, v = (np.arange(w) - w / 2) / scale, (h / 2 - np.arange(h)) / scale
    ray = np.stack([np.broadcast_to(u, (h, w)), np.broadcast_to(v[:, None], (h, w)), -np.ones((h, w))], -1)
    ray /= np.linalg.norm(ray, axis=-1, keepdims=True)
    toward = np.clip(ray @ sun, -1, 1)
    lit, shade = COLOUR.get(shot, COLOUR["race"])
    phase = 0.045 + 0.60 * np.maximum(0, toward) ** 3 + 2.6 * np.maximum(0, toward) ** 26
    wall = median_filter(np.minimum(deep, 1e4), size=9 if wide < 1200 else 17).astype(np.float32)  # single drops are no wall for the mist
    wall = np.exp(gaussian_filter(np.log(np.maximum(wall, 0.05)), wide / 960 * 2.6))  # nor is the edge of a moving thing sharp
    grow = lambda a: zoom(a.astype(np.float32), (high / h, wide / w) + (1,) * (a.ndim - 2), order=1)  # noqa: E731
    close = gaussian_filter(median_filter((deep < 1.7).astype(np.float32), size=max(9, wide // 74)), wide / 480)  # what is at the lens stands before all mist
    clear, glow = np.ones((high, wide), np.float32), np.zeros((high, wide, 3), np.float32)
    lamps = side.get("lights", np.zeros((0, 4)))
    places = [((q[:3] - eye) @ turn, q[3]) for q in lamps]
    torn = np.exp(0.26 * noise((h, w), 9, 5) + 0.13 * noise((h, w), 23, 6))
    if shot in ("race_i", "race_h"):  # torn by the wind, no cotton
        torn = torn * np.exp(0.22 * noise((h, w), 15, 8) + 0.12 * noise((h, w), 40, 9)) * 0.7
    above = np.zeros((h, w))
    for i in range(SLICES):
        here = which == i
        if not here.any():
            continue
        middle = (edges[i] * edges[i + 1]) ** 0.5
        sheet = np.zeros((h + 80, w + 160))
        a, b = np.round(x[here]).astype(int) + 80, np.round(y[here]).astype(int) + 40
        inside = (a >= 0) & (a < w + 160) & (b >= 0) & (b < h + 80)
        soft = float(np.median(size[here])) / middle * scale
        np.add.at(sheet, (b[inside], a[inside]), mass[here][inside] * 26000 / max(1e-3, middle / scale) ** 2 / 1e4)
        sheet = gaussian_filter(sheet, min(70, max(1.0, soft)))[40 : 40 + h, 80 : 80 + w] * torn * much
        cover = grow(1 - np.exp(-sheet))
        cover *= np.clip((wall - edges[i]) / (edges[i + 1] - edges[i]), 0, 1)  # things stand in it, not on it
        deepin = np.exp(-above * 0.55)  # what lies behind much mist gets less sun
        colour = np.array(lit) * (phase * deepin)[..., None] + np.array(shade)
        for q, on in places:
            if q[2] > -0.2:
                continue
            d2 = (u[None] * middle - q[0]) ** 2 + (v[:, None] * middle - q[1]) ** 2 + (middle + q[2]) ** 2
            colour = colour + np.array((2.6, 0.06, 0.025)) * (on * ({"race_f": 0.035, "race_g": 0.016, "race_s": 0.05}.get(shot, 0.07)) / (0.05 + d2))[..., None]
        if shot == "race_f":  # only there something stands at the lens
            cover *= 1 - close
        glow += (clear * cover)[..., None] * grow(colour)
        clear = clear * (1 - cover)
        above += sheet
    return light * clear[..., None] + glow


def rays(light: np.ndarray, side: dict, strong: float) -> np.ndarray:
    """Light that streams past what stands before the sun."""
    if "sun" not in side or strong <= 0:
        return light
    s = side["sun"] @ side["turn"]
    if s[2] > -0.15:
        return light
    high, wide, _ = light.shape
    scale = float(side["lens"]) / 36 * wide
    cx, cy = s[0] / -s[2] * scale + wide / 2, high / 2 - s[1] / -s[2] * scale
    if not (-0.4 * wide < cx < 1.4 * wide and -0.5 * high < cy < 1.5 * high):
        return light
    k = 4
    small = np.clip(light[: high // k * k, : wide // k * k].reshape(high // k, k, wide // k, k, 3).mean((1, 3)) - 1.6, 0, 12)
    y, x = np.mgrid[0 : small.shape[0], 0 : small.shape[1]].astype(float)
    small *= np.exp(-((np.hypot(x - cx / k, y - cy / k) / (0.07 * small.shape[1])) ** 2))[..., None]  # from the sun alone, not from every bright cloud
    total = np.zeros_like(small)
    for i in range(40):
        u = 1 - 0.55 * i / 40
        at = [cy / k + (y - cy / k) * u, cx / k + (x - cx / k) * u]
        for c in range(3):
            total[..., c] += map_coordinates(small[..., c], at, order=1, mode="constant") * 0.95**i
    return light + strong * zoom(total / 17, (high / small.shape[0], wide / small.shape[1], 1), order=1)


def wet_lens(light: np.ndarray, shot: str, frame: int) -> np.ndarray:
    """Drops on the front glass: in each the world stands on its head. The wind moves them on, in jerks."""
    count = WET_LENS.get(shot, 0)
    if not count:
        return light
    high, wide, _ = light.shape
    pick = np.random.default_rng(len(shot) * 7 + ord(shot[-1]))
    y, x = np.mgrid[0:high, 0:wide].astype(np.float32)
    sx, sy, edge = x.copy(), y.copy(), np.zeros((high, wide), np.float32)
    blurred = gaussian_filter(light, (wide * 0.004, wide * 0.004, 0))
    for _ in range(count):
        a, b, r = pick.uniform(0, 1), pick.uniform(0, 1), 0.0035 + 0.013 * pick.random() ** 2.4
        begin, go = pick.uniform(-30, 40), pick.uniform(0.0, 0.006)
        if frame < begin:
            continue
        steps = np.floor((frame - begin) / pick.uniform(3, 9))
        cx, cy = (a + (a - 0.5) * go * steps) * wide, (b + (b - 0.62) * go * steps) * high
        size = r * wide
        x0, x1, y0, y1 = (int(max(0, cx - 1.3 * size)), int(min(wide, cx + 1.3 * size + 1)), int(max(0, cy - 1.3 * size)), int(min(high, cy + 1.3 * size + 1)))
        if x0 >= x1 or y0 >= y1:
            continue
        u, v = (x[y0:y1, x0:x1] - cx) / size, (y[y0:y1, x0:x1] - cy) / size
        turn = np.arctan2(v, u)
        d = np.hypot(u, v) * (1 + 0.10 * np.sin(2 * turn + 9 * a) + 0.06 * np.sin(3 * turn + 9 * b))
        inside = np.clip((1 - d) * size / 2.5, 0, 1)
        bend = 9.0 * size * np.minimum(1, d) ** 1.2
        sx[y0:y1, x0:x1] = np.where(inside > 0, cx - u * bend, sx[y0:y1, x0:x1])
        sy[y0:y1, x0:x1] = np.where(inside > 0, cy - v * bend * 0.8, sy[y0:y1, x0:x1])
        edge[y0:y1, x0:x1] = np.maximum(edge[y0:y1, x0:x1], np.where(inside > 0, 0.80 + 0.24 * np.clip(-v, -1, 1), 0))
    bent = np.stack([map_coordinates(blurred[..., c], [sy, sx], order=1, mode="reflect") for c in range(3)], -1)
    share = gaussian_filter((edge > 0).astype(np.float32), 0.0007 * wide)[..., None] * 0.9
    edge = np.where(edge > 0, edge, 0.9)
    return light * (1 - share) + bent * edge[..., None] * share


def visor(light: np.ndarray, frame: int) -> np.ndarray:
    """Water on his visor: RallyBench's rain solver (drops that hold, gather, run and are torn off by the wind), calculated for
    our speed by `film-work/visor.py`. Each drop is a lens: its slope says from where its light comes. It sits far too near to be sharp."""
    file = next((p for p in (Path(__file__).parents[3] / "film-work" / "data" / "visor.npz", Path(__file__).parents[3] / "film-data" / "visor.npz") if p.exists()), None)
    if not file:
        return light
    water = np.load(file)["rain"]
    water = water[min(frame, len(water) - 1)].astype(np.float32) / 127
    water = water[::-1] * np.array((1, -1, 1), np.float32)  # at 285 km/h it does not run down: the wind pushes it up over the helmet
    high, wide, _ = light.shape
    h, w, _ = water.shape
    part = water[int(h * 0.34) : int(h * 0.34) + int(w * 0.26 * high / wide), int(w * 0.38) : int(w * 0.64)]
    grow = np.stack([zoom(part[..., c], (high / part.shape[0], wide / part.shape[1]), order=1)[:high, :wide] for c in range(3)], -1)
    grow = gaussian_filter(grow, (wide / 420, wide / 420, 0))
    gx, gy, deep = grow[..., 0], grow[..., 1], np.clip(grow[..., 2], 0, 1)
    there = np.clip(deep / 0.10, 0, 1)
    y, x = np.mgrid[0:high, 0:wide].astype(np.float32)
    at = [np.clip(y - gy * wide * 0.16, 0, high - 1), np.clip(x - gx * wide * 0.16, 0, wide - 1)]
    soft = gaussian_filter(light, (wide * 0.003, wide * 0.003, 0))
    bent = np.stack([map_coordinates(soft[..., c], at, order=1, mode="reflect") for c in range(3)], -1)
    steep = np.clip(np.hypot(gx, gy) * 1.2, 0, 1)
    shine = np.clip(-gy * 1.4 - 0.25, 0, 1) ** 2  # the sky, caught in the upper edge
    bent = bent * (1 - 0.55 * steep**2)[..., None] + shine[..., None] * np.percentile(light, 90) * 0.7
    return light * (1 - there[..., None]) + bent * there[..., None]


def glass(light: np.ndarray) -> np.ndarray:
    """What strays in the lens, a fringe of a hair at the corners, and corners a third of a stop darker."""
    high, wide, _ = light.shape
    strong = np.minimum(light, 48)
    out = light * (1 - 0.088)
    for far, much in ((0.0022, 0.05), (0.010, 0.024), (0.045, 0.014)):
        k = max(1, int(far * wide / 4))
        small = strong[: high // k * k, : wide // k * k].reshape(high // k, k, wide // k, k, 3).mean((1, 3))
        soft = gaussian_filter(small, (far * wide / k, far * wide / k, 0))
        out += much * zoom(soft, (high / small.shape[0], wide / small.shape[1], 1), order=1)
    hot = np.maximum(strong.mean(2) - 0.9, 0)
    out += 0.014 * gaussian_filter(hot, 0.0035 * wide)[..., None] * (1.0, 0.24, 0.07)
    y, x = np.mgrid[0:high, 0:wide].astype(np.float32)
    dy, dx = y - high / 2, x - wide / 2
    far = (dx**2 + dy**2) / (wide / 2) ** 2
    for c, side in ((0, -1), (2, 1)):
        k = side * 0.00055 * far
        out[..., c] = map_coordinates(out[..., c], (y + dy * k, x + dx * k), order=1, mode="nearest")
    return out * (1 - 0.20 * np.clip(far, 0, 1.3)[..., None] ** 1.3)


# AgX as Blender has it ("Medium High Contrast"), as a formula: base log curve after Troy Sobotka, fitted by Benjamin Wrensch (MIT).
INTO = np.array(((0.842479062253094, 0.0784335999999992, 0.0792237451477643), (0.0423282422610123, 0.878468636469772, 0.0791661274605434), (0.0423756549057051, 0.0784336, 0.879142973793104)))
BACK = np.linalg.inv(INTO)


def look(light: np.ndarray, warm=1.0) -> np.ndarray:
    v = np.clip(np.log2(np.maximum(light @ INTO.T, 1e-10)), -12.47393, 4.026069)
    v = (v + 12.47393) / 16.5
    x2, x4 = v * v, (v * v) ** 2
    v = 15.5 * x4 * x2 - 40.14 * x4 * v + 31.96 * x4 - 6.868 * x2 * v + 0.4298 * x2 + 0.1191 * v - 0.00232
    v = np.clip(v, 0, 1)
    grey = v @ np.array((0.2126, 0.7152, 0.0722))
    v = np.clip(v, 0, 1) ** 1.14  # the contrast of the look
    v = grey[..., None] ** 1.14 + (v - grey[..., None] ** 1.14) * 1.22
    shown = np.clip(v @ BACK.T, 0, 1)
    tone = shown.mean(-1, keepdims=True)
    return np.clip(shown * ((1 - tone) * np.array((0.985, 1.0, 1.035)) + tone * np.array((1.018, 1.0, 0.975))) ** warm, 0, 1)


# How much of its colour each hue keeps, by degrees round the wheel. Measured against 98 pictures of two real films of Formula 1
# (`photostats.py` of NVIDIA): their mean is 0.17, ours was 0.21 to 0.50. The world is quiet, and what is gold or red may speak.
KEEPS = ((0, 0.92), (22, 0.94), (40, 1.0), (52, 0.95), (64, 0.66), (90, 0.50), (140, 0.46), (180, 0.44), (210, 0.42), (240, 0.44), (285, 0.56), (325, 0.78), (360, 0.92))
WARM_SHOTS = {"dive": 0.5, "race_k": 0.55, "race_m": 0.45, "race_q": 0.6, "race_r": 0.6, "race_e": 0.7, "race_f": 0.7, "race_g": 0.85, "race_s": 0.35, "reach": 0.9, "race_j": 1.0, "wings": 1.0, "crest": 1.0, "last": 1.0, "race_h": 0.5}  # the evening that he loves keeps its colours


def falling(light: np.ndarray, deep: np.ndarray, side: dict) -> np.ndarray:
    """Rain as the lens sees it: drops of one to three millimetres that fall with eight metres a second in gusts of wind. What is
    seen of each is the way it goes past the lens while the shutter is open. It has no light of its own: it is a small lens that
    shows the bright sky upside down, so before a dark wood one sees it and before a white sky not."""
    if "rain" not in side or "eye" not in side or side["rain"][5] <= 0:
        return light
    gx, gy, gz, pace, clock, much = (float(v) for v in side["rain"])
    high, wide, _ = light.shape
    eye, turn, scale = side["eye"], side["turn"], float(side["lens"]) / 36 * wide
    pick, box = np.random.default_rng(77), np.array((26.0, 26.0, 20.0)) * np.clip(float(side["lens"]) / 45, 1, 4)  # a long lens looks through more of it
    n = int(15000 * much * np.clip(float(side["lens"]) / 45, 1, 4) ** 1.6)
    home, wind = pick.random((n, 3)) * box, np.array((2.6, -1.9, 0.0))
    size = np.clip(pick.lognormal(0.2, 0.42, n), 0.5, 3.2)  # mm
    fall = np.c_[np.tile(wind, (n, 1)) * (1 + 0.25 * pick.normal(size=(n, 1))), -3.4 * size**0.62 - 1.6][:, [0, 1, 3]]
    at = (home + fall * clock - eye) % box - box / 2  # the box goes with the lens, each drop stays where it is in the world
    rush = (fall - np.array((gx, gy, gz)) / max(pace, 0.05) * (pace > 0.05)) * pace  # against the lens, in metres a second
    a, b = at @ turn, (at + rush * (0.5 / 24)) @ turn
    ok = (a[:, 2] < -0.55) & (b[:, 2] < -0.55) & (a[:, 2] > -13 * np.clip(float(side["lens"]) / 45, 1, 4))
    a, b, size = a[ok], b[ok], size[ok]
    px = lambda p: (p[:, 0] / -p[:, 2] * scale + wide / 2, high / 2 - p[:, 1] / -p[:, 2] * scale)  # noqa: E731
    (x0, y0), (x1, y1) = px(a), px(b)
    long = np.hypot(x1 - x0, y1 - y0)
    seen = (np.maximum(x0, x1) > 0) & (np.minimum(x0, x1) < wide) & (np.maximum(y0, y1) > 0) & (np.minimum(y0, y1) < high) & (long < wide * 1.5)
    sheet = np.zeros((high, wide), np.float32)
    far = -(a[:, 2] + b[:, 2]) / 2
    broad = size * 1e-3 / far * scale  # its width in pixels, mostly much less than one
    # What one sees of a streak: the thinner and the faster, the fainter, but by the root only, for it is a lens that burns bright
    strong = 0.62 * np.clip(broad * 1920 / wide, 0.05, 1.6) ** 0.75 * (26.0 / (26.0 + long * 1920 / wide)) ** 0.95
    steps = 200
    for u in (np.arange(steps) + pick.random()) / steps:
        x, y = (x0 + (x1 - x0) * u)[seen], (y0 + (y1 - y0) * u)[seen]
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        inside = (i >= 0) & (i < wide - 1) & (j >= 0) & (j < high - 1)
        i, j, fx, fy = i[inside], j[inside], (x - np.floor(x))[inside], (y - np.floor(y))[inside]
        part = (strong * np.maximum(long, 1.0) / steps * np.sin(np.pi * (0.08 + 0.84 * u)))[seen][inside] * (deep[j, i] > far[seen][inside])
        for di, dj, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            np.add.at(sheet, (j + dj, i + di), part * w)
    sheet = np.clip(gaussian_filter(sheet, 0.55 * wide / 1920), 0, 0.6)[..., None]
    sky = np.percentile(light[: high // 2 : 6, ::6].reshape(-1, 3), 82, axis=0)
    behind = gaussian_filter(light, (wide / 60, wide / 60, 0))
    shows = 0.75 * sky + 0.45 * np.maximum(behind, 0.5 * sky)
    return light * (1 - 0.8 * sheet) + shows * sheet


# What the light meter (`farm/meter.py`) found too flat: how far lights go to warm and shadows to cold, and how much contrast more.
KEYED = {"race_j": (0.0, 0.22), "race_s": (0.45, 0.34), "race_k": (1.0, 0.85), "race_e": (0.9, 0.55), "race_q": (0.8, 0.35), "race_m": (0.5, 0.40), "race_r": (0.5, 0.35), "race_g": (0.6, 0.45), "dive": (0.6, 0.34), "race_f": (0.5, 0.30)}
VIVID = {"dive": 0.7, "race_k": 1.0, "race_e": 1.1, "race_g": 0.9, "race_q": 0.8, "race_r": 0.7, "race_f": 0.9, "race_m": 0.45, "race_s": 0.3}  # only what is warm gets more colour


def keyed(shown: np.ndarray, shot: str) -> np.ndarray:
    """Warm light over cold shadow, as tungsten beside daylight; brightness stays, only colour and contrast move."""
    if shot not in KEYED:
        return shown
    split, hard = KEYED[shot]
    lum = np.clip(shown @ np.array((0.2126, 0.7152, 0.0722)), 1e-4, 1)[..., None]
    low, high = np.clip(1 - lum / 0.42, 0, 1) ** 1.2, np.clip((lum - 0.38) / 0.45, 0, 1)
    tint = 1 + split * (low * np.array((-0.16, -0.01, 0.17)) + high * np.array((0.075, 0.012, -0.13)))
    tint /= (tint @ np.array((0.2126, 0.7152, 0.0722)))[..., None]
    middle = 0.40  # the bend of the curve: what is darker falls, what is brighter rises
    bent = np.where(lum < middle, middle * (lum / middle) ** (1 + hard), 1 - (1 - middle) * ((1 - lum) / (1 - middle)) ** (1 + 0.7 * hard))
    out = shown * tint * bent / lum
    warm = np.clip((out[..., :1] - out[..., 2:]) / 0.10, 0, 1) * np.clip(1.25 - lum, 0, 1)
    grey = (out @ np.array((0.2126, 0.7152, 0.0722)))[..., None]
    out = grey + (out - grey) * (1 + VIVID.get(shot, 0.0) * warm)
    return np.clip(out, 0, 1)


def graded(shown: np.ndarray, shot: str) -> np.ndarray:
    """The print: each hue for itself, a toe that never closes, cool in the shadow, a breath of cream in the light."""
    if not shot.startswith(("race", "dive", "wings", "crest", "reach")):
        return shown
    keep = WARM_SHOTS.get(shot, 0.0)
    top, low_ = shown.max(-1), shown.min(-1)
    span = np.maximum(top - low_, 1e-6)
    red, green, blue = shown[..., 0], shown[..., 1], shown[..., 2]
    hue = np.where(top == red, ((green - blue) / span) % 6, np.where(top == green, (blue - red) / span + 2, (red - green) / span + 4)) * 60
    much = np.interp(hue, *zip(*KEEPS, strict=True))
    much = much + (1 - much) * 0.72 * keep
    much = gaussian_filter(much, shown.shape[1] / 640)[..., None]  # no edge between two hues
    grey = (shown @ np.array((0.2126, 0.7152, 0.0722)))[..., None]
    out = grey + (shown - grey) * much
    tone = grey[..., 0:1]
    out = (out - 0.030 * (1 - keep)) / (1 - 0.030 * (1 - keep))
    toe = 0.010 * (1 - keep)  # black of a print
    # Contrast of a print, measured at the same films: half tones apart, and the brightest hundredth at 0.87
    bite = 0.34 * (1 - 0.7 * keep)
    lum = np.clip(grey, 1e-4, 1)
    bent = lum + bite * lum * (1 - lum) * (2 * lum - 0.62) * 1.55
    out = out * (np.clip(bent, 0, 1) / lum)
    out = toe + out * (1 - toe)
    split = np.array((-0.006, 0.0005, 0.005)) * np.clip(1 - 2.2 * tone, 0, 1) + np.array((0.008, 0.004, -0.008)) * np.clip(2 * tone - 1, 0, 1)
    return np.clip(out + split * (1 - 0.5 * keep), 0, 1)


def grain(shown: np.ndarray, seed: int) -> np.ndarray:
    high, wide, _ = shown.shape
    pick = np.random.default_rng(seed)
    one, three = pick.standard_normal((high, wide, 1), np.float32), pick.standard_normal((high, wide, 3), np.float32)
    n = gaussian_filter(0.8 * one + 0.35 * three, (0.5 * wide / 1920, 0.5 * wide / 1920, 0))
    n /= n.std()
    tone = shown.mean(-1, keepdims=True)
    return np.clip(shown + 0.011 * (tone * (1.1 - tone) + 0.012) * n, 0, 1)


def bars(shown: np.ndarray, shot: str, f: int) -> np.ndarray:
    """Narrow inside, wide outside. At the door they slide away, at the desk they come back."""
    closed = 0.0 if shot.startswith(OPEN) else 1.0
    if shot == "door":
        closed = 1 - ease((f - 24) / 20)
    if shot == "paper":
        closed = ease((f - 8) / 30)
    if shot == "reach":
        closed = ease((f - 106) / 34)
    if shot == "dive":  # narrow like the garage, then the land tears it open; on the way into the watch it closes again
        closed = max(1 - ease(f / 16), ease((f - 298) / 36))
    if shot == "tunnel":  # wide before the race begins
        closed = 1 - ease((f - 163) / 40)
    high, wide, _ = shown.shape
    edge = (high - wide / 2.353) / 2 * closed
    whole = int(edge)
    out = shown.copy()
    out[:whole], out[high - whole :] = 0, 0
    if whole < edge:
        out[whole] *= 1 - (edge - whole)
        out[high - whole - 1] *= 1 - (edge - whole)
    return out


def ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


GAIN = {"race_q": 0.45, "race_r": 0.85, "n_wheel": 0.35, "n_seat": 1.5, "n_half": 0.7, "n_door": 0.6, "built": 0.8, "n_line": 0.5, "race_d": -0.45, "race_f": 0.05, "race_e": 1.0, "race_c": 0.25, "grid": 0.35, "down": 0.3, "g_line": 0.4, "click_off": 1.05, "race_h": 1.15, "race_i": 0.0, "race_j": -1.1, "race_k": 0.75, "race_m": 0.25, "race_n": 0.25}
BLUE = dict.fromkeys(("teeth", "anchor", "balance", "train", "flight"), 0.45)  # how much of the blue behind the gears is taken away  # exposure of a shot in stops, where the eye has to get used to something


def exposure(shot: str, f: int) -> float:
    if shot == "door":
        return 0.5 * ease(f / 12) * (1 - 0.0) - 1.1 * ease((f - 16) / 20)
    if shot == "out":
        return -0.6
    if shot == "race_g":
        return 0.20 + 0.45 * ease((f - 12) / 5) * (1 - 0.6 * ease((f - 20) / 16))
    if shot == "race_s":  # half blind after each flash, and in the silence a little darker
        return 0.12 - 0.30 * ease((f - 20) / 4) * (1 - ease((f - 47) / 4))
    if shot == "stop" and f in (2, 3):
        return (1.5, 0.7)[f - 2]
    if shot == "crest":  # the names go out like embers
        return -7.0 * ease((f - 134) / 14) ** 2
    if shot == "reach":  # and the same evening comes back, with nothing in it but the car
        return 0.55 - 7.0 * (1 - ease((f + 2) / 16)) ** 2
    if shot == "dive":
        return 0.35 + 0.45 * (1 - ease((f - 190) / 50))
    if shot == "feather":
        return -9.0 * ease((f - 170) / 15) ** 2
    if shot == "last":  # it comes out of the dark of the desk, and goes as slowly
        return -7.0 * (1 - ease(f / 30)) ** 2 - 9.0 * ease((f - 130) / 25) ** 2
    return GAIN.get(shot, 0.0)


def finish(file: Path, shot: str, f: int, first: int) -> np.ndarray:
    if shot.startswith("m_"):  # the entrance in liquid gold is developed as the other one
        shot = "n_" + shot[2:]
    raw = read(file)
    side = {k: v for k, v in np.load(file.with_suffix(".npz")).items()} if file.with_suffix(".npz").exists() else {}
    light = clean(raw["light"], raw["deep"], side, shot, raw.get("car"))
    if "veil" in side:  # inside a cloud
        v = float(side["veil"])
        light = light * (1 - v) + v * np.array((1.05, 0.90, 0.76))
    if shot == "race_m":  # a long lens through rain: what is farther than some hundred metres has no edge against the sky
        far = np.clip((raw["deep"] - 220) / 260, 0, 1).astype(np.float32)[..., None]
        big = light.shape[1] / 26
        soft = gaussian_filter(light * far, (big, big * 1.5, 0)) / np.maximum(gaussian_filter(far, (big, big * 1.5, 0)), 1e-3)
        light = light * (1 - far) + soft * far
    if shot == "race_m" and "car" in raw:  # a window of the colourist: our gold stays gold behind the spray of the other two
        here = gaussian_filter(raw["car"], light.shape[1] / 700) * 0.55 * (1 - 0.9 * ease((f - 40) / 8))
        here = here * np.clip((light.mean(-1) / max(1e-4, float(np.percentile(light.mean(-1), 50))) - 0.35) / 0.4, 0, 1)  # rubber stays black
        light = light * (1 + here[..., None] * (np.array((1.10, 0.84, 0.44)) - 1))
    light = falling(light, raw["deep"], side)
    light = rays(light, side, 0.16 if shot.startswith(("race_g", "race_j", "race_h", "out", "over")) else 0.0)
    light = wet_lens(light, shot, f)
    if shot == "race_f":
        light = visor(light, f)
    if shot in BLUE:
        over = np.maximum(0, light[..., 2] - 0.9 * light[..., 0])
        light = light - over[..., None] * np.array((0.0, 0.35, 1.0)) * BLUE[shot]
    if shot == "race_m":  # a long lens through rain is flat; whoever develops it takes the grey out again, most where it is thickest
        lum = np.maximum(light @ np.array((0.2126, 0.7152, 0.0722)), 1e-5)
        floor = float(np.percentile(lum[::8, ::8], 4)) * 0.62 * (1 - 0.55 * ease((f - 30) / 20))
        light = light * (np.maximum(0, lum - floor) / lum)[..., None] * (1.0 + 0.45 * (1 - ease((f - 30) / 20)))  # by brightness alone: no hue moves
        grey = light.mean(-1, keepdims=True)
        light = grey + (light - grey) * (1 - 0.16 * (1 - ease((f - 30) / 20)))
    light = glass(light) * 2 ** exposure(shot, f)
    for u, v, power in side.get("burns", ()):  # the star of December, now in the light itself and not on the picture
        answered = np.zeros_like(light, dtype=np.float64)
        star(answered, float(u), float(v), float(power))
        light = light + (1.1 * answered).astype(light.dtype)
    return bars(grain(keyed(graded(look(light), shot), shot), first + f), shot, f)


def main() -> None:
    out = Path(sys.argv[1])
    for given in map(Path, sys.argv[2:]):
        for file in sorted(given.glob("*.exr")) if given.is_dir() else [given]:
            numbered = file.stem.isdigit()
            shot, f = (file.parent.name, int(file.stem)) if numbered else (file.stem.rsplit("-", 1)[0], None)
            if f is None:  # a single look: its name holds the place in the shot, in thousandths
                import cut

                f = round(int(file.stem.rsplit("-", 1)[1]) / 1000 * (cut.V3.get(shot, (0, 50))[1] - 1))
            to = out / (f"{shot}/{file.stem}.png" if numbered else f"{file.stem}.png")
            to.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(np.uint8(finish(file, shot, f, sum(map(ord, shot)) * 1000) * 255 + 0.5)).save(to)


if __name__ == "__main__":
    main()
