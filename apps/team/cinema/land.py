"""Silverstone as it lies there: ground, track, woods, hedges, stands, houses. From `silverstone.npz` (see `survey.py`).

The map counts x to the east and y to the north, in metres. A shot puts its own origin under the car and turns the land so
that the car drives towards -x, as it does in the garage: `Spot` does both. What is far is a picture on the ground, what is
near the lens is real.
"""

import math
import tempfile
from functools import cache
from pathlib import Path

import bpy
import kit
import metal
import pits
import tarmac
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw
from scipy import sparse
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.optimize import lsq_linear
from scipy.spatial import cKDTree

Image.MAX_IMAGE_PIXELS = None
STEP = 0.5  # metres between two points of the line, and for one pixel of the map
WEST, SOUTH, EAST, NORTH = -1150, -1100, 1350, 1750  # what the map shows, in metres
CELL = 10.0  # metres between two heights
FOLDER = [Path()]
EMPTY: list = []  # places (x, y, radius) where no house may stand: there is the lens, or what it looks at
MORE: list = []  # outlines of stands that the map has forgotten
ROOF = [None]  # the stand that the dive flies over, longer than on the map
LINE = [0.0]  # how strongly the golden line of the film glows on the track
SHINE = [1.0]  # from high above the whole track is one wet ribbon


@cache
def survey() -> dict:
    d = np.load(FOLDER[0] / "silverstone.npz")
    return {k: d[k] for k in d.files}


def things(*kinds: str):
    """Every thing of the map of these kinds: its outline, its height, whether it is closed."""
    d = survey()
    wanted = {list(d["names"]).index(k) for k in kinds}
    for i, kind in enumerate(d["kind"]):
        if kind in wanted:
            yield d["points"][d["starts"][i] : d["starts"][i + 1]], float(d["tall"][i]), bool(d["closed"][i])


def track(s):
    """Place, direction and half widths of the track `s` metres after the start line."""
    line, wide = survey()["line"], survey()["wide"]
    k = np.asarray(s, float) / STEP
    low, share = np.floor(k).astype(int), (k % 1)[..., None]
    n = len(line)
    at = line[low % n] * (1 - share) + line[(low + 1) % n] * share
    way = line[(low + 3) % n, :2] - line[(low - 3) % n, :2]
    way /= np.linalg.norm(way, axis=-1, keepdims=True)
    return at, way, wide[low % n]


@cache
def heights() -> np.ndarray:
    """A grid of heights. The survey knows them along the track; the plain between is as smooth as the real one."""
    line = survey()["line"]
    y, x = np.mgrid[SOUTH:NORTH:CELL, WEST:EAST:CELL]
    far, near = cKDTree(line[::8, :2]).query(np.stack([x, y], -1), k=24)
    share = 1 / (far + 12) ** 2
    z = (line[::8, 2][near] * share).sum(-1) / share.sum(-1)
    return gaussian_filter(z, 1.2)


