"""The pit garage: one lamp after another finds the car, then the door goes up and the evening comes in.

The sky outside follows `evening()` of RallyBench by Matthew Abides (MIT, see licenses/), written anew for our nodes: "Garuda".

python apps/team/cinema/box.py <car.npz> <art folder> <out folder> <shot> [--at .5 | --run COUNT FIRST LAST EVERY]

The six shots `g_...` are one camera move; `whole` counts through them and `door` follows on. Places are in mm of the
car from its front axle. The door is before its nose, at x = DOOR; the sun stands 6 degrees left of its middle.
"""

import math
import sys
from functools import cache
from pathlib import Path

import bpy
import kit
import metal
import numpy as np
import shoot
import take
from kit import COLD, MIDDLE, SCALE, WARM, WHITE, plain
from mathutils import Matrix, Vector
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import binary_dilation, label
from take import LONG, box, lamp, smooth, tube

SHOTS = ("g_line", "g_name", "g_wheel", "g_number", "g_crest", "g_go", "door")
DOOR, BACK, SIDE, HIGH = -300.0, 360.0, 176.0, 166.0  # the room
OPEN = (100.0, 120.0)  # half the width of the door, and its height: 5 x 3 metres in the film
SUN = Vector((-math.cos(math.radians(6)) * math.cos(math.radians(6)), -math.sin(math.radians(6)) * math.cos(math.radians(6)), math.sin(math.radians(6))))
GOLDEN = (1.0, 0.64, 0.28)
FEATHER = (586, 860)  # a point inside the longest loose feather of the crest, in its height map


def whole(shot: str, f: float) -> float:
    return f + sum(LONG[s] for s in SHOTS[: SHOTS.index(shot)])


UP = whole("door", 0)  # the picture on which the door begins

# --- the camera ------------------------------------------------------------------------------------

# Picture, eye, what it looks at, lens, opening. Between them it never stops, and it slows down where there is something to read.
WAY = [
    (-1, (-150, -110, 15), (40, 13, 26), 14, 4.0),
    (24, (-36, -112, 26), (64, -6, 29), 24, 4.0),
    (53, (92, -97, 38), (115, -13, 34.5), 50, 5.6),
    (88, (110, -94, 37), (118, -13, 34.5), 50, 5.6),
    (119, (24, -86, 22), (4, -33, 15), 40, 5.6),
    (141, (-4, -79, 18), (-1, -33, 14.4), 40, 5.6),
    (174, (87, -43, 92), (109, -3, 42), 35, 5.6),
    (187, (93, -41, 93.5), (110, -2, 42), 35, 5.6),
    (206, (76, -76, 37), (88, -14, 30), 50, 5.6),
    (224, (81, -73, 34), (87, -14, 29.6), 50, 5.6),
    (243, (112, -74, 27), (20, 6, 27), 32, 4.0),
    (UP - 1, (163, -63, 15), (-300, 2, 31), 20, 4.5),  # along the golden flank, into the door: the sun must find the car, not only the floor
    (UP + 12, (161, -63, 15), (-300, 2, 31), 21, 4.5),
    (UP + 60, (141, -62, 14.5), (-300, 4, 42), 32, 4.5),
]


@cache
def way():
    f, rows = [w[0] for w in WAY], [[*eye, *look, math.log(lens), stop] for _, eye, look, lens, stop in WAY]
    return PchipInterpolator(f, rows)


def eye(shot: str, f: float):
    v = way()(whole(shot, f))
    look = Vector(v[3:6])
    return Vector(v[:3]), look, math.exp(v[6]), float(v[7]), look


# --- the car ---------------------------------------------------------------------------------------


def one_feather_less(file: Path) -> None:
    """The longest feather of the right wing is not in the crest yet: it is the one that wrote the first line."""
    cuts = dict(np.load(file))
    pieces, _ = label(cuts["crest/depth"] > 1600)
    gone = binary_dilation(pieces == pieces[FEATHER], iterations=14)
    cuts["crest/depth"] = np.where(gone, 0, cuts["crest/depth"]).astype(cuts["crest/depth"].dtype)
    old = bpy.data.objects["crest"]
    look = old.data.materials[0]
    bpy.data.objects.remove(old)
    shoot.engraved(cuts, "crest", "side", look)


# --- what the room is made of ------------------------------------------------------------------------


