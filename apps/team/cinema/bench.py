"""The desk: all of it was here. Our circuit on paper, the hand, seven black cars on the shelf, two wet lines, one lamp.

python apps/team/cinema/bench.py <car.npz> <art folder> <out folder> <shot> [--at .5 | --run COUNT FIRST LAST EVERY]

The room, the hand and its glove come from `race.py desk`. New here: the circuit, the shelf, the wet tracks, the cameras.
The circuit lies as the car drives: our car stands on a straight of its own drawing.
"""

import math
import sys
import tempfile
import time
from functools import cache
from pathlib import Path

import bpy
import kit
import land
import lap
import numpy as np
import race
import take
from kit import SCALE, plain
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

MM = 0.196  # millimetres of paper for one metre of Silverstone
SHEET = (-108.0, -179.0, 312.0, 118.0)
HOME = (54.0, 0.0)  # the middle of the car on the desk
UNDER = 1200.0  # and the place of the track under it: a straight, so that the whole circuit fits on the sheet
TOLD = {"paper": -56.0, "hand": 10.0, "alone": 92.0, "click_off": 141.0}  # the second of the story of the hand (in pictures)
CLICK = 12
CORNERS = {"Abbey": 433, "Village": 900, "Luffield": 2130, "Copse": 3061, "Maggots": 3615, "Becketts": 3855, "Stowe": 5009, "Club": 5560}


@cache
def circuit() -> np.ndarray:
    """The line of the track on the paper, in mm of the desk."""
    line = land.survey()["line"][::4, :2]
    at, way, _ = land.track(np.array(UNDER))
    a = math.radians(90) + math.atan2(way[0], way[1])
    c, s = math.cos(a), math.sin(a)
    p = (line - at[:2]) @ np.array(((c, s), (-s, c))) * MM
    return p + HOME


def drawn() -> str:
    """The blueprint, drawn once a machine: a fine grid, the circuit in white, names beside the corners as a hand writes them."""
    file = Path(tempfile.gettempdir()) / "garuda-blueprint-4.png"
    if file.exists():
        return str(file)
    k = 12
    x0, y0, x1, y1 = SHEET
    size = (round((x1 - x0) * k), round((y1 - y0) * k))
    sheet = Image.new("L", size)
    pen = ImageDraw.Draw(sheet)

    def put(p):
        return [((x - x0) * k, (y1 - y) * k) for x, y in np.asarray(p)[:, :2]]

    for step, light in ((5, 9), (25, 20)):
        for x in np.arange(math.ceil(x0 / step) * step, x1, step):
            pen.line(put([(x, y0), (x, y1)]), fill=light, width=2)
        for y in np.arange(math.ceil(y0 / step) * step, y1, step):
            pen.line(put([(x0, y), (x1, y)]), fill=light, width=2)
    pen.rectangle([(4 * k, 4 * k), (size[0] - 4 * k, size[1] - 4 * k)], outline=110, width=5)
    p = circuit()
    loop = np.vstack([p, p[:2]])
    way = np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0)
    right = np.stack([way[:, 1], -way[:, 0]], -1) / np.linalg.norm(way, axis=1, keepdims=True)
    for off, wide, light in ((0, 15, 235), (1.9, 2, 90), (-1.9, 2, 90)):
        q = p + right * off
        pen.line(put(np.vstack([q, q[:2]])), fill=light, width=wide, joint="curve")
    for shape, _, shut in land.things("stand", "house"):
        if shut:
            at, heading, _ = land.track(np.array(UNDER))
            a = math.radians(90) + math.atan2(heading[0], heading[1])
            c, s = math.cos(a), math.sin(a)
            pen.line(put((shape - at[:2]) @ np.array(((c, s), (-s, c))) * MM + HOME), fill=70, width=2)
    font = ImageFont.truetype(str(next((Path(__file__).parent.parent / "fonts").glob("*.ttf"))), 66)
    length = len(land.survey()["line"]) * land.STEP
    for name, s in CORNERS.items():
        i = int(s / length * len(p)) % len(p)
        inner = p.mean(0) - p[i]
        x, y = put([p[i] - inner / np.linalg.norm(inner) * 9])[0]
        pen.text((x, y), name, font=font, fill=150, anchor="mm")
    del loop
    paper = np.asarray(sheet, float)
    grain = gaussian_filter(np.random.default_rng(5).standard_normal(paper.shape), 1.1)
    paper = np.clip(paper * (1 + 1.1 * np.clip(grain, -0.35, 0.2)), 0, 255)  # graphite and chalk never cover the whole paper
    half = file.with_suffix(".part.png")
    Image.fromarray(np.uint8(gaussian_filter(paper, 0.8))).save(half)
    half.replace(file)
    return str(file)