def height(x, y):
    """The ground at a place of the map, a little lower than the road that lies on it."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    where = np.stack([(y.ravel() - SOUTH) / CELL, (x.ravel() - WEST) / CELL])
    inside = map_coordinates(heights(), where, order=1, mode="nearest").reshape(x.shape)
    out = np.maximum(0, np.hypot(x - 100, y - 325) - 1700) / 1000
    roll = 5 * np.sin(x / 830 + 1) * np.cos(y / 1040) + 3 * np.sin((x + y) / 430)
    return inside - 0.12 + np.minimum(1, out) * roll + 4 * out**1.5


class Spot:
    """Where a shot stands on the map, and how the land is turned for it."""

    def __init__(self, x: float, y: float, heading: float) -> None:
        self.at = np.array((x, y, float(height(x, y)) + 0.12))
        self.turn = Matrix.Rotation(math.radians(90 + heading), 4, "Z")

    def local(self, p) -> np.ndarray:
        return np.asarray(p, float) - self.at

    def place(self, p) -> Vector:
        """A place of the map as a place of the scene."""
        return self.turn @ Vector(self.local(p))

    def way(self, compass: float, up: float) -> Vector:
        """A direction of the map (degrees from north over east, degrees over the horizon) in the scene."""
        a, b = math.radians(compass), math.radians(up)
        return self.turn.to_3x3() @ Vector((math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)))

    def back(self, p) -> np.ndarray:
        """A place of the scene, in metres, as a place of the map."""
        return np.array(self.turn.inverted() @ Vector(p)) + self.at

    def hang(self, o) -> None:
        o.matrix_world = self.turn @ o.matrix_world


# --- the picture on the ground ----------------------------------------------------------------------


def drawn(lines, polygons=()) -> np.ndarray:
    """Lines (points, width in metres) and filled outlines, drawn twice as fine and made smaller: soft edges."""
    k = 1.0 / STEP * 2
    size = (round((EAST - WEST) * k), round((NORTH - SOUTH) * k))
    picture = Image.new("L", size)
    pen = ImageDraw.Draw(picture)

    def put(p):
        return [((x - WEST) * k, (NORTH - y) * k) for x, y in np.asarray(p)[:, :2]]

    for p in polygons:
        if len(p) > 2:
            pen.polygon(put(p), fill=255)
    for p, wide in lines:
        pen.line(put(p), fill=255, width=max(1, round(wide * k)), joint="curve")
    return np.asarray(picture.reduce(2))


@cache
def maps() -> dict[str, Path]:
    """The land as three pictures of half a metre a pixel. Made once on each machine, from the survey alone."""
    folder = Path(tempfile.gettempdir()) / f"garuda-land-{(FOLDER[0] / 'silverstone.npz').stat().st_size}"
    found = {k: folder / f"{k}.png" for k in ("hard", "soft", "grown")}
    if all(f.exists() for f in found.values()):
        return found
    folder.mkdir(exist_ok=True)
    line = survey()["line"]
    loop = np.vstack([line, line[:20]])
    main = drawn([(loop, 14.5)])
    other = drawn([(p, 11) for p, _, _ in things("raceway")], [p for p, _, shut in things("paved", "runway") if shut])
    roads = drawn([(p, 6) for p, _, _ in things("road")] + [(p, 2.5) for p, _, _ in things("way")])
    gravel = drawn([], [p for p, _, shut in things("gravel") if shut])
    wood = drawn([(p, 3) for p, _, _ in things("hedge")], [p for p, _, shut in things("wood") if shut])
    houses = drawn([], [p for p, _, shut in things("house", "stand") if shut])
    # How far it is to the track: the verge is mown in stripes that follow it, asphalt runs off beside the bends.
    far = distance_transform_edt(main < 128) * STEP
    _, bend = bends()
    k = cKDTree(line[::4, :2])
    y, x = np.mgrid[NORTH - 2 : SOUTH - 2 : -4, WEST + 2 : EAST + 2 : 4]
    near = k.query(np.stack([x, y], -1))[1]
    sharp = gaussian_filter(np.abs(bend[::4])[near], 3)
    sharp = np.asarray(Image.fromarray(np.float32(sharp)).resize(main.shape[::-1], Image.BILINEAR))
    runoff = np.clip((2 + 15 * np.clip(sharp / 0.008, 0, 1) - far) / 1.5, 0, 1) * 255
    fields = np.zeros(main.shape, np.uint8)
    pen = Image.fromarray(fields)
    draw = ImageDraw.Draw(pen)
    pick = np.random.default_rng(2)
    for p, _, shut in things("field", "grass"):
        if shut:
            draw.polygon([((a - WEST) / STEP, (NORTH - b) / STEP) for a, b in p], fill=int(pick.integers(30, 255)))
    for name, channels in (("hard", (main, np.maximum(other, runoff), roads)), ("soft", (gravel, np.minimum(255, far * 2), np.asarray(pen))), ("grown", (wood, houses, gaussian_filter(wood, 5)))):
        half = folder / f"{name}.part.png"
        Image.fromarray(np.stack([np.uint8(c) for c in channels], -1)).save(half, compress_level=1)
        half.replace(found[name])
    return found


@cache
def bends() -> tuple[np.ndarray, np.ndarray]:
    """Direction (radians from north over east) and curve (1/m, to the right) along the line."""
    line = survey()["line"]
    way = np.roll(line[:, :2], -6, axis=0) - np.roll(line[:, :2], 6, axis=0)
    turn = np.unwrap(np.arctan2(way[:, 0], way[:, 1]))
    change = np.gradient(turn, STEP)
    change[:12] = change[12]
    change[-12:] = change[-13]
    return turn, change


def sheet(p: metal.Paint, name: str, uv):
    image = p.node("TexImage", uv, extension="EXTEND", interpolation="Linear")
    image.image = bpy.data.images.load(str(maps()[name]), check_existing=True)
    image.image.colorspace_settings.name = "Non-Color"
    return p.node("SeparateColor", image.outputs[0]).outputs


PHOTO_MEAN: dict = {}


def photo(p: metal.Paint, name: str, metres: float, much: float, where=None, turn=0.35):
    """A scanned surface of Poly Haven (CC0) as what it knows better than any noise: its light and dark, over our own colour.
    Gives a factor round one. Laid twice, in two sizes and two directions, so that no eye finds the tile."""
    file = FOLDER[0] / "photos" / f"{name}.jpg"
    if not file.exists():
        return None
    if name not in PHOTO_MEAN:
        small = np.asarray(Image.open(file).resize((128, 128)), float) / 255
        PHOTO_MEAN[name] = tuple(float(v) for v in (small**2.2).mean((0, 1)))
    place, parts = where or p.place, []
    for size, angle, off in ((metres, turn, 0.0), (metres * 2.73, turn + 1.1, 0.37)):
        way = p.node("Mapping", place, vector_type="POINT")
        way.inputs["Scale"].default_value = (1 / size,) * 3
        way.inputs["Rotation"].default_value = (0, 0, angle)
        way.inputs["Location"].default_value = (off, off * 0.7, 0)
        t = p.node("TexImage", way.outputs[0], interpolation="Cubic")
        t.image = bpy.data.images.load(str(file), check_existing=True)
        mean = PHOTO_MEAN[name]
        parts.append(p.mix(1.0, t.outputs[0], tuple(1 / max(0.01, v) for v in mean), "MULTIPLY"))
    both = p.mix(1.0, parts[0], p.mix(0.55, (1, 1, 1), parts[1]), "MULTIPLY")
    return p.mix(much, (1, 1, 1), both)


def with_photo(p: metal.Paint, colour, *scan):
    found = photo(p, *scan)
    return colour if found is None else p.mix(1.0, colour, found, "MULTIPLY")


def earth():
    """All ground in one material: mown grass in stripes, rough grass, fields, gravel, old asphalt, all of it just rained on."""
    p = metal.Paint("earth")
    p.place = p.node("Attribute", attribute_name="map").outputs["Vector"]
    x, y, _ = p.node("SeparateXYZ", p.place).outputs
    uv = p.node("CombineXYZ", p.math("DIVIDE", p.math("SUBTRACT", x, WEST), EAST - WEST), p.math("DIVIDE", p.math("SUBTRACT", y, SOUTH), NORTH - SOUTH), 0.0).outputs[0]
    # Outside of what the map shows there are fields, one beside the other, each in its own colour.
    edge = p.node("CombineXYZ", p.math("ABSOLUTE", p.math("SUBTRACT", x, (WEST + EAST) / 2)), p.math("ABSOLUTE", p.math("SUBTRACT", y, (SOUTH + NORTH) / 2)), 0.0).outputs[0]
    ex, ey, _ = p.node("SeparateXYZ", edge).outputs
    known = p.math("MULTIPLY", p.between(ex, (EAST - WEST) / 2 - 90, (EAST - WEST) / 2 - 10, 1, 0), p.between(ey, (NORTH - SOUTH) / 2 - 90, (NORTH - SOUTH) / 2 - 10, 1, 0))
    patches = p.node("TexVoronoi", p.node("VectorMath", p.place, (1 / 330, 1 / 210, 0), operation="MULTIPLY").outputs[0], distance="CHEBYCHEV")
    patches.inputs["Scale"].default_value = 1.0
    main, other, roads = (p.math("MULTIPLY", v, known) for v in sheet(p, "hard", uv)[:3])
    gravel, far, field = sheet(p, "soft", uv)[:3]
    gravel = p.math("MULTIPLY", gravel, known)
    field = p.mix(known, p.between(p.node("SeparateColor", patches.outputs["Color"]).outputs[0], 0, 1, 0.15, 1), field)
    wood, houses, shade = (p.math("MULTIPLY", v, known) for v in sheet(p, "grown", uv)[:3])
    big, middle, fine = p.noise(160, detail=6), p.noise(14, detail=7, rough=0.65), p.noise(0.7, detail=5)
    tone = p.math("ADD", p.math("MULTIPLY", big, 0.45), p.math("ADD", p.math("MULTIPLY", middle, 0.35), p.math("MULTIPLY", fine, 0.20)))
    rough_grass = p.mix(p.between(tone, 0.38, 0.62, 0, 1), (0.012, 0.030, 0.006), (0.036, 0.070, 0.016))
    # Straw where it is dry, and the grey of old runways that still come through.
    rough_grass = p.mix(p.between(p.noise(55, detail=6, warp=0.8), 0.58, 0.74, 0, 0.45), rough_grass, (0.095, 0.082, 0.042))
    # Fields differ as a whole, and each has its own furrows.
    plough = p.node("TexNoise", p.node("VectorMath", p.node("Mapping", p.place, vector_type="POINT").outputs[0], (0.02, 0.35, 1), operation="MULTIPLY").outputs[0]).outputs[0]
    import country

    fields = p.mix(field, (0.060, 0.068, 0.024), (0.022, 0.050, 0.011))
    fields = p.mix(p.between(plough, 0.35, 0.65, 0, 0.5), fields, (0.030, 0.034, 0.013))
    fields = p.mix(known, country.soil(p, known), fields)
    grass = p.mix(p.math("MULTIPLY", p.between(field, 0.05, 0.12, 0, 1), 0.8), rough_grass, fields)
    # The mower goes along the track, four metres wide, there and back: light and dark by turns. Only near the track.
    metres = p.math("MULTIPLY", far, 127.5)
    stripe = p.math("GREATER_THAN", p.math("FRACT", p.math("DIVIDE", p.math("ADD", metres, p.math("MULTIPLY", middle, 0.9)), 8.0)), 0.5)
    mown = p.mix(stripe, (0.022, 0.046, 0.010), (0.046, 0.080, 0.020))
    mown = p.mix(p.between(tone, 0.40, 0.66, 0, 0.6), mown, (0.060, 0.058, 0.024))
    grass = with_photo(p, grass, "meadow", 46.0, 0.85)
    grass = with_photo(p, grass, "leaf", 3.1, 0.55)
    mown = with_photo(p, mown, "leaf", 2.3, 0.75)
    colour = p.mix(p.between(metres, 34, 52, 1, 0), grass, mown)
    old = p.mix(p.between(tone, 0.36, 0.64, 0, 1), (0.036, 0.036, 0.038), (0.078, 0.076, 0.073))
    old = with_photo(p, old, "asphalt", 31.0, 0.95)
    stones = p.mix(p.between(fine, 0.3, 0.7, 0, 1), (0.115, 0.098, 0.072), (0.215, 0.188, 0.145))
    colour = p.mix(p.math("MULTIPLY", shade, 0.6), colour, (0.012, 0.013, 0.006))
    colour = p.mix(wood, colour, (0.010, 0.010, 0.006))
    colour = p.mix(gravel, colour, stones)
    hard = p.math("MAXIMUM", p.math("MAXIMUM", other, roads), p.math("MAXIMUM", main, houses))
    colour = p.mix(hard, colour, old)
    water = p.between(p.math("ADD", p.noise(9, detail=3), p.math("MULTIPLY", fine, 0.06)), 0.56, 0.61, 0, 1)
    rough = p.mix(hard, 0.82, p.mix(water, p.between(middle, 0.3, 0.7, 0.28, 0.46), 0.07))
    return p.finish(Base_Color=colour, Roughness=rough, Specular_IOR_Level=p.mix(hard, 0.05, 0.5), Normal=p.relief(p.math("MULTIPLY", tone, p.math("SUBTRACT", 1.0, hard)), 0.35, 0.5))


PRESS: list = []  # middle on the map (x, y), radius of the ring in metres, how strong: what pushes air down on wet asphalt makes rings


def asphalt():
    """The race track after rain: dark, old, patched. Water shines beside the line the cars have dried."""
    p = metal.Paint("asphalt")
    p.place = p.node("Attribute", attribute_name="map").outputs["Vector"]
    road = p.node("Attribute", attribute_name="road").outputs["Vector"]  # along, across, half the width
    along, across, half = p.node("SeparateXYZ", road).outputs
    drive = p.node("Attribute", attribute_name="drive").outputs["Fac"]  # where across the track they drive
    stones, patch, slow = p.noise(0.010, detail=3), p.noise(2.4, detail=7), p.noise(26, detail=4)
    lane = p.node("CombineXYZ", p.math("MULTIPLY", along, 0.05), p.math("MULTIPLY", across, 1.3), 0.0).outputs[0]
    drawn_ = p.node("TexNoise", lane)
    drawn_.inputs["Detail"].default_value, drawn_.inputs["Scale"].default_value = 6, 1.0
    colour = p.mix(p.between(patch, 0.33, 0.67, 0, 1), (0.018, 0.018, 0.0195), (0.034, 0.034, 0.035))
    colour = p.mix(p.between(stones, 0.4, 0.75, 0, 0.5), colour, (0.075, 0.072, 0.068))
    colour = with_photo(p, colour, "asphalt", 24.0, 0.95)  # tyre marks of somebody else, seen from a drone
    off = p.math("ABSOLUTE", p.math("SUBTRACT", across, drive))
    off = p.math("ADD", off, p.math("MULTIPLY", p.math("SUBTRACT", drawn_.outputs[0], 0.5), 2.4))
    dry = p.between(off, 1.2, 3.4, 1, 0)
    colour = p.mix(p.math("MULTIPLY", dry, 0.55), colour, (0.010, 0.010, 0.0105))  # rubber
    edge = p.math("SUBTRACT", half, p.math("ABSOLUTE", across))
    white = p.math("MULTIPLY", p.between(p.math("ABSOLUTE", p.math("SUBTRACT", edge, 0.35)), 0.075, 0.10, 1, 0), p.between(patch, 0.30, 0.42, 0.35, 1))
    colour = p.mix(white, colour, (0.50, 0.49, 0.47))
    joint = p.between(p.math("ABSOLUTE", p.math("SUBTRACT", across, 0.4)), 0.012, 0.03, 0.8, 0)
    colour = p.mix(joint, colour, (0.006, 0.006, 0.006))
    low = p.math("ADD", p.math("MULTIPLY", slow, 0.7), p.math("MULTIPLY", patch, 0.3))
    pool = p.math("MULTIPLY", p.between(p.math("ADD", low, p.math("MULTIPLY", stones, 0.03)), 0.555, 0.60, 0, 1), p.math("SUBTRACT", 1.0, dry))
    damp = p.between(slow, 0.35, 0.65, 0.27, 0.13)
    damp = p.math("ADD", damp, p.between(stones, 0.35, 0.7, 0.0, 0.12))
    rough = p.mix(dry, damp, 0.34)
    # What a lens at 80 m/s sees of a road is streaks: fine tracks of rubber, oil and water, each with its own shine.
    fine = p.node("TexNoise", p.node("CombineXYZ", p.math("MULTIPLY", along, 0.22), p.math("MULTIPLY", across, 9.0), 0.0).outputs[0])
    fine.inputs["Detail"].default_value, fine.inputs["Scale"].default_value = 5, 1.0
    rough = p.math("ADD", p.mix(pool, rough, 0.025), p.math("MULTIPLY", p.between(fine.outputs[0], 0.42, 0.68, 0.0, 0.26), p.math("SUBTRACT", 1.0, p.math("MULTIPLY", pool, 0.8))))
    rough = p.math("MULTIPLY", rough, SHINE[0])
    colour = p.mix(p.between(fine.outputs[0], 0.48, 0.72, 0.0, 0.45), colour, (0.052, 0.051, 0.050))
    normal = p.relief(p.math("MULTIPLY", stones, p.math("SUBTRACT", 1.0, pool)), 0.0022, 0.55)
    if PRESS:
        x, y, wide, strong = PRESS
        away = p.node("VectorMath", p.node("VectorMath", p.place, (1, 1, 0), operation="MULTIPLY").outputs[0], (x, y, 0), operation="DISTANCE").outputs["Value"]
        away = p.math("ADD", away, p.math("MULTIPLY", p.math("SUBTRACT", p.noise(0.8, detail=3), 0.5), 0.5))  # wind, no compass
        rings = p.math("SINE", p.math("MULTIPLY", p.math("SUBTRACT", away, wide), 9.0))
        front = p.math("MULTIPLY", p.between(away, max(0.1, wide - 4.5), wide, 0.15, 1), p.between(away, wide, wide + 0.9, 1, 0))
        normal = p.relief(p.math("MULTIPLY", rings, front), 0.012 * strong, 0.8, normal)
    if LINE[0]:
        near = p.between(p.math("ABSOLUTE", p.math("SUBTRACT", across, drive)), 0.6, 4.6, 1, 0)
        return p.finish(Base_Color=colour, Roughness=rough, Normal=normal, Emission_Color=(1.0, 0.56, 0.18), Emission_Strength=p.math("MULTIPLY", near, LINE[0]))
    return p.finish(Base_Color=colour, Roughness=rough, Normal=normal)


# --- shapes ------------------------------------------------------------------------------------------


def solid(name: str, points: np.ndarray, faces, look, spot: Spot, smooth=False, **written):
    """A mesh in places of the map. `written` are numbers for each point that the material reads."""
    data = bpy.data.meshes.new(name)
    here = spot.local(points)
    faces = np.asarray(faces, np.int32)
    data.vertices.add(len(here))
    data.vertices.foreach_set("co", here.astype(np.float32).ravel())
    data.loops.add(faces.size)
    data.loops.foreach_set("vertex_index", faces.ravel())
    data.polygons.add(len(faces))
    data.polygons.foreach_set("loop_start", np.arange(0, faces.size, faces.shape[1], dtype=np.int32))
    data.update(calc_edges=True)
    if smooth:
        data.shade_smooth()
    for word, values in written.items():
        flat = np.asarray(values, np.float32)
        kind = "FLOAT_VECTOR" if flat.ndim == 2 else "FLOAT"
        data.attributes.new(word, kind, "POINT").data.foreach_set("vector" if flat.ndim == 2 else "value", flat.ravel())
    data.materials.append(look)
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    spot.hang(o)
    return o


def grid(rows: int, columns: int) -> np.ndarray:
    k = np.arange(rows * columns).reshape(rows, columns)
    return np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4)


def ground(spot: Spot, fine=8.0, reach=9000.0) -> None:
    """Fine where the map is, wider and wider to the horizon. One mesh, so there is no seam."""

    def steps(low, high):
        inner = np.arange(low, high + 1, fine)
        out = np.cumsum(fine * 1.13 ** np.arange(60))
        out = out[out < reach]
        return np.r_[low - out[::-1], inner, high + out]

    xs, ys = steps(WEST, EAST), steps(SOUTH, NORTH)
    x, y = np.meshgrid(xs, ys)
    p = np.stack([x, y, height(x, y)], -1).reshape(-1, 3)
    solid("ground", p, grid(len(ys), len(xs)), earth(), spot, smooth=True, map=p * (1, 1, 0))


def road(spot: Spot, first=0.0, last=None, step=2.0, near=None, name="") -> None:
    """The track as a strip of its own, 9 points across, with a crown so that water runs off.

    `near`: the stretch (from, to) that a shot sees from close by. It gets the worn road of `tarmac.py`.
    """
    if near and tarmac.ready():
        a, b = (float(round(v)) for v in near)
        road(spot, first, a, step)
        road(spot, b, last, step)
        first, last = a, b
    length = len(survey()["line"]) * STEP
    s = np.arange(first, (last if last is not None else length) + step, step)
    at, way, wide = track(s)
    right = np.stack([way[:, 1], -way[:, 0]], -1)
    share = np.linspace(-1, 1, 9)
    half = np.where(share[None] > 0, wide[:, :1], wide[:, 1:])
    d = share[None] * half
    _, bend = bends()
    k = (s / STEP).astype(int) % len(bend)
    line_ = racing_line()[k]
    p = np.concatenate([at[:, None, :2] + right[:, None] * d[..., None], (at[:, 2:3] + 0.05 + 0.10 * (1 - share[None] ** 2))[..., None]], -1)
    o = solid("road", p.reshape(-1, 3), grid(len(s), 9), asphalt(), spot, smooth=True, map=p.reshape(-1, 3),
          s=np.broadcast_to(s[:, None], d.shape).ravel(), d=-(d - (wide[:, :1] - wide[:, 1:]) / 2).ravel(),
          road=np.stack([np.broadcast_to(s[:, None], d.shape), d, half], -1).reshape(-1, 3), drive=np.broadcast_to(line_[:, None], d.shape).ravel())  # fmt: skip
    if near and tarmac.ready():
        shift = (wide[:, 0] - wide[:, 1]) / 2
        tarmac.lay(o, name, (first, last), list(zip(s[::10], wide[::10].sum(1), strict=True)), shift - line_, 26)


@cache
def racing_line() -> np.ndarray:
    """How far right of the middle one drives, for every point of the line: the way that bends least within the track.

    Least squares on the second difference of the path, every four metres, with the edges of the track as limits.
    """
    line, wide = survey()["line"], survey()["wide"]
    every = 8
    n = len(line) // every
    k = np.arange(n) * every
    _, way, _ = track(k * STEP)
    right = np.stack([way[:, 1], -way[:, 0]], -1)
    one = sparse.diags([np.ones(n - 1), -2 * np.ones(n), np.ones(n - 1)], [-1, 0, 1], format="lil")
    one[0, n - 1] = one[n - 1, 0] = 1
    one = one.tocsr()
    a = sparse.vstack([one @ sparse.diags(right[:, 0]), one @ sparse.diags(right[:, 1]), 2e-4 * sparse.identity(n)]).tocsr()
    b = -np.r_[one @ line[k, 0], one @ line[k, 1], np.zeros(n)]
    found = lsq_linear(a, b, (-(wide[k, 1] - 1.15), wide[k, 0] - 1.15), max_iter=60, lsmr_tol="auto").x
    return np.interp(np.arange(len(line)), np.r_[k, len(line)], np.r_[found, found[:1]])


def kerbs(spot: Spot, soiled: float = 1.0) -> None:
    """Red and white on the inside of each bend and where one comes out of it. At speed the two melt into pink, so close to a fast
    lens the white has to be dirtier (`soiled` under 1)."""
    _, bend = bends()
    length, rows, faces, kinds, lanes = len(bend) * STEP, [], [], [], []
    for s in np.arange(0, length, 2.0):
        c = bend[int(s / STEP)]
        later = bend[int((s - 70) / STEP) % len(bend)]
        sides = ([np.sign(c)] if abs(c) > 0.006 else []) + ([-np.sign(later)] if abs(later) > 0.008 and abs(c) < 0.006 else [])
        for side in sides:
            for part in (0, 1):
                a, way, wide = track(np.array([s + part, s + part + 1]))
                right = np.stack([way[:, 1], -way[:, 0]], -1)
                edge = wide[:, :1] if side > 0 else wide[:, 1:]
                first = len(rows)
                # a real one: a ramp, three waves that one feels in the teeth, an edge that falls to the grass
                for out, up in ((-0.06, 0.005), (0.10, 0.045), (0.36, 0.055), (0.42, 0.085), (0.70, 0.070), (0.76, 0.102), (1.05, 0.088), (1.11, 0.115), (1.34, 0.095), (1.46, -0.04)):
                    q = a[:, :2] + right * side * (edge + out)
                    rows += [(*q[i], a[i, 2] + up) for i in (0, 1)]
                    lanes += [(out, s + part + i, 0) for i in (0, 1)]
                for j in range(9):
                    k = first + 2 * j
                    faces.append((k, k + 1, k + 3, k + 2))
                    kinds.append(part)
    o = solid("kerbs", np.array(rows), faces, driven_over("kerb red", tuple(c * soiled for c in (0.27, 0.018, 0.013))), spot, lane=np.array(lanes))
    o.data.materials.append(driven_over("kerb white", tuple(c * soiled**k for c, k in zip((0.47, 0.455, 0.42), (2.6, 2.2, 3.6), strict=True))))
    o.data.polygons.foreach_set("material_index", kinds)


def driven_over(name: str, colour):
    """Paint of a kerb: rubber in long black streaks along the way, grey water dirt on its low side, chips, wet on top of it all."""
    p = metal.Paint(name)
    across, along, _ = p.node("SeparateXYZ", p.node("Attribute", attribute_name="lane").outputs["Vector"]).outputs

    def streak(wide, long, seed):
        n = p.node("TexNoise", p.node("CombineXYZ", p.math("ADD", p.math("MULTIPLY", across, wide), seed), p.math("MULTIPLY", along, long), 0.0).outputs[0])
        n.inputs["Detail"].default_value = 6
        return n.outputs[0]

    rubber = p.math("MULTIPLY", p.between(streak(7.0, 0.035, 3.0), 0.46, 0.62, 0, 0.92), p.between(across, 0.0, 1.15, 1.0, 0.25))
    fine = p.between(streak(34.0, 0.12, 9.0), 0.50, 0.66, 0, 0.65)
    cloud, chip = p.noise(0.55, detail=8), p.noise(0.05, detail=5)
    tone = p.mix(p.between(cloud, 0.36, 0.68, 0, 0.55), colour, tuple(0.42 * c + 0.012 for c in colour))
    tone = p.mix(p.math("GREATER_THAN", chip, 0.69), tone, (0.10, 0.098, 0.094))
    tone = p.mix(p.math("MAXIMUM", rubber, fine), tone, (0.014, 0.014, 0.015))
    film = p.between(p.math("ADD", p.noise(0.8, detail=3), p.math("MULTIPLY", chip, 0.1)), 0.50, 0.62, 0, 1)
    return p.finish(Base_Color=tone, Roughness=p.mix(film, 0.42, 0.09), Normal=p.relief(chip, 0.003, 0.4))


def worn(name: str, colour):
    """Paint outdoors: paler and darker in patches, rubber ground into it."""
    p = metal.Paint(name)
    cloud = p.noise(0.9, detail=7)
    tone = p.mix(p.between(cloud, 0.35, 0.7, 0, 0.75), colour, tuple(0.28 * c + 0.01 for c in colour))
    if name.startswith(("stand step", "stand roof", "house roof", "duct", "hut", "tin")):
        tone = with_photo(p, tone, "concrete", 3.6, 0.8)
    return p.finish(Base_Color=tone, Roughness=p.between(cloud, 0.3, 0.7, 0.25, 0.6))


def facade():
    """A front of glass between grey ribs, storey over storey. In one window of six there is still light."""
    p = metal.Paint("facade")
    along, up, _ = p.node("SeparateXYZ", p.node("Attribute", attribute_name="front").outputs["Vector"]).outputs
    u, v = p.math("DIVIDE", along, 2.9), p.math("DIVIDE", up, 3.3)
    rib = p.math("GREATER_THAN", p.math("ABSOLUTE", p.math("SUBTRACT", p.math("FRACT", u), 0.5)), 0.455)
    floor_ = p.math("GREATER_THAN", p.math("ABSOLUTE", p.math("SUBTRACT", p.math("FRACT", v), 0.5)), 0.36)
    solid_ = p.math("MAXIMUM", rib, floor_)
    cell = p.node("TexWhiteNoise", p.node("CombineXYZ", p.math("FLOOR", u), p.math("FLOOR", v), 0.0).outputs[0]).outputs["Value"]
    lit = p.math("MULTIPLY", p.math("GREATER_THAN", cell, 0.84), p.math("SUBTRACT", 1.0, solid_))
    stain = p.noise(3.0, (1, 1, 0.15), detail=6)
    colour = p.mix(solid_, (0.012, 0.016, 0.020), p.mix(p.between(stain, 0.35, 0.7, 0, 1), (0.20, 0.20, 0.205), (0.11, 0.108, 0.105)))
    return p.finish(Base_Color=colour, Roughness=p.mix(solid_, 0.06, 0.55), Emission_Color=(1.0, 0.58, 0.24), Emission_Strength=p.math("MULTIPLY", lit, p.between(cell, 0.84, 1.0, 0.12, 1.0)))


def front(spot: Spot, p: np.ndarray, base: float, tall: float, look) -> None:
    """Walls whose material knows how far along and how high it is."""
    rows, faces, uv, way = [], [], [], 0.0
    for a, b in zip(p, np.roll(p, -1, axis=0), strict=True):
        long, first = float(np.hypot(*(b - a))), len(rows)
        rows += [(*a, base - 0.5), (*b, base - 0.5), (*b, base + tall), (*a, base + tall)]
        uv += [(way, -0.5, 0), (way + long, -0.5, 0), (way + long, tall, 0), (way, tall, 0)]
        faces.append((first, first + 1, first + 2, first + 3))
        way += long
    solid("house", np.array(rows), faces, look, spot, front=np.array(uv))


def houses(spot: Spot, people=True) -> None:
    """Houses: walls and a roof a little over them. Stands: steps, posts, a thin roof, and who sits there. No writing anywhere."""
    wall, top = facade(), worn("house roof", (0.21, 0.215, 0.225))
    free = cKDTree(survey()["line"][::4, :2])
    seats, roofs = [], []
    for p in MORE:
        stand(spot, p, free, seats)
    for kind in ("house", "stand"):
        for p, tall, shut in things(kind):
            if not shut or len(p) < 5:
                continue
            if ROOF[0] is not None and inside(np.r_[p, [p.mean(0)]], ROOF[0][:-1]).any():
                if kind == "house" or ROOF[1:]:
                    continue
                ROOF.append(True)
                if stand(spot, ROOF[0][:-1], free, seats):  # the lens goes over this one, so nothing may clear it away
                    continue
            p = p[:-1]
            edge = np.concatenate([np.linspace(a, b, 12) for a, b in zip(p, np.roll(p, -1, axis=0), strict=True)])
            if any(np.hypot(*(edge - (x, y)).T).min() < r for x, y, r in EMPTY):
                continue
            if free.query(edge)[0].min() < 13:  # bridges and what the map draws over the track
                continue
            if kind == "stand":
                found = stand(spot, p, free, seats)
                if found:
                    continue
            if sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]) < 0:
                p = p[::-1]
            base, n = float(height(*p.mean(0))), len(p)
            tall = min(max(tall, 3.0), 12.5)
            eye = CLOSE[0] if CLOSE[0] is not None else spot.at[:2]
            near = np.hypot(*(edge - eye).T).min()
            if near < 170 and np.ptp(p, axis=0).max() > 25 and (tarmac.LIBRARY[0] / "surfaces").exists() and pits.building(spot, p, base, max(tall, 7.2)):
                continue
            front(spot, p, base, tall, wall)
            roof = np.c_[p + (p - p.mean(0)) * 0.03, np.full(n, base + tall + 0.05)]
            lid = solid(f"{kind} roof", roof, [tuple(range(n))], top, spot)
            thick = lid.modifiers.new("thick", "SOLIDIFY")
            thick.thickness = 0.45
            roofs.append((p, base + tall + 0.05))
    import country

    country.on_roofs(spot, roofs)
    if people and seats:
        crowd(spot, np.concatenate(seats))


def stand(spot: Spot, p: np.ndarray, free: cKDTree, seats: list) -> bool:
    """One grandstand as the longest box in its outline: steps up and away from the track, posts behind, a thin roof."""
    d = np.roll(p, -1, axis=0) - p
    long = int(np.hypot(*d.T).argmax())
    along = d[long] / np.hypot(*d[long])
    out = np.array((along[1], -along[0]))
    middle = p.mean(0)
    near = survey()["line"][::4, :2][free.query(middle)[1]]
    if (near - middle) @ out < 0:  # `out` looks to the track
        out = -out
    u, v = (p - middle) @ along, (p - middle) @ out
    wide, deep = np.ptp(u), np.ptp(v)
    middle = middle + along * (u.min() + u.max()) / 2 + out * (v.min() + v.max()) / 2
    if wide < 14 or deep < 5 or deep > 46:
        return False
    base, steps = float(height(*middle)), int(min(24, deep / 0.85))
    rise = 0.42
    rows, faces, kinds = [], [], []

    def block(a0, a1, b0, b1, z0, z1, kind):
        first = len(rows)
        rows.extend((*(middle + along * a + out * b), base + z) for a in (a0, a1) for b in (b0, b1) for z in (z0, z1))
        faces.extend(tuple(first + q for q in f) for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)))
        kinds.extend([kind] * 6)

    half, front = wide / 2, deep / 2
    for k in range(steps):
        b = front - 0.85 * k
        block(-half, half, b - 0.85, b, -0.3 if k < 1 else 1.0 + rise * k - 0.5, 1.2 + rise * k, 0)
        block(-half, half, b - 0.80, b - 0.45, 1.2 + rise * k, 1.2 + rise * k + 0.40, 1)
    high = 1.2 + rise * steps
    back = front - 0.85 * steps
    block(-half, half, back - 0.25, back, -0.3, high + 3.4, 0)
    count = max(2, int(wide / 9))
    for k in range(count + 1):
        a = -half + wide * k / count
        block(a - 0.14, a + 0.14, back - 0.5, back - 0.2, -0.3, high + 4.2, 2)
        block(a - 0.10, a + 0.10, back, front - 1.5, high + 3.9, high + 4.15, 2)
    block(-half - 0.6, half + 0.6, back - 1.2, front + 0.8, high + 4.15, high + 4.4, 3)
    # Its back: one sees what carries it. Ribs, rails for the sheets, stairs, a door here and there, lamps under the edge.
    for k in range(3 * count + 1):
        q = -half + wide * k / (3 * count)
        block(q - 0.09, q + 0.09, back - 0.62, back - 0.24, -0.3, high + 3.3, 2)
    for z in np.arange(1.1, high + 3.0, 1.55):
        block(-half, half, back - 0.36, back - 0.24, z, z + 0.10, 2)
    for k in range(0, count, 3):
        q = -half + wide * (k + 0.5) / count
        block(q - 1.1, q + 1.1, back - 0.30, back - 0.22, -0.3, 2.3, 1)
        for j in range(12):  # a stair that climbs along the wall
            block(q + 1.6 + 0.42 * j, q + 2.05 + 0.42 * j, back - 1.9, back - 0.62, 0.30 * j, 0.30 * j + 0.07, 2)
        block(q + 1.6, q + 6.8, back - 1.95, back - 1.90, 0.0, 0.09, 2)
        block(q - 0.5, q + 0.5, back - 0.75, back - 0.60, 2.75, 2.87, 4)
    # Under the steps it is open, as at each real stand: a walkway behind concrete posts, kiosks with light in them, rails.
    for z0 in (0.0, 3.1) if high > 7 else (0.0,):
        for k in range(count):
            q = -half + wide * (k + 0.5) / count
            lit = (k * 7 + int(z0)) % 5
            block(q - 3.4, q + 3.4, back - 0.40, back - 0.37, z0 + 0.25, z0 + 2.65, 5)  # dark opening
            if lit < 3 or k % 9 == 4:
                block(q - 2.2 + lit, q - 1.0 + lit + 0.3 * ((k * 5) % 3), back - 0.44, back - 0.41, z0 + 1.05, z0 + 1.95, 6)  # a hatch with warm light
                block(q - 2.9 + lit, q + lit, back - 1.25, back - 0.44, z0 + 2.45, z0 + 2.53, 3)
            block(q - 3.4, q + 3.4, back - 0.60, back - 0.56, z0 + 1.02, z0 + 1.08, 2)
        block(-half, half, back - 2.3, back - 0.3, z0 - 0.22, z0 - 0.02, 0)
    for k in range(0, count + 1, 2):  # braces
        q = -half + wide * k / count
        block(q - 0.22, q + 0.22, back - 2.3, back - 1.9, -0.3, high + 4.1, 2)
    for q in (-half - 0.6, half + 0.35):  # gutters and the edge of the roof
        block(q, q + 0.25, back - 1.25, front + 0.85, high + 4.0, high + 4.5, 2)
    block(-half - 0.6, half + 0.6, back - 1.32, back - 1.14, high + 3.95, high + 4.5, 2)
    for k in range(int(wide / 2.4)):  # the sheets of the roof overlap
        q = -half + 2.4 * k
        block(q, q + 0.07, back - 1.2, front + 0.8, high + 4.4, high + 4.47, 2)
    o = solid("stand", np.array(rows), faces, worn("stand step", (0.15, 0.15, 0.155)), spot)
    for look in (worn("stand seat", (0.030, 0.045, 0.085)), metal_post(), worn("stand roof", (0.34, 0.35, 0.37)), kit.plain("stand lamp", (1.0, 0.72, 0.42), 0.5, glow=14), kit.plain("stand opening", (0.012, 0.012, 0.014), 0.8), kit.plain("stand hatch", (1.0, 0.62, 0.30), 0.5, glow=1.0)):
        o.data.materials.append(look)
    o.data.polygons.foreach_set("material_index", kinds)
    pick = np.random.default_rng((8, int(abs(middle[0])), int(abs(middle[1]))))
    a, k = np.meshgrid(np.arange(-half + 0.6, half - 0.5, 0.56), np.arange(steps))
    a, k = a.ravel(), k.ravel()
    full = 0.5 + 0.5 * np.sin(a / 9.0 + pick.uniform(0, 6)) * np.cos(k / 3.1)
    here = (pick.random(len(a)) < 0.55 + 0.38 * full) & (np.abs((a + half) % 18 - 9) > 0.7)
    a, k = a[here] + pick.normal(0, 0.06, here.sum()), k[here]
    q = middle + along * a[:, None] + out * (front - 0.85 * k - 0.35 + pick.normal(0, 0.05, len(k)))[:, None]
    face = math.atan2(out[1], out[0])
    seats.append(np.c_[q, base + 1.2 + rise * k, np.full(len(k), face) + pick.normal(0, 0.25, len(k))])
    return True


def metal_post():
    return worn("stand post", (0.20, 0.205, 0.215))


NOW = [None]  # seconds: with a clock the people on the stands jump, sway and wave; None: they sit
CLOSE = [None, 170.0]  # the lens on the map, and how far from it people are worth their triangles


def moving(seats: np.ndarray, seconds: float) -> np.ndarray:
    """A crowd is no clockwork: two in five are on their feet and jump, each in its own time, in waves that run along the stand.

    Each jump is a throw: up fast, a moment of hanging, down. The others only shift their weight and turn their heads after the cars.
    """
    pick = np.random.default_rng(77)
    n = len(seats)
    mood, rate, late = pick.random(n), pick.uniform(1.7, 2.6, n), pick.random(n)
    run = np.sin(seats[:, 0] / 7.0 + seats[:, 1] / 9.0 - 2.1 * seconds)  # the wave of joy that goes through the rows
    glad = np.clip((mood - 0.60 + 0.28 * run) / 0.14, 0, 1)
    u = (seconds * rate + late) % 1.0
    out = seats.copy()
    out[:, 2] += glad * 0.34 * np.clip(4 * u * (1 - u) - 0.25, 0, 1)
    sway = np.sin(seconds * 2.2 * rate + 6.28 * late)
    out[:, 0] += 0.045 * sway * np.cos(seats[:, 3] + 1.57)
    out[:, 1] += 0.045 * sway * np.sin(seats[:, 3] + 1.57)
    out[:, 3] += 0.22 * sway * glad + 0.16 * np.sin(seconds * 0.9 + 6.28 * late)
    return out


def crowd(spot: Spot, seats: np.ndarray, orange=False) -> None:
    """Leon Lin's people (city-after-dark, MIT) in our poses, one in six under an umbrella. Far away they are only colours."""
    eye = CLOSE[0] if CLOSE[0] is not None else spot.at[:2]
    far = np.hypot(*(seats[:, :2] - eye).T)
    seats, far = seats[far < 900], far[far < 900]
    if NOW[0] is not None and len(seats) and not orange:
        seats = moving(seats, NOW[0])
    file = FOLDER[0] / "people.npz"
    if not len(seats) or not file.exists():
        return
    data = np.load(file)
    looks = []
    for name, (r, g, b, rough) in zip(data["names"], data["paint"], strict=True):
        p = metal.Paint(f"person {name}")
        own = p.node("ObjectInfo").outputs["Random"]
        shift = p.node("HueSaturation")
        for word, low, high in (("Hue", 0.40, 0.60), ("Saturation", 0.05, 0.75), ("Value", 0.16, 0.95)):
            p.feed(shift.inputs[word], p.between(own, 0, 1, low, high))
        shift.inputs["Color"].default_value = (float(r), float(g), float(b), 1)
        if orange and max(float(r), float(g), float(b)) > 0.02 and "skin" not in str(name).lower() and "hair" not in str(name).lower():  # marshals
            looks.append(p.finish(Base_Color=(0.52, 0.115, 0.012), Roughness=0.7))
            continue
        looks.append(p.finish(Base_Color=shift.outputs[0], Roughness=max(0.45, float(rough))))
    for level, count, which in (("near", 24, far < CLOSE[1]), ("far", 36, far >= CLOSE[1])):
        some = seats[which]
        if not len(some):
            continue
        shelf = bpy.data.collections.new(f"people {level}")
        for i in range(count):
            v, t, k = (data[f"{level}{i}/{c}"] for c in "vtk")
            mesh = bpy.data.meshes.new(f"{level}{i}")
            mesh.from_pydata(v.tolist(), [], t.tolist())
            for look in looks:
                mesh.materials.append(look)
            mesh.polygons.foreach_set("material_index", k.astype(np.int32))
            mesh.shade_smooth()
            shelf.objects.link(bpy.data.objects.new(f"{level}{i:02}", mesh))
        scatter(f"crowd {level}", some[:, :3], np.ones((len(some), 3)), shelf, spot, some[:, 3] - math.pi / 2)
    if orange:
        return
    pick = np.random.default_rng(4)
    under = seats[(pick.random(len(seats)) < 0.24) & (far < 420)]
    if len(under):
        umbrellas(spot, under)
    lit = seats[(pick.random(len(seats)) < 0.035) & (far < 500)]  # somebody always films it
    if len(lit):
        phone = bpy.data.collections.new("phones")
        mesh = bpy.data.meshes.new("phone")
        mesh.from_pydata([(-0.05, 0, -0.09), (0.05, 0, -0.09), (0.05, 0, 0.09), (-0.05, 0, 0.09)], [], [(0, 1, 2, 3)])
        p = metal.Paint("phone")
        mesh.materials.append(p.finish(Base_Color=(0, 0, 0), Emission_Color=(0.80, 0.90, 1.0), Emission_Strength=9.0))
        p.mat.cycles.emission_sampling = "NONE"
        phone.objects.link(bpy.data.objects.new("phone", mesh))
        scatter("phones", lit[:, :3] + (0, 0, 1.05), np.ones((len(lit), 3)), phone, spot, lit[:, 3] - math.pi / 2)