def painted_floor():
    """Grey floor paint of a pit: rolled on, shiny, cut by joints, with the black of old starts and the wet of today."""
    p = metal.Paint("pit floor")
    x, y, _ = p.node("SeparateXYZ", p.place).outputs
    cloud, fine, sand = p.noise(1.4, detail=7), p.noise(0.05, detail=5), p.noise(0.012, detail=3)
    roller = p.noise(0.30, (0.12, 1, 1), detail=3)
    colour = p.mix(p.between(cloud, 0.3, 0.7, 0, 1), (0.070, 0.071, 0.078), (0.118, 0.118, 0.126))
    # Where cars rolled in, year after year: two bands that wander, torn by their own tread.
    tracks = 0.0
    for middle, wide, seed in ((-24.5, 9, 0.0), (24.5, 9, 3.1), (-44, 7, 7.7), (39, 8, 5.2)):
        off = p.math("ADD", p.math("SUBTRACT", y, middle * SCALE), p.math("MULTIPLY", p.math("SINE", p.math("ADD", p.math("MULTIPLY", x, 0.5), seed)), 0.07))
        band = p.between(p.math("ABSOLUTE", off), wide * SCALE * 0.55, wide * SCALE * 1.05, 1, 0)
        tracks = p.math("MAXIMUM", tracks, band)
    torn = p.between(p.noise(0.16, (0.10, 1.6, 1), detail=6, rough=0.7), 0.44, 0.66, 0, 0.85)
    tracks = p.math("MULTIPLY", tracks, torn)
    colour = p.mix(tracks, colour, (0.016, 0.016, 0.017))
    chip = p.between(p.noise(0.055, detail=7, rough=0.7), 0.67, 0.69, 0, 1)
    colour = p.mix(chip, colour, (0.17, 0.16, 0.145))
    stain = p.between(p.noise(0.7, detail=8, warp=0.8), 0.56, 0.72, 0, 0.7)
    colour = p.mix(stain, colour, (0.045, 0.042, 0.038))
    # Joints every 4 metres, filled with what the broom did not get.
    joint = 0.0
    for way_, step in ((x, 4.0), (y, 4.0)):
        near = p.math("ABSOLUTE", p.math("SUBTRACT", p.math("FRACT", p.math("ADD", p.math("DIVIDE", way_, step), 0.37)), 0.5))
        joint = p.math("MAXIMUM", joint, p.between(near, 0.0008, 0.0022, 1, 0))
    colour = p.mix(joint, colour, (0.008, 0.008, 0.008))
    low = p.noise(1.9, (0.7, 1.2, 1), detail=2)
    wet = p.between(p.math("ADD", low, p.math("MULTIPLY", p.between(x, DOOR * SCALE, (DOOR + 190) * SCALE, 0.17, 0.0), 1.0)), 0.60, 0.64, 0, 1)
    colour = p.mix(p.math("MULTIPLY", wet, 0.55), colour, (0.02, 0.02, 0.021))
    rough = p.math("ADD", p.between(roller, 0.3, 0.7, 0.20, 0.34), p.between(fine, 0.35, 0.7, 0, 0.16))
    rough = p.mix(tracks, rough, 0.58)
    rough = p.mix(chip, rough, 0.75)
    rough = p.mix(wet, rough, 0.035)
    dry = p.math("SUBTRACT", 1.0, wet)
    normal = p.relief(p.math("MULTIPLY", sand, dry), 0.0012, 0.30)
    normal = p.relief(p.math("MAXIMUM", chip, joint), 0.004, 0.6, normal, sunk=True)
    return p.finish(Base_Color=colour, Roughness=rough, Normal=normal)


def panel(name: str, light, dark, rough=0.42):
    """Sprayed sheet metal: a little uneven in tone, dusty above, kicked below, with runs where water came down."""
    p = metal.Paint(name)
    _, _, z = p.node("SeparateXYZ", p.place).outputs
    cloud, run, hand = p.noise(0.8, detail=6), p.noise(0.09, (1, 1, 0.05), detail=6), p.noise(0.16, detail=6, warp=0.9)
    colour = p.mix(p.between(cloud, 0.3, 0.7, 0, 1), light, dark)
    colour = p.mix(p.between(run, 0.56, 0.74, 0, 0.4), colour, tuple(0.35 * v for v in dark))
    foot = p.between(p.math("ADD", z, p.math("MULTIPLY", hand, 0.8)), 0.45, 1.1, 0.75, 0)
    colour = p.mix(foot, colour, (0.045, 0.040, 0.034))
    edge = p.rounded(0.006, 4)
    colour = p.mix(p.math("MULTIPLY", p.edges(edge), p.between(hand, 0.45, 0.62, 0, 0.8)), colour, (0.30, 0.29, 0.28))
    shine = p.math("ADD", p.between(hand, 0.35, 0.68, rough - 0.10, rough + 0.14), p.math("MULTIPLY", foot, 0.2))
    return p.finish(Base_Color=colour, Roughness=shine, Normal=p.relief(cloud, 0.01, 0.12, edge))


def blanket():
    """The quilted cover that keeps a tyre hot: dark cloth, sewn in squares, pale along its folds."""
    b = metal.Paint("blanket")
    weave, fold = b.noise(0.006, detail=2), b.noise(0.16, detail=5, warp=1.0)
    colour = b.mix(b.between(fold, 0.38, 0.66, 0, 1), (0.020, 0.021, 0.026), (0.055, 0.057, 0.066))
    return b.finish(Base_Color=colour, Roughness=0.86, Sheen_Weight=0.25, Normal=b.relief(weave, 0.002, 0.5, b.relief(fold, 0.03, 0.7)))


def tape():
    """Yellow floor tape: wheels and shoes have eaten holes in it and ground black into it."""
    t = metal.Paint("floor tape")
    eaten = t.between(t.noise(0.07, detail=8, rough=0.72), 0.53, 0.56, 0, 1)
    dirt = t.between(t.noise(0.35, detail=7, warp=0.7), 0.36, 0.70, 0.12, 0.85)
    colour = t.mix(dirt, (0.44, 0.27, 0.025), (0.085, 0.060, 0.022))
    colour = t.mix(eaten, colour, (0.055, 0.055, 0.058))
    return t.finish(Base_Color=colour, Roughness=t.mix(eaten, 0.55, 0.34), Normal=t.relief(eaten, 0.002, 0.8, sunk=True))