# --- where the lens is -----------------------------------------------------------------------------


def soft(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def eye_paper(f):
    """Very near to a white line, one takes it for the track. Then back in one pull, and it is a drawing."""
    p = circuit()
    i = 24 + 1.1 * f
    k = int(i)
    near = Vector((*(p[k] + (p[k + 1] - p[k]) * (i - k)), 0))
    ahead = Vector((*(p[k + 26] - p[k]), 0)).normalized()
    u = soft((f - 12) / 50)
    first = near - ahead * 15 + Vector((0, 0, 4.2))
    last, look, *_ = race_eye(10)
    where = first.lerp(Vector(last), u ** 1.5) + Vector((0, 0, 60)) * math.sin(math.pi * u) * (1 - u)
    return where, (near + ahead * 16).lerp(Vector(look), soft((f - 10) / 42)), 50 - 12 * u, 11 - 5 * u, (near + ahead * 4).lerp(Vector((60, 0, 0)), u)


def race_eye(told: float):
    u = told / 98
    return Vector((4 + 14 * u, -352 + 26 * u, 158 - 20 * u)), Vector((74, 6, 22 + 30 * (1 - soft(told / 40)))), 38, 4.5, (40, -26, 22)


def eye_hand(f):
    return race_eye(10 + f)


def eye_alone(f):
    """Nobody is there any more. Nothing moves but the steam. Behind the car, on a shelf, in half the light, they stand."""
    u = f / 60
    where = Vector((-128 + 46 * u, -262, 74 - 3 * u))
    sharp = Vector((30, -24, 22)).lerp(Vector((100, 262, 84)), soft((f - 16) / 12) * (1 - soft((f - 38) / 9)))
    return where, Vector((74 + 10 * u, 20, 43)), 40, 3.2, sharp


def tools() -> None:
    """Scanned tools of Poly Haven (CC0), as whoever built this car left them: nothing in line, each with its own years of use."""
    file = Path(sys.argv[1]).resolve().parent / "tools.blend"
    if not file.exists():
        return
    lay = (("flathead_screwdriver", (408, 168), 158, True), ("pliers", (372, 96), 20, True), ("adjustable_wrench", (-205, 96), 24, True))
    with bpy.data.libraries.load(str(file)) as (_, here):
        here.collections = [name for name, *_ in lay]
    for shelf, (_, (x, y), yaw, flat) in zip(here.collections, lay, strict=True):
        things = list(shelf.objects)
        for o in things:
            bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        way = Matrix.Rotation(math.radians(yaw), 4, "Z") @ (Matrix.Rotation(math.radians(90), 4, "X") if flat else Matrix.Identity(4)) @ Matrix.Scale(1000 * SCALE, 4)
        corners = [way @ o.matrix_world @ Vector(c) for o in things for c in o.bound_box]
        low_ = min(c.z for c in corners)
        middle = sum(corners, Vector()) / len(corners)
        put = Matrix.Translation(Vector(((x - kit.MIDDLE) * SCALE - middle.x, y * SCALE - middle.y, 0.35 * SCALE - low_))) @ way
        for o in things:
            if o.parent not in things:
                o.matrix_world = put @ o.matrix_world


def eye_click_off(f):
    where, look, lens, stop, _ = eye_alone(48 + 0.25 * min(f, 24) + 0.10 * max(0, f - 24))
    u = soft((f - 20) / 90)  # a little to the side and down, to make room for it
    return where + Vector((14 * u, 0, 6 * u)), look + Vector((26 * u, 0, -9 * u)), lens - 2 * u, stop + 2.0 * u, (40 + 90 * u, -38, 18)


FALLS, LIES = 36, 124  # pictures: it comes into the light, it lies beside the car
BED = Vector((206, -52, 0.9))  # where, in mm


def last_feather(f: float) -> None:
    """The feather that wrote the first sentence. It comes down out of the dark as it did then, from side to side, turning
    against the way it swings, and lies down beside what was built."""
    import quill

    if f < FALLS - 2:
        return
    size = 1.32  # a feather as long as the hand that wrote with it, beside a car of twenty centimetres
    home = bpy.data.objects.new("last feather", None)
    bpy.context.scene.collection.objects.link(home)
    home.scale = (size,) * 3
    home.rotation_mode = "QUATERNION"

    def pose(g):
        u = min(1.0, max(0.0, (g - FALLS) / (LIES - FALLS)))
        left = (1 - u) ** 1.12
        ease = left * min(1.0, 5 * left)
        turn = 2 * math.pi * 1.9 * u + 0.5
        swing, fast = math.sin(turn) * ease, math.cos(turn) * ease
        middle = BED + Vector((30 * swing, 10 * left, 104 * left**1.15 + 7 * swing * swing + 0.2))
        lie = Vector((0.90, 0.34 - 0.20 * left, 0.02 + 0.52 * swing))
        face = Vector((0.45 * fast, -0.55 * min(1.0, 3 * left), 1.0))
        spin = quill.held(lie, face)
        return middle * SCALE - Vector((kit.MIDDLE * SCALE, 0, 0)) - spin @ Vector((quill.LONG * 0.5 * size, 0, 0)), spin.to_quaternion()

    lying = soft((f - LIES + 26) / 26)
    quill.feather(home, 0.50 * (1 - lying) + 0.06)
    for part in (-0.25, 0.0, 0.25):
        where, way = pose(f + part)
        way.make_compatible(home.rotation_quaternion)
        home.location, home.rotation_quaternion = where, way
        home.keyframe_insert("location", frame=1 + part)
        home.keyframe_insert("rotation_quaternion", frame=1 + part)
    here = pose(f)[0] / SCALE + Vector((kit.MIDDLE, 0, 0))
    come = soft((f - FALLS) / 22)  # the thread of light that was left on the car finds it too
    for where, size_, power, colour in (((250, 70, 120), (60, 40), 95.0 * come, (1.0, 0.78, 0.48)), ((60, -210, 90), (70, 60), 26.0 * come, (1.0, 0.78, 0.52))):
        o = race.lamp(where, (BED.x, BED.y, 0.4 * here.z), size_, power, colour)
        o.visible_glossy = False
        wing = kit.group("last feather light")
        for thing in (c for c in bpy.data.objects if c.parent == home):
            if thing.name not in wing.objects:
                wing.objects.link(thing)
        o.light_linking.receiver_collection = wing


# --- what stands there -----------------------------------------------------------------------------


def shelf(lit: float) -> None:
    """A board behind the desk with seven cars of black primer: too long, too broad, one wing broken. Nobody dusted them."""
    wood = plain("shelf", (0.035, 0.020, 0.012), 0.5)
    kit.box((-330 - kit.MIDDLE, 236, 62), (560 - kit.MIDDLE, 330, 69), wood)
    for x in (-300, -60, 250, 500):
        kit.box((x - 4 - kit.MIDDLE, 244, 0), (x + 4 - kit.MIDDLE, 322, 62), wood)
    look, size = lap.primer(), 0.42
    for n, k in enumerate((7, 1, 6, 5, 4, 3, 2)):
        made = lap.black_car(k, sys.argv[1], look, None)
        yaw = 22 + 9 * math.sin(3.7 * n) if k != 1 else -48  # the last one that we beat shows us its tail, as in the race
        place = Matrix.Translation(Vector((-196 + 98 * n, 274 + 6 * math.sin(2.1 * n), 69)) * SCALE) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Scale(size, 4)
        for name in (*made["body"], *made["wheels"]):
            o = bpy.data.objects[name]
            o.matrix_world = place @ o.matrix_world
    race.lamp((110, 130, 210), (110, 272, 80), (460, 50), 17.0 * lit, (1.0, 0.74, 0.48)).visible_glossy = True
    race.lamp((110, 400, 190), (110, 272, 80), (500, 30), 9.0, (0.45, 0.62, 1.0))


def wet_tracks(shine: float) -> None:
    """Two lines of water from the edge of the drawing to the rear wheels. They dry from their far end."""
    p = take.metal.Paint("wet paper")
    rim = p.node("Attribute", attribute_name="wet").outputs["Fac"]
    fibre = p.noise(0.02, detail=5)
    much = p.math("MULTIPLY", p.between(p.math("ADD", rim, p.math("MULTIPLY", p.math("SUBTRACT", fibre, 0.5), 0.9)), 0.16, 0.36, 0, 1), shine)
    p.finish(Base_Color=(0.0012, 0.005, 0.022), Roughness=0.10, Alpha=p.math("MULTIPLY", much, 0.92))
    for side in (-24.5, 24.5):
        n, rows, faces, wet = 130, [], [], []
        for i in range(n):
            u = i / (n - 1)
            x, y = 128 + 176 * u, side + 5.5 * math.sin(2.2 * u) * u
            hole = 1.0 if math.sin(19 * u + side) + 0.6 * math.sin(41 * u) < 1.32 - 0.35 * u else 0.25
            for e, v in ((-1.45, 0.0), (-0.9, 1.0), (0.9, 1.0), (1.45, 0.0)):
                rows.append((x, y + e * 3.3, 0.30 + 0.02 * v))
                wet.append(v * (1 - 0.72 * u) * hole)
            if i:
                b = 4 * i
                faces += [(b - 4 + e, b - 3 + e, b + 1 + e, b + e) for e in range(3)]
        o = take.mesh("wet track", rows, faces, p.mat, "wet")
        o.data.attributes.new("wet", "FLOAT", "POINT").data.foreach_set("value", np.array(wet, np.float32))


def wet_light(shine: float, lit: float) -> None:
    """What the water mirrors towards the lens: a pale strip behind it. Only the water sees it."""
    for where, size, glow, colour in (((250, 214, 46), (260, 60), 20.0 * shine * (0.35 + 0.65 * lit), (1.0, 0.82, 0.60)), ((330, 120, 90), (120, 80), 12.0 * shine, (0.62, 0.78, 1.0))):
        o = race.lamp(where, (212, 0, 0), size, glow, colour)
        o.light_linking.receiver_collection = kit.group("wet")


def build(shot: str, f: float) -> None:
    lit = 0.0 if shot == "click_off" and f >= CLICK else 1.0
    told = TOLD[shot] + f
    theirs = {"paper": "desk", "hand": "desk", "alone": "card", "click_off": "card"}[shot]
    race.TOLD[theirs] = TOLD[shot]
    race.EYE[theirs] = globals()[f"eye_{shot}"]
    race.printed = lambda: None  # the card with the crest stays in December
    first, race.glow = race.glow, lambda s, g, t, _: glow(first, shot, g, t, lit)
    laid, race.laid = race.laid, lambda a, b, c, _: laid(a, b, c, lit)
    try:
        race.scene_of(theirs, f, sys.argv[1], Path(sys.argv[2]))
    finally:
        race.glow, race.laid = first, laid
    image = next(n for n in bpy.data.materials["blueprint"].node_tree.nodes if n.type == "TEX_IMAGE")
    image.image = bpy.data.images.load(drawn())
    image.image.colorspace_settings.name = "Non-Color"
    for o in list(bpy.data.objects):  # the books make room for the shelf
        if o.name.startswith("books") or (o.parent and o.parent.name.startswith("books")):
            o.location.x -= 0.16
    if shot in ("alone", "click_off"):  # December hid the car in the scene we borrow here
        for o in kit.group("car").objects:
            o.hide_render = False
    shelf(lit)
    tools()
    wet_tracks(soft((told - 96) / 14))
    wet_light(soft((told - 96) / 14), lit)
    race.shoot.world(0.03)
    if shot == "click_off":
        last_feather(f)
        ends(f)


OUT, BLINKS = (136, 152), 157  # the last light goes; and then


def ends(f: float) -> None:
    """Everything is dark. On the shelf the red lamp of the car that we beat last lights up, once. So it was no dream."""
    left = 1 - soft((f - OUT[0]) / (OUT[1] - OUT[0]))
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            o.data.energy *= left * left
    for n in bpy.context.scene.world.node_tree.nodes:
        if n.type == "BACKGROUND":
            n.inputs[1].default_value *= left * left
    on = 0.0 if f < BLINKS else math.exp(-max(0.0, f - BLINKS - 3) / 1.6)
    if on > 0.01:
        bpy.data.materials["rain light 1"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 240 * on
        lamp_ = bpy.data.objects["black1 light"]
        at = lamp_.matrix_world.translation
        data = bpy.data.lights.new("red", "POINT")
        data.energy, data.color, data.shadow_soft_size = 130 * on, (1.0, 0.03, 0.015), 0.05
        o = bpy.data.objects.new("red", data)
        o.location = at + Vector((0.05, -0.25, 0.05))
        bpy.context.scene.collection.objects.link(o)


def glow(first, shot: str, f: float, told: float, lit: float) -> None:
    if lit:
        first("desk", f, told, 1.0)
        return
    for where, to, size, power, colour in (((130, 60, 150), (40, 0, 30), (220, 10), 9, (1.0, 0.66, 0.32)), ((60, -210, 30), (150, 0, 0), (260, 16), 1.3, (0.6, 0.78, 1.0)), ((-20, 90, 60), (-20, 6, 14), (90, 8), 2, (0.7, 0.84, 1.0))):
        race.lamp(where, to, size, power * (1 - 0.35 * soft((f - CLICK) / 20)), colour, only=size[1] < 15)


def main() -> None:
    a, wanted = take.asked()
    for name, f in wanted:
        file = a.out.resolve() / f"{name}.png"
        if a.run and file.exists():
            continue
        begun = time.time()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        take.BESIDE.clear()
        build(a.shot, f * 81 / (take.LONG["hand"] - 1) if a.shot == "hand" else f)  # a hand that knows what it holds takes its time
        take.picture(file, a.wide, a.samples, f)
        print(f"{a.shot} at {f:g}: {time.time() - begun:.1f} s in all", flush=True)


if __name__ == "__main__":
    land.FOLDER[0] = Path(sys.argv[1]).resolve().parent
    main()