def umbrellas(spot: Spot, seats: np.ndarray) -> None:
    n, shelf = 10, bpy.data.collections.new("umbrellas")
    for k, colour in enumerate(((0.02, 0.02, 0.025), (0.30, 0.03, 0.02), (0.03, 0.07, 0.22), (0.36, 0.34, 0.30), (0.02, 0.10, 0.06), (0.34, 0.22, 0.03))):
        rows = [(0, 0, 1.95)] + [(0.28 * math.cos(a), 0.28 * math.sin(a), 1.88) for a in np.linspace(0, math.tau, n, endpoint=False)]
        rows += [(0.56 * math.cos(a), 0.56 * math.sin(a), 1.66 + 0.03 * (i % 2)) for i, a in enumerate(np.linspace(0, math.tau, n, endpoint=False))]
        faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [(1 + i, 1 + n + i, 1 + n + (i + 1) % n, 1 + (i + 1) % n) for i in range(n)]
        mesh = bpy.data.meshes.new(f"umbrella{k}")
        mesh.from_pydata(rows, [], faces)
        p = metal.Paint(f"umbrella{k}")
        mesh.materials.append(p.finish(Base_Color=colour, Roughness=0.35))
        shelf.objects.link(bpy.data.objects.new(f"umbrella{k}", mesh))
    scatter("umbrellas", seats[:, :3], np.ones((len(seats), 3)), shelf, spot)