class Looks:
    """All materials of the room, made once for each picture."""

    def __init__(self) -> None:
        self.wall = panel("pit wall", (0.20, 0.205, 0.215), (0.15, 0.153, 0.16))
        self.dark = panel("pit dark", (0.030, 0.032, 0.036), (0.020, 0.021, 0.024))
        self.chest = panel("chest", (0.034, 0.036, 0.042), (0.024, 0.025, 0.029), 0.30)
        self.red = panel("chest red", (0.26, 0.022, 0.014), (0.17, 0.014, 0.010), 0.30)
        self.door = panel("door panel", (0.13, 0.135, 0.145), (0.095, 0.098, 0.105))
        self.steel, self.rubber, self.blanket = metal.steel(), plain("hose", (0.018, 0.018, 0.019), 0.5), blanket()
        self.tape, self.cloth = tape(), plain("rag", (0.16, 0.16, 0.15), 0.95)
        self.orange = plain("strap", (0.30, 0.075, 0.015), 0.8)


def walls(look: Looks, lift: float) -> None:
    """Sheets of 1.2 m on a frame, a dark band below, beams above. `lift` says how many mm the door is up."""
    pick = np.random.default_rng(31)
    for side in (-1, 1):
        x = DOOR
        while x < BACK:
            out = side * (SIDE + pick.uniform(-0.15, 0.15))
            low, high = sorted((out, out + side * 3))
            box((x + 0.3, low, 30), (x + 47.7, high, HIGH), look.wall)
            box((x + 0.3, low, 0), (x + 47.7, high, 29.4), look.dark)
            x += 48
        low, high = sorted((side * (SIDE + 3), side * (SIDE + 9)))
        box((DOOR - 6, low, -1), (BACK + 9, high, HIGH + 4), look.dark)
        box((DOOR, side * (SIDE - 1) - 1.2, 28.6), (BACK, side * (SIDE - 1) + 1.2, 31), look.steel)
    box((BACK, -SIDE - 9, -1), (BACK + 9, SIDE + 9, HIGH + 4), look.wall)
    box((DOOR - 6, -SIDE - 9, HIGH), (BACK + 9, SIDE + 9, HIGH + 6), look.dark)
    for x in range(int(DOOR) + 50, int(BACK), 74):
        box((x - 2, -SIDE, HIGH - 9), (x + 2, SIDE, HIGH), look.dark)
    for y, r in ((-92, 2.4), (-84, 1.2), (70, 3.6), (118, 1.0)):
        tube((DOOR, y, HIGH - 13), (BACK, y, HIGH - 13), r, look.steel if r < 2 else look.dark)
    # The front: a pillar on each side, a beam, the rails of the door with their bolts.
    for side in (-1, 1):
        low, high = sorted((side * OPEN[0], side * (SIDE + 9)))
        box((DOOR - 6, low, -1), (DOOR, high, HIGH + 4), look.wall)
        low, high = sorted((side * (OPEN[0] - 1.5), side * (OPEN[0] + 3.5)))
        box((DOOR, low, 0), (DOOR + 4.5, high, OPEN[1] + 26), look.steel)
        for k in range(8):
            tube((DOOR + 4.3, side * (OPEN[0] + 1.6), 9 + 15 * k), (DOOR + 5.1, side * (OPEN[0] + 1.6), 9 + 15 * k), 0.55, look.dark)
    box((DOOR - 6, -OPEN[0], OPEN[1]), (DOOR, OPEN[0], HIGH + 4), look.wall)
    for k in range(8):  # leaves of 375 mm with a groove between them; above the beam they lie back under the roof
        z = k * 15.2 + lift
        if z < OPEN[1] + 8:
            box((DOOR + 0.6, -OPEN[0] + 0.8, z + 0.35), (DOOR + 2.6, OPEN[0] - 0.8, z + 15.0), look.door)
            box((DOOR + 2.6, -OPEN[0] + 2, z + 2.2), (DOOR + 3.3, OPEN[0] - 2, z + 3.4), look.door)
        else:
            box((DOOR + 4 + z - OPEN[1], -OPEN[0] + 0.8, OPEN[1] + 23), (DOOR + 18.7 + z - OPEN[1], OPEN[0] - 0.8, OPEN[1] + 25), look.door)
    box((DOOR + 0.4, -OPEN[0] + 0.8, lift - 0.05), (DOOR + 2.8, OPEN[0] - 0.8, lift + 0.5), look.rubber)