# --- what grows beside the track ------------------------------------------------------------------------


def verge(spot: Spot, s0: float, s1: float, eye, reach=75.0, mown=False) -> None:
    """The plants of NVIDIA's Rally (`verge_bake.py`) on the strip between track, rail and field: turf where the mower goes,
    long grass at the foot of the rail and behind it, weeds in groups. Only near the lens; farther off the painted ground is enough."""
    file = FOLDER[0] / "verge.blend"
    if not file.exists():
        return
    with bpy.data.libraries.load(str(file)) as (there, here):
        here.collections = [c for c in there.collections if c.startswith("verge ")]
    bpy.context.scene["verge"] = True
    shelves = {c.name.split(" ")[1].split(".")[0]: c for c in here.collections}
    pick = np.random.default_rng(31)
    s = np.arange(s0, s1, 0.25)
    at, way, wide = track(s)
    right = np.stack([way[:, 1], -way[:, 0]], -1)
    eye = np.asarray(eye, float)[:2]
    # kind: plants on a square metre, from and to (metres outside the white line), size, how much in groups, how far from the lens
    plan = {"turf": (13.0, 0.25, 7.2, (0.8, 1.25), 0.25, 26.0), "sward": (0.55, 5.6, 14.0, (0.6, 1.1), 0.5, reach), "seedgrass": (1.6, 6.4, 9.6, (0.6, 1.05), 0.6, 45.0),
            "tussock": (0.5, 6.9, 13.0, (0.6, 1.1), 0.8, 50.0), "dock": (0.30, 7.0, 10.0, (0.7, 1.1), 1.0, 40.0), "umbel": (0.16, 7.2, 12.0, (0.6, 0.95), 1.0, 45.0), "nettle": (0.22, 7.6, 11.0, (0.7, 1.1), 1.0, 40.0)}
    for kind, (many, low, high, size, bunch, far) in plan.items():
        if kind not in shelves or (mown and kind not in ("turf", "sward")):
            continue
        if mown and kind == "sward":
            size = (0.30, 0.55)
        for side in (-1, 1):
            n = int(many * (high - low) * (s1 - s0))
            k, out = pick.integers(0, len(s), n), pick.uniform(low, high, n)
            p = at[k, :2] + right[k] * (side * ((wide[k, 0] if side > 0 else wide[k, 1]) + out))[:, None] + way[k] * pick.uniform(0, 0.25, n)[:, None]
            near = np.hypot(*(p - eye).T)
            clump = 0.5 + 0.5 * np.sin(p[:, 0] / 2.3 + 1.7 * np.sin(p[:, 1] / 3.1)) * np.cos(p[:, 1] / 1.9 + np.sin(p[:, 0] / 4.7))
            keep = (near < far) & (near > 0.5) & (pick.random(n) < np.clip(1.6 * (1 - near / far) + 0.25, 0, 1)) & (pick.random(n) < 1 - bunch + bunch * np.clip(clump * 1.7 - 0.3, 0, 1))
            p = p[keep]
            if not len(p):
                continue
            big = pick.uniform(*size, len(p))
            scatter(f"verge {kind}", np.c_[p, height(p[:, 0], p[:, 1]) + 0.09], np.stack([big, big, big * pick.uniform(0.8, 1.2, len(p))], -1), shelves[kind], spot, pick.uniform(0, 6.28, len(p)))


def treeline(spot: Spot, s0: float, s1: float, eye, free=()) -> None:
    """NVIDIA's birches, alders, oaks and pines in loose groups behind the fence, with bushes at their feet, as round Silverstone."""
    shelves = {c.name.split(" ")[1].split(".")[0]: c for c in bpy.data.collections if c.name.startswith("verge ")}
    if "tree_birch" not in shelves:
        return
    pick = np.random.default_rng(57)
    stands = [p for p, _, shut in things("stand", "house") if shut]
    for kind, apart in (("tree_birch", 11.0), ("tree_alder", 15.0), ("tree_oak", 27.0), ("tree_pine", 34.0), ("bush", 5.0)):
        n = int(2 * (s1 - s0) / apart)
        s = pick.uniform(s0, s1, n)
        at, way, wide = track(s)
        side = pick.choice((-1, 1), n)
        out = np.where(side > 0, wide[:, 0], wide[:, 1]) + pick.uniform(21, 46, n) + (8 if kind != "bush" else -3)
        p = at[:, :2] + np.stack([way[:, 1], -way[:, 0]], -1) * (side * out)[:, None]
        group = np.sin(s / 31.0 + 2 * side) + 0.6 * np.sin(s / 13.0)
        keep = group > -0.1
        for q in stands:
            keep &= np.hypot(*(p - q.mean(0)).T) > 0.6 * np.ptp(q, axis=0).max() + 9
        line = survey()["line"][::8, :2]
        keep &= cKDTree(line).query(p)[0] > 24
        keep &= np.hypot(*(p - np.asarray(eye, float)[:2]).T) > 9
        for x, y, r in free:
            keep &= np.hypot(p[:, 0] - x, p[:, 1] - y) > r
        p = p[keep]
        if len(p):
            big = pick.uniform(0.7, 1.15, len(p))
            scatter(f"trees {kind}", np.c_[p, height(p[:, 0], p[:, 1]) - 0.05], np.stack([big] * 3, -1), shelves[kind], spot, pick.uniform(0, 6.28, len(p)))