def chest(x: float, y: float, wide: float, high: float, look, steel, seed: int, side=1) -> None:
    """A roller chest against a wall: drawers of many heights, one not quite shut, things on its lid."""
    pick = np.random.default_rng((5, seed))
    deep, face = 22.0, y - side * 22.0
    low, top = sorted((y, face))
    box((x, low, 4), (x + wide, top, high), look)
    for px in (x + 4, x + wide - 4):
        for py in (low + 4, top - 4):
            tube((px - 0.8, py, 1.9), (px + 0.8, py, 1.9), 1.9, plain("castor", (0.015, 0.015, 0.016), 0.6))
    z, rows = 6.0, []
    while z < high - 5:
        rows.append(min(pick.choice((4.5, 6.0, 9.0)), high - 2 - z))
        z += rows[-1]
    z, open_ = 6.0, pick.integers(0, len(rows))
    for k, tall in enumerate(rows):
        out = pick.uniform(0.0, 0.25) + (5.0 if k == open_ and seed % 3 == 0 else 0)
        near, far = sorted((face, face - side * (1.0 + out)))
        box((x + 1, near, z + 0.35), (x + wide - 1, far, z + tall - 0.35), look)
        a, b = sorted((face - side * (1.0 + out), face - side * (2.0 + out)))
        box((x + 3, a, z + tall - 1.5), (x + wide - 3, b, z + tall - 0.9), steel)
        z += tall
    spot = x + 2
    while spot < x + wide - 6:  # tins, boxes, a wheel gun lying down
        w, h, kind = pick.uniform(3, 9), pick.uniform(2, 11), pick.random()
        middle = (low + top) / 2 + pick.uniform(-5, 5)
        if kind < 0.45:
            box((spot, middle - 3, high), (min(spot + w, x + wide), middle + 3, high + h), plain(f"thing{pick.integers(4)}", ((0.05, 0.05, 0.055), (0.20, 0.19, 0.17), (0.02, 0.05, 0.10), (0.30, 0.10, 0.02))[pick.integers(4)], 0.5))
        elif kind < 0.8:
            r = min(w, 5) / 2
            tube((spot + r, middle, high), (spot + r, middle, high + h), r, steel)
            tube((spot + r, middle, high + h), (spot + r, middle, high + h + 0.9), r * 0.5, plain("lid", (0.02, 0.02, 0.02), 0.5))
        spot += w + pick.uniform(1, 9)


def tyre(where, r: float, wide: float, along, look: Looks, covered: bool) -> None:
    """A spare wheel. Covered, it wears its blanket: a sleeve sewn in segments, a strap, a cable that leaves it."""
    c, axis = Vector(where), Vector(along).normalized()
    across = axis.cross(Vector((0, 0, 1)))
    across = across.normalized() if across.length > 0.1 else Vector((1, 0, 0))
    up = axis.cross(across).normalized()
    n, rows = 96, []
    for u, k in ((-0.5, 0.62), (-0.5, 0.86), (-0.44, 0.985), (-0.2, 1.0), (0, 1.0), (0.2, 1.0), (0.44, 0.985), (0.5, 0.86), (0.5, 0.62)):
        for q in range(n):
            a = math.tau * q / n
            puff = 1 + (0.030 * abs(math.sin(6 * a)) ** 0.5 if covered and k > 0.9 else 0)
            rows.append(c + axis * (u * wide * (1.1 if covered else 1)) + (across * math.cos(a) + up * math.sin(a)) * r * k * puff)
    faces = [(j * n + q, j * n + (q + 1) % n, (j + 1) * n + (q + 1) % n, (j + 1) * n + q) for j in range(8) for q in range(n)]
    o = take.mesh("spare", rows, faces, look.blanket if covered else look.rubber)
    o.data.shade_smooth()
    for side in (-1, 1):
        tube(c + axis * (side * wide * 0.30), c + axis * (side * wide * 0.42), r * 0.66, look.dark)
        tube(c + axis * (side * wide * 0.42), c + axis * (side * wide * 0.50), r * 0.16, look.steel)
    if covered:
        hoop(c, across, up, axis, r * 1.035, 0.7, look.orange)


def hoop(c, across, up, axis, r: float, wide: float, look) -> None:
    n = 96
    rows = [c + axis * u + (across * math.cos(math.tau * q / n) + up * math.sin(math.tau * q / n)) * r for u in (-wide, wide) for q in range(n)]
    take.mesh("hoop", rows, [(q, (q + 1) % n, n + (q + 1) % n, n + q) for q in range(n)], look)


def rope(points, r: float, look) -> None:
    """A hose or cable through these points, smooth."""
    curve = bpy.data.curves.new("rope", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution, curve.resolution_u = "3D", r * SCALE, 3, 10
    line = curve.splines.new("BEZIER")
    line.bezier_points.add(len(points) - 1)
    for b, p in zip(line.bezier_points, points, strict=True):
        b.co, b.handle_left_type, b.handle_right_type = take.spot(p), "AUTO", "AUTO"
    curve.materials.append(look)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("rope", curve))