def crumbs(spot: Spot, s0: float, s1: float, eye) -> None:
    """What lies on a track after half a race: crumbs of rubber beside the line, small stones that somebody brought from the grass."""
    shelves = {c.name.split(" ")[1].split(".")[0]: c for c in bpy.data.collections if c.name.startswith("verge ")}
    pick = np.random.default_rng(83)
    n = int(26 * (s1 - s0))
    s = pick.uniform(s0, s1, n)
    at, way, wide = track(s)
    right = np.stack([way[:, 1], -way[:, 0]], -1)
    off = racing_line()[(s / STEP).astype(int) % len(racing_line())]
    d = np.clip(off + pick.choice((-1, 1), n) * (1.9 + np.abs(pick.normal(0, 1.5, n))), -wide[:, 1], wide[:, 0])
    p = np.c_[at[:, :2] + right * d[:, None], at[:, 2] + 0.055 + 0.10 * (1 - (d / wide.mean(1)) ** 2)]
    p = p[np.hypot(*(p[:, :2] - np.asarray(eye, float)[:2]).T) < 32]
    if not len(p):
        return
    shelf = bpy.data.collections.new("crumbs")
    rows = [(0.5 * math.cos(a) * w, 0.22 * math.sin(a) * w, h) for h, w in ((0, 0.8), (0.16, 1.0), (0.30, 0.55)) for a in np.linspace(0, math.tau, 6, endpoint=False)]
    faces = [(6 * j + i, 6 * j + (i + 1) % 6, 6 * j + 6 + (i + 1) % 6, 6 * j + 6 + i) for j in (0, 1) for i in range(6)] + [tuple(range(12, 18))]
    for k in range(3):
        mesh = bpy.data.meshes.new(f"crumb{k}")
        mesh.from_pydata([(x * (1 + 0.3 * math.sin(5 * x + k)), y + 0.1 * math.sin(4 * x + 2 * k), z) for x, y, z in rows], [], faces)
        mesh.materials.append(kit.plain("crumb", (0.012, 0.012, 0.012), 0.6))
        shelf.objects.link(bpy.data.objects.new(f"crumb{k}", mesh))
    stones = pick.random(len(p)) < 0.10
    size = pick.lognormal(-3.9, 0.45, len(p))
    scatter("crumbs", p[~stones], np.stack([size[~stones]] * 3, -1), shelf, spot)
    if "pebble" in shelves and stones.any():
        big = pick.uniform(0.25, 0.7, stones.sum())
        scatter("stones", p[stones], np.stack([big] * 3, -1), shelves["pebble"], spot)