def things(now: float, look: Looks) -> None:
    """Nobody is here. But somebody was: that is what each of these says."""
    for k, (x, wide, high, red) in enumerate(((-262, 46, 40, 0), (-205, 30, 62, 1), (-168, 52, 40, 0), (-60, 52, 38, 0), (-4, 34, 56, 0), (190, 40, 40, 1), (236, 56, 60, 0))):
        chest(x, SIDE - 2, wide, high, look.red if red else look.chest, look.steel, k)
    for k, (x, wide, high) in enumerate(((-250, 50, 44), (-190, 36, 58), (210, 60, 42))):
        chest(x, -SIDE + 2, wide, high, look.chest, look.steel, 20 + k, side=-1)
    # Four wheels in their hot covers, one without, none where the other stands.
    for x, y, z, covered, turn_ in ((54, 146, 14.6, 1, 0.10), (74, 148, 14.6, 1, -0.06), (93, 144, 14.6, 1, 0.16), (66, 147, 42.0, 1, 0.02), (122, 138, 14.2, 0, 0.5)):
        tyre((x, y, z), 14.2, 15.5, (math.cos(turn_), math.sin(turn_), 0), look, bool(covered))
    for x in (54, 74, 93):
        rope([(x, 146, 29), (x + 3, 156, 24), (x + 6, 168, 8), (x + 30, 172, 1), (x + 90, 172, 1)], 0.45, look.rubber)
    steam(now)
    # A hose that somebody let go of a moment ago: it swings out its last two centimetres.
    swing = 9 * math.exp(-max(0.0, now) / 120) * math.sin(now / 24 * math.tau / 2.9 + 0.7)
    reel = Vector((112, 78, HIGH - 16))
    tube(reel + Vector((-4, 0, 0)), reel + Vector((4, 0, 0)), 9, look.dark)
    hang = [reel + Vector((0.5 * math.sin(k) + swing * (k / 7) ** 2, -9 + swing * 0.35 * (k / 7) ** 2, -17 * k)) for k in range(8)]
    rope(hang, 0.75, look.rubber)
    tube(hang[-1], hang[-1] + Vector((swing * 0.05, 0, -6)), 1.3, look.steel)
    rope([(-120, 150, 1), (-90, 110, 0.8), (-46, 96, 0.8), (10, 92, 0.8), (40, 104, 0.8), (22, 126, 0.8), (-30, 122, 0.8), (-52, 150, 1)], 0.75, look.rubber)
    floor_things(look)
    # The jack under no car, boards on the wall, a fire bottle, a shelf lamp that is off.
    tube((-96, 64, 3), (-60, 58, 3), 1.1, look.steel)
    tube((-60, 58, 3), (-30, 54, 26), 0.9, look.steel)
    tube((-33, 49, 26), (-27, 59, 26), 0.9, look.rubber)
    for side in (-1, 1):
        tube((-96, 64 + side * 7, 3), (-96, 64 + side * 8.5, 3), 3, look.rubber)
    for x, y, r, h in ((-292, 131, 4.2, 25),):
        tube((x + 6, y, 1), (x + 6, y, h), r, plain("bottle", (0.34, 0.018, 0.012), 0.28))
        tube((x + 6, y, h), (x + 6, y, h + 4), r * 0.35, look.dark)
    box((DOOR + 0.4, 124, 66), (DOOR + 2.2, 160, 92), plain("board", (0.34, 0.33, 0.30), 0.6))
    box((DOOR + 0.4, -164, 58), (DOOR + 2.2, -122, 98), look.dark)
    for k in range(5):  # on it hang spanners, one is missing
        if k != 3:
            box((DOOR + 2.2, -158 + 7.5 * k, 84 - 3 * k), (DOOR + 2.9, -156 + 7.5 * k, 95), look.steel)


def floor_things(look: Looks) -> None:
    """Tape with its worn places, wet steps from the door to the seat and back, a rag, nuts."""
    pick = np.random.default_rng(8)
    for y in (-56, 56):
        x = -190.0
        while x < 200:
            long = pick.uniform(9, 26)
            if pick.random() < 0.86:
                box((x, y - 1.5 + pick.uniform(-0.1, 0.1), 0.005), (x + long - pick.uniform(0.05, 0.8), y + 1.5, 0.045), look.tape)
            x += long
    wet = plain("step", (0.022, 0.022, 0.023), 0.06)
    for k in range(15):  # size 43, and drier with each step
        u, side = k / 14, (-1) ** k
        c = np.array((-286 + 290 * u, -88 + 34 * u + 9 * math.sin(3 * u) + 3.6 * side))
        a = 0.12 * side + 0.16 * math.cos(3 * u)
        for middle, long, wide in ((3.0, 3.4, 1.95), (-3.3, 1.7, 1.55)):  # ball and heel
            rows = []
            for q in range(26):
                t = math.tau * q / 26
                worn = (1 - 0.45 * u) * (1 + 0.16 * u * pick.normal())
                p = np.array((middle + long * math.cos(t) * worn, wide * math.sin(t) * worn))
                rows.append((c[0] - p[0] * math.cos(a) - p[1] * math.sin(a), c[1] - p[0] * math.sin(a) + p[1] * math.cos(a), 0.012))
            take.mesh("step", rows, [tuple(range(26))], wet)
    for x, y in ((-58, -61), (-51, -66), (-70, 47)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.62 * SCALE, depth=0.6 * SCALE, location=take.spot((x, y, 0.3)), rotation=(0, 0, x))
        bpy.context.object.data.materials.append(look.steel)
    n, rows = 34, []
    for j in range(n):
        for i in range(n):
            u, v = i / (n - 1) - 0.5, j / (n - 1) - 0.5
            fold = 2.0 * abs(math.sin(5 * u + 3 * v + math.sin(7 * v))) * (1 - 2.6 * (u * u + v * v))
            rows.append((-206 + 15 * u + 2 * v, -71 + 11 * v - 3 * u, 0.12 + max(0.0, fold)))
    o = take.mesh("rag", rows, [(k, k + 1, k + n + 1, k + n) for k in range(n * (n - 1)) if (k + 1) % n], look.cloth)
    o.data.shade_smooth()