# --- what grows ---------------------------------------------------------------------------------------


def leaves():
    p = metal.Paint("leaves")
    own = p.node("ObjectInfo").outputs["Random"]
    cloud = p.noise(0.8, detail=6)
    colour = p.mix(own, (0.014, 0.030, 0.007), (0.052, 0.062, 0.016))
    colour = p.mix(p.math("GREATER_THAN", p.math("FRACT", p.math("MULTIPLY", own, 17.3)), 0.90), colour, (0.085, 0.055, 0.014))  # one in ten is already turning
    colour = p.mix(p.between(cloud, 0.42, 0.62, 0, 0.8), colour, (0.006, 0.009, 0.003))
    return p.finish(Base_Color=colour, Roughness=0.7, Specular_IOR_Level=0.2)


def oaks(look) -> list:
    """Ten oaks, grown branch by branch by f1-round2 (see `oaks.py`). One unit wide and high: a copy brings its own size."""
    file = FOLDER[0] / "oaks.npz"
    if not file.exists():
        return []
    d, shapes, bark = np.load(file), [], metal.Paint("bark")
    bark = bark.finish(Base_Color=(0.040, 0.032, 0.024), Roughness=0.9)
    for n in range(10):
        v, q, t, m = (d[f"{n}/{k}"] for k in "vqtm")
        mesh = bpy.data.meshes.new(f"oak{n}")
        mesh.vertices.add(len(v))
        mesh.vertices.foreach_set("co", v.ravel())
        corners = np.r_[q.ravel(), t.ravel()].astype(np.int32)
        starts = np.r_[np.arange(len(q)) * 4, len(q) * 4 + np.arange(len(t)) * 3].astype(np.int32)
        mesh.loops.add(len(corners))
        mesh.loops.foreach_set("vertex_index", corners)
        mesh.polygons.add(len(starts))
        mesh.polygons.foreach_set("loop_start", starts)
        mesh.materials.append(bark)
        mesh.materials.append(look)
        mesh.polygons.foreach_set("material_index", (m == 1).astype(np.int32))
        mesh.update(calc_edges=True)
        shapes.append(mesh)
    return shapes


def crowns(count: int, look) -> list:
    """Trees as one sees them from a hundred metres and more: heaps of leaves with holes, no two alike."""
    shapes = []
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1)
    ball = bpy.context.object
    base = np.empty(len(ball.data.vertices) * 3)
    ball.data.vertices.foreach_get("co", base)
    base, faces = base.reshape(-1, 3), np.array([tuple(f.vertices) for f in ball.data.polygons])
    bpy.data.objects.remove(ball)
    for k in range(count):
        pick = np.random.default_rng((91, k))
        rows, sides, n = [], [], 0
        for j in range(int(pick.integers(7, 13))):
            r = pick.uniform(0.20, 0.36)
            a, out = pick.uniform(0, math.tau), pick.uniform(0.05, 0.36)
            middle = np.array((out * math.cos(a), out * math.sin(a), pick.uniform(0.34, 0.84)))
            rough = 1 + 0.30 * np.sin(base @ pick.normal(0, 5, 3) + pick.uniform(0, 6)) + pick.normal(0, 0.13, len(base))
            rows.append(middle + base * (r * rough)[:, None] * (1, 1, 0.8))
            sides.append(faces + n)
            n += len(base)
        mesh = bpy.data.meshes.new(f"crown{k}")
        mesh.from_pydata(np.concatenate(rows).tolist(), [], np.concatenate(sides).tolist())
        mesh.materials.append(look)
        shapes.append(mesh)
    return shapes