def steam(now: float) -> None:
    """A breath over the hot covers: thin sheets, one behind the other, torn by slow noise. No volume."""
    look = metal.Paint("steam")
    tree, body = look.mat.node_tree, look.body
    place = look.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    room = look.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    x, _, z = look.node("SeparateXYZ", place).outputs
    moved = look.node("VectorMath", room, (0.012 * now, 0.0, -0.022 * now), operation="ADD").outputs[0]
    cloud = look.node("TexNoise", moved)
    cloud.inputs["Scale"].default_value, cloud.inputs["Detail"].default_value, cloud.inputs["Distortion"].default_value = 2.2, 5, 1.1
    thick = look.between(cloud.outputs[0], 0.46, 0.72, 0, 1)
    for way_, low, high in ((look.math("ABSOLUTE", x), 0.25, 1.0), (look.math("ABSOLUTE", z), 0.2, 1.0)):
        thick = look.math("MULTIPLY", thick, look.between(way_, low, high, 1, 0))
    clear, white = look.nodes.new("ShaderNodeBsdfTransparent"), look.nodes.new("ShaderNodeBsdfTranslucent")
    white.inputs[0].default_value = (0.8, 0.82, 0.85, 1)
    both = look.nodes.new("ShaderNodeMixShader")
    tree.links.new(look.math("MULTIPLY", thick, 0.34), both.inputs[0])
    tree.links.new(clear.outputs[0], both.inputs[1])
    tree.links.new(white.outputs[0], both.inputs[2])
    tree.links.new(both.outputs[0], look.nodes["Material Output"].inputs[0])
    tree.nodes.remove(body)
    for k, (px, y, wide, high) in enumerate(((60, 128, 34, 30), (84, 134, 30, 36), (72, 152, 40, 30))):
        bpy.ops.mesh.primitive_plane_add(size=2, location=take.spot((px, y, 58 + 5 * k)), rotation=(math.pi / 2, 0, 0.15 * k))
        o = bpy.context.object
        o.scale = (wide * SCALE, high * SCALE, 1)
        o.data.materials.append(look.mat)
        o.visible_shadow = False


# --- light -----------------------------------------------------------------------------------------

# When it comes on, from where to where, half its thickness, how bright, what colour. The first is the golden line of the film:
# level in the first picture, as the last stroke of the feather was.
LAMPS = [
    (-2, (61, -161, 76), (-107, 99, 76), 1.5, 6.0, GOLDEN),
    (49, (-150, 128, 148), (-40, 130, 148), 1.5, 5.0, (0.80, 0.92, 1.0)),
    (115, (-58, -128, 139), (34, -122, 139), 1.5, 5.5, (1.0, 0.95, 0.86)),
    (165, (142, 96, 148), (142, 150, 141), 1.5, 2.0, (1.0, 0.78, 0.52)),  # the old one: it never gets bright
    (198, (196, 40, 146), (300, 52, 146), 1.5, 5.0, (0.86, 0.96, 0.94)),
]


def lit(k: int, now: float) -> float:
    """A tube does not come on, it tries: two or three blinks, each its own, then it warms up."""
    since = now - LAMPS[k][0]
    if since < 0:
        return 0.0
    if k == 0:
        return 0.55 + 0.45 * smooth(since, 0, 14)
    pick = np.random.default_rng((3, k))
    tries = int(pick.integers(5, 10))
    if since < tries:
        return float((pick.random(12) < 0.45)[int(since)]) * 0.55
    return 0.72 + 0.28 * smooth(since, tries, tries + 22) + 0.02 * kit.sway(since / 24 * 3, k)


def tubes(now: float, look: Looks, left: float) -> None:
    for k, (_, a, b, r, glow, colour) in enumerate(LAMPS):
        on, a, b = lit(k, now), Vector(a), Vector(b)
        glass = bpy.data.materials.new("tube glass")
        skin = glass.node_tree.nodes["Principled BSDF"]
        skin.inputs["Base Color"].default_value, skin.inputs["Roughness"].default_value = (0.5, 0.5, 0.5, 1), 0.25
        skin.inputs["Emission Color"].default_value, skin.inputs["Emission Strength"].default_value = (*colour, 1), glow * on
        glass.cycles.emission_sampling = "NONE"  # the lamp beside it does the work
        tube(a, b, r, glass)
        way_ = (b - a).normalized()
        for end, out in ((a, -1), (b, 1)):
            tube(end, end + way_ * out * 4, r * 1.25, look.dark)
            tube(end - way_ * out * 9 + Vector((0, 0, r)), end - way_ * out * 9 + Vector((0, 0, HIGH - end.z)), 0.25, look.steel)
        tube(a + Vector((0, 0, r * 1.5)), b + Vector((0, 0, r * 1.5)), r * 0.7, look.dark)
        if on:
            sheet(a, b, 6 * r, glow * on * left * (26.0 if k else 9.0), colour)


def sheet(a: Vector, b: Vector, wide: float, glow: float, colour) -> None:
    """The light of a tube: an area lamp as long as it is, that shines down and is not seen in metal (the tube is)."""
    o = lamp((a + b) / 2 - Vector((0, 0, 3)), (a + b) / 2 - Vector((0, 0, 50)), ((b - a).length, wide), glow, colour)
    o.rotation_euler = Matrix((ahead := (b - a).normalized(), Vector((0, 0, 1)).cross(ahead).normalized(), Vector((0, 0, 1)))).transposed().to_euler()
    o.visible_glossy = False