def inside(p: np.ndarray, shape: np.ndarray) -> np.ndarray:
    """Which of the points lie within an outline."""
    hit = np.zeros(len(p), bool)
    for a, b in zip(shape, np.roll(shape, -1, axis=0), strict=True):
        over = (a[1] > p[:, 1]) != (b[1] > p[:, 1])
        with np.errstate(divide="ignore", invalid="ignore"):
            hit ^= over & (p[:, 0] < (b[0] - a[0]) * (p[:, 1] - a[1]) / (b[1] - a[1]) + a[0])
    return hit


@cache
def planted() -> np.ndarray:
    """Every tree and bush: place, height, width. In the woods, along the hedges, alone, and in the country outside."""
    pick, rows = np.random.default_rng(52), []
    for shape, _, shut in things("wood"):
        if not shut:
            continue
        low, high = shape.min(0), shape.max(0)
        count = int(np.prod(high - low) / 34)
        p = pick.uniform(low, high, (min(count, 9000), 2))
        p = p[inside(p, shape)]
        rows.append(np.c_[p, pick.uniform(8, 16, len(p)), pick.uniform(8.5, 14, len(p))])
    for shape, _, _ in things("hedge"):
        way = np.r_[0, np.cumsum(np.hypot(*np.diff(shape, axis=0).T))]
        at = np.arange(0, way[-1], 2.3) + pick.uniform(-0.5, 0.5, len(np.arange(0, way[-1], 2.3)))
        p = np.stack([np.interp(at, way, shape[:, k]) for k in (0, 1)], -1) + pick.normal(0, 0.4, (len(at), 2))
        tall = np.where(pick.random(len(p)) < 0.07, pick.uniform(7, 13, len(p)), pick.uniform(1.8, 3.4, len(p)))
        rows.append(np.c_[p, tall, np.maximum(2.6, 0.62 * tall)])
    import country

    all_ = np.concatenate(rows + [country.hedges()])
    line = survey()["line"]
    free = cKDTree(line[::4, :2]).query(all_[:, :2])[0] > 13
    return all_[free]


def woods(spot: Spot, eye: Vector, reach=7000.0) -> int:
    """Trees as copies of fourteen crowns, set by one node tree: fifty thousand cost no more than fourteen."""
    p = planted()
    home = np.array((spot.turn.inverted() @ eye)[:2]) + spot.at[:2]
    p = p[np.hypot(*(p[:, :2] - home).T) < reach]
    look, shelf = leaves(), bpy.data.collections.new("crowns")
    for k, mesh in enumerate(oaks(look) or crowns(14, look)):
        shelf.objects.link(bpy.data.objects.new(f"crown{k:02}", mesh))
    return scatter("woods", np.c_[p[:, :2], height(p[:, 0], p[:, 1]) - 0.3], np.c_[p[:, 3], p[:, 3], p[:, 2] * 1.05], shelf, spot)


def scatter(name: str, points, sizes, shelf, spot: Spot, turned=None) -> int:
    """One copy of something from the shelf on each point, turned at random, in its own size."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(spot.local(points).tolist(), [], [])
    mesh.attributes.new("size", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(sizes, np.float32).ravel())
    turn = turned if turned is not None else np.random.default_rng(len(points)).uniform(0, math.tau, len(points))
    mesh.attributes.new("turn", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.stack([0 * turn, 0 * turn, turn], -1).astype(np.float32).ravel())
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    spot.hang(o)
    tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
    for way in ("INPUT", "OUTPUT"):
        tree.interface.new_socket("Geometry", in_out=way, socket_type="NodeSocketGeometry")
    come, go = tree.nodes.new("NodeGroupInput"), tree.nodes.new("NodeGroupOutput")
    put, kinds = tree.nodes.new("GeometryNodeInstanceOnPoints"), tree.nodes.new("GeometryNodeCollectionInfo")
    kinds.inputs["Collection"].default_value = shelf
    kinds.inputs["Separate Children"].default_value = kinds.inputs["Reset Children"].default_value = True
    put.inputs["Pick Instance"].default_value = True
    for word, socket in (("size", "Scale"), ("turn", "Rotation")):
        read = tree.nodes.new("GeometryNodeInputNamedAttribute")
        read.data_type = "FLOAT_VECTOR"
        read.inputs["Name"].default_value = word
        tree.links.new(read.outputs["Attribute"], put.inputs[socket])
    tree.links.new(come.outputs[0], put.inputs["Points"])
    tree.links.new(kinds.outputs[0], put.inputs["Instance"])
    tree.links.new(put.outputs[0], go.inputs[0])
    o.modifiers.new("scatter", "NODES").node_group = tree
    return len(points)


def parked(spot: Spot) -> None:
    """Lorries, tents, cars on the paved places behind the stands: small, many, in rows that are not straight."""
    pick, rows = np.random.default_rng(17), {"lorry": [], "car": []}
    for shape, _, shut in things("paved"):
        if not shut:
            continue
        low, high = shape.min(0), shape.max(0)
        a = pick.uniform(0, math.pi)
        for kind, apart, share in (("lorry", (17.0, 4.2), 0.16), ("car", (5.6, 2.9), 0.62)):
            u, v = np.meshgrid(np.arange(-260, 260, apart[0]), np.arange(-260, 260, apart[1]))
            p = np.stack([u.ravel(), v.ravel()], -1) @ np.array(((math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)))) + (low + high) / 2
            p = p[inside(p, shape) & (pick.random(len(p)) < share) & (gaussian_field(p) > (0.15 if kind == "lorry" else -0.35))]
            rows[kind] += [(*q + pick.normal(0, 0.3, 2), a + pick.normal(0, 0.03)) for q in p]
    main = cKDTree(survey()["line"][::4, :2])
    for kind, (long, wide, tall) in (("lorry", (13.5, 2.55, 3.9)), ("car", (4.4, 1.8, 1.45))):
        points, faces, kinds = [], [], []
        for x, y, a in rows[kind]:
            if main.query((x, y))[0] < 24:
                continue
            first, z = len(points), float(height(x, y))
            c, s = math.cos(a), math.sin(a)
            points += [(x + c * i * long / 2 - s * j * wide / 2, y + s * i * long / 2 + c * j * wide / 2, z + k * tall) for i in (-1, 1) for j in (-1, 1) for k in (0, 1)]
            faces += [tuple(first + q for q in f) for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3))]
            kinds += [int(pick.integers(4))] * 5
            if kind == "car":  # bonnet, cabin, boot: from the air that is a car, a box is a box
                n, colour = len(points), kinds[-1]
                points[first:] = [(px, py, z + (pz - z) * 0.60) for px, py, pz in points[first:]]
                points += [(x + c * (i * 1.15 - 0.15) * (0.80 if k else 1) - s * j * (0.70 if k else 0.84), y + s * (i * 1.15 - 0.15) * (0.80 if k else 1) + c * j * (0.70 if k else 0.84), z + (1.45 if k else 0.86)) for i in (-1, 1) for j in (-1, 1) for k in (0, 1)]
                faces += [tuple(n + q for q in f) for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3))]
                kinds += [4] * 4 + [colour]
        if points:
            o = solid(kind, np.array(points), faces, worn(f"{kind}0", (0.42, 0.42, 0.42)), spot)
            for k, colour in enumerate(((0.04, 0.045, 0.06), (0.22, 0.02, 0.015), (0.10, 0.11, 0.12)), 1):
                o.data.materials.append(worn(f"{kind}{k}", colour))
            o.data.materials.append(kit.plain("car glass", (0.012, 0.015, 0.018), 0.08))
            o.data.polygons.foreach_set("material_index", kinds)


def gaussian_field(p: np.ndarray) -> np.ndarray:
    """Slow waves over the land: where people gather, and where nobody is."""
    return np.sin(p[:, 0] / 37 + 1.3) * np.cos(p[:, 1] / 29) + 0.5 * np.sin((p[:, 0] - p[:, 1]) / 17)