def faced(lens, at, around: float) -> Vector:
    """Which way the metal faces there: the mean of many looks at it, so that no wall of a cut decides alone."""
    scene, solid, eye_, total = bpy.context.scene, bpy.context.evaluated_depsgraph_get(), take.spot(lens), Vector((0, 0, 0))
    for k in range(40):
        a, r = k * 2.4, around * math.sqrt(k / 40)
        aim = (take.spot(Vector(at) + Vector((r * math.cos(a), 0, 0.3 * r * math.sin(a)))) - eye_).normalized()
        hit, _, normal, *_ = scene.ray_cast(solid, eye_, aim)
        if hit:
            total += normal
    return total.normalized()


def found(now: float, left: float) -> None:
    """What the gold sees. Each part of the car has its own two or three sheets, and only while the lens is near it."""
    lens = Vector(way()(now)[:3])

    def near(a: float, b: float, c: float, d: float) -> float:
        return smooth(now, a, b) * (1 - smooth(now, c, d)) * left

    first = near(-20, -10, 30, 60)
    if first:  # the golden lamp runs along the whole back of the car
        lamp((20, -150, 60), (40, -14, 24), (220, 40), 0.9 * first, WARM, only=True, hard=1)
    name = near(34, 52, 96, 122)
    if name:
        take.answer(lens, (118, -12.6, 35), faced(lens, (118, -12.6, 35), 14), (150, 96), 1.15 * name, (1.0, 0.86, 0.66), 118)
        lamp((152, -96, 49), (114, -12, 35), (5, 60), 15 * name, WHITE, only=True)
        lamp((118, 150, 74), (116, 0, 44), (300, 7), 5.5 * name, COLD, only=True)
    wheel = near(98, 120, 150, 172)
    if wheel:  # one flat sliver skims the side of the tyre: raised letters throw shadows
        lamp((-40, -40.5, 52), (0, -33.2, 12), (8, 40), 95 * wheel, WHITE)
        lamp((-12, -39.5, 66), (0, -33, 16), (46, 6), 46 * wheel, WARM)
        lamp((70, -150, 60), (60, -14, 26), (150, 30), 3.2 * wheel, WARM, only=True, hard=1)
    number = near(150, 168, 190, 208)
    if number:
        lamp((164, 92, 74), (110, 0, 44), (90, 26), 11 * number, WHITE, only=True)
        lamp((50, 0, 72), (110, 0, 44), (22, 40), 9 * number, WARM, only=True)
        take.answer(lens, (110, 0, 43), faced(lens, (110, 0, 43), 12), (120, 90), 1.0 * number, (1.0, 0.86, 0.66), 105)
    crest = near(190, 206, 240, 258)
    if crest:
        take.answer(lens, (87, -13, 29), faced(lens, (87, -13, 29), 8), (130, 100), 1.15 * crest, (1.0, 0.86, 0.66), 118)
        lamp((48, -70, 40), (87, -14, 29), (8, 60), 12 * crest, WARM, only=True)
        lamp((140, -72, 52), (87, -14, 29), (8, 50), 9 * crest, COLD, only=True)
    last = near(238, 256, 400, 401)
    if last:
        lamp((-180, -60, 120), (-20, 0, 14), (120, 30), 3.0 * last, WHITE, only=True)


def lifted(f: float) -> float:
    """How far the door is up, in mm, `f` pictures after it began: a jerk, a stop, then its motor pulls."""
    if f <= 0:
        return 0.0
    jerk = 2.6 * smooth(f, 0, 2) + 0.5 * math.sin(2.6 * f) * math.exp(-f / 2.5)
    return jerk + 118 * (0.45 * smooth(f, 5, 44) + 0.55 * min(1.0, max(0.0, f - 5) / 39) ** 1.35)


def outside(seconds: float) -> None:
    """STAND-IN for `dusk.sky()`, `dusk.sun()` and the pit lane of package A: torn clouds, a low sun, wet ground, a wall."""
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("evening")
    p = metal.Paint.__new__(metal.Paint)
    p.mat = scene.world
    p.nodes = scene.world.node_tree.nodes
    way_ = p.nodes.new("ShaderNodeTexCoord").outputs["Generated"]
    _, _, z = p.node("SeparateXYZ", way_).outputs
    z = p.math("MAXIMUM", z, 0.012)
    near = p.math("MAXIMUM", p.node("VectorMath", way_, tuple(SUN), operation="DOT_PRODUCT").outputs["Value"], 0.0)
    low = p.math("EXPONENT", p.math("MULTIPLY", z, -9.0))
    # Clouds lie on a flat ceiling, so they crowd together towards the horizon.
    x, y, _ = p.node("SeparateXYZ", way_).outputs
    far = p.math("ADD", z, 0.055)
    spot = p.node("CombineXYZ", p.math("ADD", p.math("DIVIDE", x, far), 0.01 * seconds), p.math("MULTIPLY", p.math("DIVIDE", y, far), 0.62), 3.0).outputs[0]
    cloud = p.node("TexNoise", spot)
    for word, v in (("Scale", 0.45), ("Detail", 7.0), ("Roughness", 0.56), ("Distortion", 0.35)):
        cloud.inputs[word].default_value = v
    dense = p.between(cloud.outputs[0], 0.36, 0.56, 0, 1)
    edge = p.math("MULTIPLY", p.math("MULTIPLY", dense, p.math("SUBTRACT", 1.0, dense)), 4.0)
    glow = {e: p.math("POWER", near, float(e)) for e in (5, 16, 110, 500)}
    sky = p.mix(low, (0.055, 0.085, 0.145), p.mix(glow[5], (0.16, 0.19, 0.24), (0.50, 0.27, 0.11)))
    dark = p.mix(low, (0.040, 0.050, 0.070), p.mix(glow[5], (0.10, 0.11, 0.13), (0.19, 0.115, 0.075)))
    colour = p.mix(p.math("MULTIPLY", dense, 0.9), sky, dark)
    burn = p.math("ADD", p.math("MULTIPLY", glow[500], 9.0), p.math("ADD", p.math("MULTIPLY", glow[110], 1.5), p.math("MULTIPLY", glow[16], 0.34)))
    burn = p.math("MULTIPLY", burn, p.between(dense, 0.0, 1.0, 1.0, 0.35))
    burn = p.math("ADD", burn, p.math("MULTIPLY", edge, p.math("ADD", p.math("MULTIPLY", glow[16], 0.9), 0.03)))
    disc = p.between(near, math.cos(math.radians(0.62)), math.cos(math.radians(0.50)), 0, 60)
    light = p.node("VectorMath", (1.0, 0.52, 0.18), operation="SCALE")
    p.feed(light.inputs["Scale"], p.math("ADD", burn, disc))
    p.feed(p.nodes["Background"].inputs[0], p.mix(1.0, colour, light.outputs[0], "ADD"))
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy, sun.color, sun.angle = 18.0, (1.0, 0.64, 0.34), math.radians(1.2)
    o = bpy.data.objects.new("sun", sun)
    o.rotation_euler, o.visible_glossy = SUN.to_track_quat("Z", "Y").to_euler(), False  # the disc in the sky is what metal sees
    scene.collection.objects.link(o)
    wet = metal.floor(True)
    take.mesh("lane", [(-4200, -3000, -0.6), (DOOR - 6, -3000, -0.6), (DOOR - 6, 3000, -0.6), (-4200, 3000, -0.6)], [(0, 1, 2, 3)], wet)
    black, post = plain("far wall", (0.035, 0.034, 0.034), 0.8), plain("fence", (0.03, 0.03, 0.03), 0.6)
    for k in range(26):  # the wall between lane and straight, block by block, and the fence on it
        y = -980 + 78 * k
        box((-905, y, -0.6), (-893, y + 76, 44), black)
        tube((-899, y + 4, 40), (-893, y + 4, 128), 1.0, post)
    for z in (62, 84, 106, 126):
        tube((-896, -980, z), (-896, 1050, z), 0.28, post)
    pick = np.random.default_rng(4)
    trees = [(-3900, -2900, -1)]
    trees += [(-3900, -2900 + 40 * k, 62 + 46 * abs(math.sin(k * 0.21)) + pick.uniform(0, 34)) for k in range(146)]
    take.mesh("trees", [*trees, (-3900, 2900, -1)], [tuple(range(len(trees) + 1))], plain("trees", (0.022, 0.026, 0.018), 1.0))


def evening(f: float) -> None:
    """The sun has found the gap. What it does on the car stands here, because no mirror of it may be left to luck."""
    up = lifted(f)
    lamp((DOOR - 30, -4, up * 0.5), (-20, 0, 12), (190, max(1.0, up)), 1.8, (1.0, 0.68, 0.40), only=True)


def build(shot: str, f: float) -> None:
    now = whole(shot, f)
    way.cache_clear()
    one_feather_less(Path(sys.argv[1]).parent / "cuts.npz")
    look = Looks()
    up = lifted(now - UP)
    o = take.mesh("floor", [(DOOR - 6, -SIDE - 9, 0), (BACK + 9, -SIDE - 9, 0), (BACK + 9, SIDE + 9, 0), (DOOR - 6, SIDE + 9, 0)], [(0, 1, 2, 3)], painted_floor())
    o.name = "floor"
    walls(look, up)
    things(now, look)
    left = 1 - 0.55 * smooth(now - UP, 6, 40)  # the eye gets used to the sun, so the lamps grow weak
    tubes(now, look, left)
    found(now, left)
    if now >= UP:
        outside((now - UP) / 24)
        evening(now - UP)
    else:
        shoot.world(0.0)
        if now > UP - 60:  # a thread of evening under the shut door
            lamp((DOOR - 2, 0, 0.4), (DOOR + 60, 0, 0.1), (196, 0.7), 30, GOLDEN)
            box((DOOR - 1.2, -98, 0.02), (DOOR - 0.6, 98, 0.5), plain("gap", GOLDEN, 0.5, glow=9))
    where, at, *_ = eye(shot, f)
    kit.dust((where.x - MIDDLE, where.y, where.z), (at.x - MIDDLE, at.y, at.z), now / 60, 40, 0.5, 1.3, 0.028)


if __name__ == "__main__":
    take.run(build, eye, lambda shot, f: {}, lambda shot: 0.5 if shot == "door" else 0.27, lambda shot: 0.0004)
