"""The evening after the rain at Silverstone, and the shots in it: out, over, down, grid, stop.

The sky follows `evening()` of RallyBench by Matthew Abides (MIT, see licenses/), written anew for our nodes: "Garuda".

python apps/team/cinema/dusk.py <car.npz> <art folder> <out folder> <shot> [--at .5 | --run COUNT FIRST LAST EVERY]
"""

import json
import math
import sys
from functools import cache
from pathlib import Path

import bpy
import land
import metal
import numpy as np
import sys
import take
from kit import SCALE
from mathutils import Vector
from scipy.interpolate import PchipInterpolator

# Height, compass direction, strength, colour: the sun goes down during the film (F3 of the build book).
SUNS = {
    "day": (6.0, 301, 3.6, (1.00, 0.64, 0.34)),
    "race_d": (6.0, 301, 1.1, (1.00, 0.76, 0.54)),  # from above the sun only draws shadows; the sky colours the road
    "race_e": (4.5, 303, 3.2, (1.00, 0.59, 0.28)),
    "race_s": (3.0, 306, 0.55, (1.00, 0.55, 0.24)),  # the storm has closed over them: no bars of sun and shade on the road
    "race_f": (3.5, 305, 2.9, (1.00, 0.55, 0.24)),
    "race_g": (3.5, 305, 2.9, (1.00, 0.55, 0.24)),
    "race_h": (2.5, 306, 2.4, (1.00, 0.50, 0.19)),
    "race_i": (1.5, 308, 1.9, (1.00, 0.45, 0.15)),
    "race_j": (0.8, 309, 1.5, (1.00, 0.40, 0.11)),
}


PHOTOS = {"race_j": "belfast_sunset", "race_i": "belfast_sunset", "race_h": "belfast_sunset", "wings": "belfast_sunset"}  # the others: overcast_soil, storm clouds with one slit of light under them
AIR: dict = {"near": (0.72, 0.37, 0.14), "far": (0.10, 0.135, 0.20)}  # the colour of the far air, towards the sun and away from it


def sky(shot: str, spot: land.Spot, seconds=0.0, gain=1.7, mirrored=True) -> Vector:
    """A photographed evening sky (Poly Haven, CC0; `skies.py` makes it small), turned until its sun stands over ours."""
    up, compass, strong, colour = SUNS.get(shot, SUNS["day"])
    name = PHOTOS.get(shot, "overcast_soil")
    folder = land.FOLDER[0] / "skies"
    seen = json.loads((folder / "skies.json").read_text())[name]
    up = 0.35 * up + 0.65 * seen["up"]
    sun = spot.way(compass, up)
    for side, much in (("near", 0.9), ("far", 1.2)):
        air = np.array(seen[side])
        grey = air.mean()  # a photograph of the horizon is more colourful than the air before it
        tone = np.array(((1.28, 1.04, 0.80) if name == "overcast_soil" else (1.75, 1.06, 0.56)) if side == "near" else (0.90, 1.0, 1.16))
        air = (grey + (air - grey) * 0.7) ** 1.45 * gain * much * tone
        AIR[side] = tuple(float(v) for v in air * min(1.0, 0.85 / air.max()))
    world = bpy.context.scene.world = bpy.data.worlds.new("evening")
    p = metal.Paint.__new__(metal.Paint)
    p.mat, p.nodes = world, world.node_tree.nodes
    turned = p.nodes.new("ShaderNodeVectorRotate")
    turned.rotation_type = "Z_AXIS"
    p.feed(turned.inputs["Vector"], p.nodes.new("ShaderNodeTexCoord").outputs["Generated"])
    # the middle of the picture lies at +x for Blender; the clouds move on, a fifth of a degree in a second
    turned.inputs["Angle"].default_value = -math.atan2(sun.y, sun.x) + math.radians(0.2 * (seconds % 60))
    photo = p.nodes.new("ShaderNodeTexEnvironment")
    photo.image = bpy.data.images.load(str(folder / f"{name}.exr"), check_existing=True)
    p.feed(photo.inputs["Vector"], turned.outputs[0])
    dense = p.node("Gamma", photo.outputs[0], 1.45).outputs[0]  # a print of it: deeper, and gold where the sun is
    near = p.math("MAXIMUM", p.node("VectorMath", p.nodes.new("ShaderNodeTexCoord").outputs["Generated"], tuple(sun), operation="DOT_PRODUCT").outputs["Value"], 0.0)
    grey = name == "overcast_soil"  # under a storm the gold stays in the slit where the sun is, and does not colour half the sky brown
    toned = p.mix(p.math("POWER", near, 11.0 if grey else 5.0), (0.93, 1.0, 1.10) if grey else (0.90, 1.0, 1.16), ((1.14, 1.03, 0.90) if shot == "race_m" else (1.50, 1.06, 0.66)) if grey else (1.75, 1.06, 0.56))
    light = p.mix(1.0, dense, toned, "MULTIPLY")
    if shot in EVENING:
        light = evening(p, light, spot, compass, *EVENING[shot])
        warm = min(1.0, EVENING[shot][0] / 7.0)  # what hangs in the air before that horizon is lit by it
        AIR["far"] = tuple(a * (1 - 0.6 * warm) + 0.6 * warm * b for a, b in zip(AIR["far"], (0.30, 0.155, 0.085), strict=True))
    if shot in FLASH:
        light = lightning(p, light, spot, FLASH[shot][0], FLASH[shot][1](seconds - 40))
    p.feed(p.nodes["Background"].inputs[0], light)
    p.nodes["Background"].inputs[1].default_value = gain
    lamp = bpy.data.lights.new("sun", "SUN")
    lamp.energy, lamp.color, lamp.angle = strong * 2.4, colour, math.radians(1.2)
    o = bpy.data.objects.new("sun", lamp)
    o.rotation_euler, o.visible_glossy = sun.to_track_quat("Z", "Y").to_euler(), mirrored  # near gold sees only the disc in the sky
    bpy.context.scene.collection.objects.link(o)
    return sun


# The storm breaks open more and more, until `race_j` stands in the sunset itself: the burning line at the horizon, and clouds lit from below.
EVENING = {"dive": (2.6, 1.1), "race_k": (3.4, 1.3), "race_m": (2.0, 1.0), "race_q": (4.0, 1.5), "race_r": (4.0, 1.5), "race_e": (5.0, 2.0), "race_f": (5.4, 2.2), "race_g": (6.0, 2.5), "race_s": (2.6, 0.5)}


def evening(p, light, spot: land.Spot, compass: float, line: float, under: float):
    """What makes a sunset: light that comes flat under the clouds. It takes the folds of the photographed sky, so it lies on them like light."""
    d = p.nodes.new("ShaderNodeTexCoord").outputs["Generated"]
    up = p.math("MULTIPLY", p.math("ARCSINE", p.node("SeparateXYZ", d).outputs[2]), 180 / math.pi)
    to = p.node("VectorMath", d, tuple(spot.way(compass, 0)), operation="DOT_PRODUCT").outputs["Value"]
    round_ = p.math("ADD", 0.62, p.math("MULTIPLY", 0.38, p.math("POWER", p.math("MAXIMUM", p.math("ADD", p.math("MULTIPLY", to, 0.5), 0.5), 0.0), 2.0)))
    bell = lambda wide: p.math("EXPONENT", p.math("MULTIPLY", p.math("POWER", p.math("ABSOLUTE", p.math("DIVIDE", up, wide)), 1.5), -1.0))  # noqa: E731
    fold = p.node("RGBToBW", light).outputs[0]
    rest = light
    for much, wide, colour in ((line, 4.2, (1.0, 0.38, 0.06)), (under, 19.0, (1.0, 0.27, 0.07))):
        k = p.math("MULTIPLY", p.math("MULTIPLY", p.math("MULTIPLY", bell(wide), round_), much), fold)
        rest = p.node("VectorMath", rest, p.node("CombineXYZ", *(p.math("MULTIPLY", k, c) for c in colour)).outputs[0], operation="ADD").outputs[0]
    return rest


def lightning(p, light, spot: land.Spot, heading: float, much: tuple):
    """What `storm.py` has calculated, laid into the sky: how strong the flash behind one wing is, and the one behind the whole bird."""
    import storm

    much = (*much, 0.0, 0.0, 0.0, 0.0)[: max(5, min(6, len(much)))]
    if max(much) <= 0:
        return light
    d = p.nodes.new("ShaderNodeTexCoord").outputs["Generated"]
    along = lambda way: p.node("VectorMath", d, tuple(way), operation="DOT_PRODUCT").outputs["Value"]  # noqa: E731
    side = p.math("ARCTAN2", along(spot.way(heading + 90, 0)), along(spot.way(heading, 0)))
    up = p.math("ARCSINE", along((0, 0, 1)))
    deg = 180 / math.pi
    u = p.math("ADD", p.math("MULTIPLY", side, 1.15 * deg / storm.WIDE), 0.5)
    v = p.math("DIVIDE", p.math("SUBTRACT", p.math("MULTIPLY", up, 1.15 * deg), storm.LOW - 6.5), storm.HIGH - storm.LOW)
    seen = p.nodes.new("ShaderNodeTexImage")
    seen.image = bpy.data.images.load(str(land.FOLDER[0] / "skies" / "storm.exr"), check_existing=True)
    seen.image.colorspace_settings.name, seen.extension = "Non-Color", "CLIP"
    seen.image.alpha_mode = "CHANNEL_PACKED"  # the fourth layer is the lightning
    p.feed(seen.inputs["Vector"], p.node("CombineXYZ", u, v, 0.0).outputs[0])
    wing, whole, gold = p.node("SeparateXYZ", seen.outputs["Color"]).outputs
    strong = p.math("ADD", p.math("MULTIPLY", wing, much[0]), p.math("MULTIPLY", whole, much[1]))
    strong = p.math("POWER", p.math("MAXIMUM", strong, 0.0), 1.25)  # the shadow stays a shadow
    flash = p.mix(p.math("MINIMUM", strong, 1.0), (0.46, 0.56, 1.0), (0.92, 0.94, 1.0))
    rest = p.mix(1.0, light, tuple((1 - 0.80 * max(much[0], min(1.0, 2.1 * much[1]), 1.0 * much[2])) * c for c in ((0.72, 0.92, 1.30) if len(much) > 5 and much[2] + much[1] > 0 else (1, 1, 1))), "MULTIPLY")  # the eye closes: what was there sinks
    if much[2] > 0:  # and then he burns in gold
        hot = p.math("POWER", p.math("MULTIPLY", p.math("MAXIMUM", gold, 0.0), much[2]), 1.5)  # dark stays dark
        fire = p.mix(p.math("MINIMUM", p.math("MULTIPLY", hot, 0.5), 1.0), (1.0, 0.33, 0.03), (1.0, 0.60, 0.16))
        rest = p.node("VectorMath", rest, p.node("VectorMath", fire, p.node("CombineXYZ", *(p.math("MULTIPLY", hot, 1.7),) * 3).outputs[0], operation="MULTIPLY").outputs[0], operation="ADD").outputs[0]
    if much[3] > 0:
        low = p.between(p.math("MULTIPLY", up, deg), much[4] - 1.5, much[4] + 1.5, 0, 1)  # how far down the thread has come
        rest = p.node("VectorMath", rest, p.node("CombineXYZ", *(p.math("MULTIPLY", p.math("MULTIPLY", p.math("POWER", p.math("MAXIMUM", seen.outputs["Alpha"], 0.0), 1.9), low), much[3] * v) for v in (1.10, 0.92, 1.62))).outputs[0], operation="ADD").outputs[0]
    sparks = arcs(much[5]) if len(much) > 5 else (0, 0, 0)
    if max(sparks) > 0:
        more = p.nodes.new("ShaderNodeTexImage")
        more.image = bpy.data.images.load(str(land.FOLDER[0] / "skies" / "arcs.exr"), check_existing=True)
        more.image.colorspace_settings.name, more.extension = "Non-Color", "CLIP"
        p.feed(more.inputs["Vector"], seen.inputs["Vector"].links[0].from_socket)
        three = p.node("SeparateXYZ", more.outputs["Color"]).outputs
        lit = 0.0
        for k in range(3):
            lit = p.math("ADD", lit, p.math("MULTIPLY", p.math("POWER", p.math("MAXIMUM", three[k], 0.0), 1.7), sparks[k]))
        rest = p.node("VectorMath", rest, p.node("CombineXYZ", *(p.math("MULTIPLY", lit, v) for v in (0.72, 0.82, 1.9))).outputs[0], operation="ADD").outputs[0]
    return p.node("VectorMath", rest, p.node("VectorMath", flash, p.node("CombineXYZ", *(p.math("MULTIPLY", strong, 2.6),) * 3).outputs[0], operation="MULTIPLY").outputs[0], operation="ADD").outputs[0]


def arcs(f: float) -> tuple:
    """No two pictures of a storm are alike: sideways strokes after the first, low ones, and in the silence it crackles from wing to wing."""
    k = math.floor(f)
    dice = np.random.default_rng(1000 + k).random(3)
    side = float(np.interp(f, (35.4, 36, 38, 39.5), (0, 1.0, 0.7, 0))) * (0.55 + 0.45 * dice[0])
    wings = float(np.interp(f, (37.5, 38.5, 46.5, 48.5), (0, 0.75, 0.55, 0))) * (1.0 if dice[1] > 0.42 else 0.12)
    low = float(np.interp(f, (34.2, 35, 37, 41), (0, 0.9, 0.8, 0))) * (0.5 + 0.5 * dice[2])
    return side, wings, low


def bolt(seconds: float) -> tuple:
    """`race_s`: first one wing, then dark, then all of it. Two flashes and no flicker, for those who cannot bear it."""
    f = seconds * 24
    wing = float(np.interp(f, (24, 25, 26.5, 28, 30, 32), (0, 0.85, 0.85, 0.5, 0.12, 0)))
    gold = float(np.interp(f, (34, 36, 39, 43, 46.5, 48, 53, 60), (0, 0.45, 0.9, 1.0, 0.95, 0.7, 0.25, 0)))  # the flash dies, and the gold stays
    return wing, float(np.interp(f, (33, 34, 35, 37, 38.5, 41, 44, 48, 55), (0, 0.40, 0.46, 0.38, 0.32, 0.22, 0.17, 0.12, 0.0))), gold, float(np.interp(f, (29.0, 29.5, 33.4, 34, 36, 38, 41.5), (0, 0.05, 0.10, 1.0, 0.9, 0.42, 0))), float(np.interp(f, (29.0, 33.4), (52, -9))), f


FAR = 12.0  # the lens looks to 343; the lit wing lies left of the middle


def far_away(seconds: float) -> tuple:
    """`dive`: once, without a sound, something lights up inside the clouds on the horizon. Who looks twice sees a wing."""
    return float(np.interp(seconds * 24, (50, 51.5, 53, 55, 57, 62, 70), (0, 0.34, 0.16, 0.13, 0.30, 0.10, 0))), 0.0


FLASH = {"race_s": (207.0, bolt), "dive": (FAR, far_away)}


def haze(sun: Vector, thick=0.00011, most=0.93) -> None:
    """Air between the lens and everything: put into each material, not as a volume. Gold towards the sun, blue away from it."""
    for look in bpy.data.materials:
        tree = look.node_tree
        out = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) if tree else None
        if not out or not out.inputs["Surface"].links or look.name.startswith("steam"):
            continue
        p = metal.Paint.__new__(metal.Paint)
        p.mat, p.nodes = look, tree.nodes
        body = out.inputs["Surface"].links[0].from_socket
        far = p.nodes.new("ShaderNodeCameraData").outputs["View Distance"]
        share = p.math("MINIMUM", p.math("SUBTRACT", 1.0, p.math("EXPONENT", p.math("MULTIPLY", far, -thick))), most)
        first = p.nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"]
        way = p.node("VectorMath", p.nodes.new("ShaderNodeNewGeometry").outputs["Incoming"], operation="SCALE")
        way.inputs["Scale"].default_value = -1.0
        near = p.math("MAXIMUM", p.node("VectorMath", way.outputs[0], tuple(sun), operation="DOT_PRODUCT").outputs["Value"], 0.0)
        air = p.nodes.new("ShaderNodeEmission")
        p.feed(air.inputs[0], p.mix(p.math("POWER", near, 6.0), AIR["far"], AIR["near"]))
        both = p.nodes.new("ShaderNodeMixShader")
        for socket, value in zip(both.inputs, (p.math("MULTIPLY", share, first), body, air.outputs[0]), strict=True):
            tree.links.new(value, socket)
        tree.links.new(both.outputs[0], out.inputs["Surface"])
        look.cycles.emission_sampling = "NONE"


def box_spot() -> land.Spot:
    """Where our car stands before its garage: beside the start line, on the right, in the pit lane."""
    at, way, _ = land.track(np.array(12.0))
    right = np.array((way[1], -way[0]))
    x, y = at[:2] + right * 17
    return land.Spot(float(x), float(y), math.degrees(math.atan2(way[0], way[1])))


# --- over: one crane, from behind the car until Silverstone lies there as one shape --------------------


@cache
def crane():
    """Picture, then the lens: east, north, height over the car; then the place it looks at. In metres of the map."""
    home = box_spot().at
    back = np.array((-0.60, -0.80))
    rows = [
        (-1, *(home[:2] + back * 5), 1.4, *(home[:2] - back * 20), 1.6),
        (15, *(home[:2] + back * 8), 3.5, *(home[:2] - back * 40), 2.0),
        (45, *(home[:2] + back * 34 + (-9, 6)), 24, *(home[:2] - back * 110), 0),
        (90, 690, -110, 200, 190, 300, 0),
        (132, 1390, -420, 560, 190, 330, 0),  # against the sun: only from here the wet track is a ribbon of light
    ]
    rows = np.array(rows, float)
    rows[:, 3] = np.log(rows[:, 3])  # it climbs by shares of its height, so it never seems to stop
    return PchipInterpolator(rows[:, 0], rows[:, 1:])


def eye(shot: str, f: float):
    return {"out": eye_out, "over": eye_over, "down": eye_down, "grid": eye_grid, "stop": eye_stop}[shot](f)


def eye_over(f: float):
    spot, v = box_spot(), crane()(f)
    where = spot.place((v[0], v[1], spot.at[2] + math.exp(v[2])))
    look = spot.place((v[3], v[4], spot.at[2] + v[5]))
    return where / SCALE, look / SCALE, 21.0, 5.6, look / SCALE


def rolled(f: float) -> float:
    """How far the car has come out of its garage, in mm: it is pushed at a walk, then it runs."""
    return 5.2 * (f + 4) + 0.035 * (f + 4) ** 2


def eye_out(f: float):
    """On the ground before the door. The car rolls over us, out of the top of the picture, towards the sun."""
    rise = take.smooth(f, 30, 49)
    return (-96, 5 + 4 * rise, 1.35 + 5 * rise), (-300, 2, 78 - 22 * take.smooth(f, 6, 44)), 12, 6.3, (-260, 0, 26)


def on_grid(p) -> Vector:
    """A place in mm of our car as it stands in the last row."""
    return lap_stand() @ (Vector(p) * SCALE) / SCALE


def lap_stand():
    import lap

    return lap.stand("race_a", 0, 0.0, leaning=False)


@cache
def descent():
    """Down through the cloud, round behind the last row, past our car to the front wheel: one way for three shots."""
    rows = [
        (-1, (2600, -500, 12500), (-900, 0, 0), 24),
        (14, (1500, -330, 4300), (-900, 0, 0), 24),
        (34, (760, -150, 420), (-900, 0, 10), 26),
        (50, (520, -110, 96), (-700, 0, 20), 28),
        (70, (330, -150, 30), (-420, -10, 20), 32),
        (91, (150, -292, 19), (-40, -26, 17), 35),
        (112, (62, -226, 16), (10, -33, 15), 35),
        (131, (25.9, -183, 15), (25.9, -33, 14.4), 35),
    ]
    table = np.array([[*a, *b, c] for _, a, b, c in rows], float)
    table[:, 2] = np.log(table[:, 2])
    return PchipInterpolator([r[0] for r in rows], table)


def fallen(g: float, stop=5.6):
    v = descent()(g)
    return on_grid((v[0], v[1], math.exp(v[2]))), on_grid(v[3:6]), float(v[6]), stop, on_grid(v[3:6])


def eye_down(f: float):
    return fallen(f, 8.0)


def eye_grid(f: float):
    return fallen(50 + f)


def eye_stop(f: float):
    where, look, lens, _, _ = fallen(91 + f)
    return where, look, lens, 4.0 if f > 30 else 8.0, on_grid((0, -36, 14.15))


def lights_come_on(f: float, spot: land.Spot, highest=99.0, lens=None, clear=0.0) -> None:
    """Windows, floodlights and lamps, one after the other, from the start line in the direction of the race."""
    pick = np.random.default_rng(3)
    length = len(land.survey()["line"]) * land.STEP
    points, faces = [], []
    for k in range(330):
        s = length * (k + pick.random()) / 330
        if f < 40 + 62 * s / length + 3 * pick.normal():
            continue
        at, way, _ = land.track(np.array(s))
        side = pick.choice((-1, 1)) * pick.uniform(18, 46)
        x, y = at[:2] + np.array((way[1], -way[0])) * side
        if lens is not None and math.hypot(x - lens[0], y - lens[1]) < clear:  # a lamp without a mast would hang in the sky
            continue
        z, r, first = float(land.height(x, y)) + min(highest, pick.choice((3.0, 5.0, 9.0, 16.0))), pick.uniform(0.25, 0.6), len(points)
        points += [(x + r * a, y + r * b, z + r * c) for a, b, c in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
        faces += [(first + a, first + b, first + c) for a in (0, 1) for b in (2, 3) for c in (4, 5)]
    if points:
        o = land.solid("lamps", np.array(points), faces, take.kit.plain("lamp", (1.0, 0.74, 0.42), 0.5, glow=26), spot)
        o.data.materials[0].cycles.emission_sampling = "NONE"


def hand_shadow(f: float, spot: land.Spot, sun: Vector) -> None:
    """For a second something passes before the sun that is no cloud: four fingers and a thumb, 350 metres wide."""
    u = (f - 90) / 30
    if not 0 <= u <= 1:
        return
    up, compass, *_ = SUNS["day"]
    high = 900.0
    middle = np.array((-420 + 1500 * u, -520 + 1500 * u))
    a = math.radians(45)
    ahead, right = np.array((math.cos(a), math.sin(a))), np.array((math.sin(a), -math.cos(a)))
    rows, faces = [], []
    c = math.radians(compass)
    back = np.array((math.sin(c), math.cos(c))) / math.tan(math.radians(up))
    for off, begin, long, wide in ((0, -150, 190, 92), (-66, 30, 150, 17), (-23, 40, 185, 18), (21, 38, 175, 18), (62, 25, 135, 16), (112, -95, 120, 19)):
        first, n = len(rows), 20
        for i in range(n):
            t = math.tau * i / n
            p = middle + ahead * (begin + long / 2 + long / 2 * math.cos(t)) + right * (off + wide * math.sin(t))
            z = high + 0.4 * off
            rows.append((*(p + back * z), z))
        faces.append(tuple(range(first, first + n)))
    for face in faces:
        mesh = bpy.data.meshes.new("hand")
        mesh.from_pydata([tuple(spot.place(rows[i])) for i in face], [], [tuple(range(len(face)))])
        look = take.kit.plain("hand", (0, 0, 0), 1.0)
        mesh.materials.append(look)
        o = bpy.data.objects.new("hand", mesh)
        bpy.context.scene.collection.objects.link(o)
        o.visible_camera = o.visible_glossy = o.visible_diffuse = False


def over(f: float) -> None:
    spot = box_spot()
    where = Vector(eye("over", f)[0]) * SCALE
    sun = sky("over", spot, f / 24)
    land.ground(spot)
    land.SHINE[0], land.LINE[0] = 1 - 0.62 * take.smooth(f, 60, 100), 1.5 * take.smooth(f, 74, 122)
    land.road(spot)
    land.SHINE[0], land.LINE[0] = 1.0, 0.0
    land.kerbs(spot)
    land.houses(spot, people=f < 60)
    land.parked(spot)
    land.woods(spot, where)
    lights_come_on(f, spot)
    if f < 70:
        apron(spot, (-70, -9), (60, 16))
    hand_shadow(f, spot, sun)
    haze(sun)


def apron(spot: land.Spot, low=(-60, -40), high=(40, 40)) -> None:
    """Wet tarmac right under the lens, finer than the map can show it."""
    xs, ys = np.arange(low[0], high[0] + 1, 1.0), np.arange(low[1], high[1] + 1, 1.0)
    x, y = np.meshgrid(xs, ys)
    flat = np.stack([x.ravel(), y.ravel(), np.zeros(x.size)], -1)
    back = np.array(spot.turn.inverted().to_3x3())
    place = flat @ back.T + spot.at
    place[:, 2] = spot.at[2] - 0.012
    n = len(flat)
    land.solid("apron", place, land.grid(len(ys), len(xs)), land.asphalt(), spot, map=place, road=np.c_[flat[:, 0], flat[:, 1], np.full(n, 200.0)], drive=np.full(n, 60.0))


def out_spot() -> land.Spot:
    """Before the garage door, which looks to 307 degrees: the sun stands almost in it."""
    first = box_spot()
    return land.Spot(float(first.at[0]), float(first.at[1]), 307)


def out(f: float) -> None:
    spot = out_spot()
    sun = sky("out", spot, 66 + f / 24)
    land.ground(spot)
    land.road(spot, 0, None, 3.0)
    land.houses(spot)
    for o in list(bpy.data.objects):  # nothing may stand before the sun
        if o.name.startswith(("stand", "house")):
            p = o.matrix_world @ o.data.vertices[0].co
            if p.x < 0 and abs(math.degrees(math.atan2(p.y, -p.x)) - math.degrees(math.atan2(sun.y, -sun.x))) < 24:
                bpy.data.objects.remove(o)
    land.woods(spot, Vector((0, 0, 0)), 2500)
    apron(spot, (-34, -60), (12, 60))
    wall, post = land.worn("pit wall top", (0.32, 0.31, 0.30)), take.kit.plain("fence", (0.03, 0.03, 0.03), 0.6)
    for k in range(30):  # the wall between the pit lane and the straight, block by block
        y = -1500 + 100 * k
        take.box((-760, y, -0.4), (-748, y + 97, 42), wall)
        take.tube((-754, y + 5, 40), (-749, y + 5, 124), 1.0, post)
    for z in (62, 84, 106, 122):
        take.tube((-751, -1500, z), (-751, 1500, z), 0.28, post)
    lights_come_on(20, spot)
    steam_drain(f)
    haze(sun, 0.0004)
    take.BESIDE["sun"] = np.array(sun)
    take.lamp((-420, -60, 60), (-60, 0, 16), (120, 220), 2.4, (1.0, 0.72, 0.42), only=True)
    for side in (-1, 1):  # the wet ground throws the evening up at its belly and flanks; only the gold knows of it
        take.lamp((20 + rolled(f) * -0.0, 190 * side, 6), (-60, 0, 14), (420, 60), 5.0, (1.0, 0.74, 0.44), only=True)
    take.lamp((230, 0, 130), (-120, 0, 24), (260, 120), 2.6, (0.66, 0.80, 1.0), only=True)


def steam_drain(f: float) -> None:
    """A drain in the lane that steams: parcels for `air3.py`, no volume."""
    pick = np.random.default_rng(12)
    born = pick.uniform(-90, 50, 900)
    age = (f - born) / 24
    alive = (age > 0) & (age < 3.4)
    u = pick.normal(0, 1, (900, 3))[alive]
    a = age[alive]
    p = np.stack([-9.5 + 0.35 * a + 0.35 * u[:, 0] * a, 5.0 + 0.7 * a + 0.3 * u[:, 1] * a, 0.05 + 0.75 * a + 0.16 * u[:, 2] * a], -1)
    take.BESIDE["mist"] = np.c_[p, 0.10 + 0.22 * a, 0.0005 * (1 - a / 3.4)].astype(np.float32)


def grid_scene(f: float, full=1.0, eye_=None) -> None:
    """The last row. Seven black cars stand before us, one sees their red lights and the same lights in the road."""
    import lap

    here = lap.spot("race_a")
    lap.PARTS.clear()
    ours = [o.name for o in take.kit.group("car").objects]
    lap.PARTS[0] = {"body": [n for n in ours if not n.startswith("wheel")], "wheels": [n for n in ours if n.startswith("wheel")]}
    sun = sky("grid", here, 30, gain=1.7 * full)
    for o in bpy.data.objects:
        if o.name.startswith("sun"):
            o.data.energy *= full
    if full > 0.045:
        look = lap.primer()
        for k in range(1, 8):
            lap.PARTS[k] = lap.black_car(k, sys.argv[1], look, None)
            bpy.data.materials[f"rain light {k}"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 60 * lap.blinks(k, 0, "race_a")
            way, flat = lap.stand("race_a", k, 0.0), lap.stand("race_a", k, 0.0, leaning=False)
            for name in lap.PARTS[k]["body"]:
                bpy.data.objects[name].matrix_world = way @ bpy.data.objects[name].matrix_world
            for name in lap.PARTS[k]["wheels"]:
                bpy.data.objects[name].matrix_world = flat @ bpy.data.objects[name].matrix_world
        land.houses(here)
        land.woods(here, Vector((0, 0, 0)), 3500)
        lights_come_on(200, here)
        land.kerbs(here)
        lap.rails(here, -160, 380)
    land.ground(here)
    land.road(here, -300, 700, 1.0, (-70, 130), "grid")
    haze(sun, 0.0006)
    pick = np.random.default_rng(3)
    p = np.stack([pick.uniform(-95, 12, 500), pick.normal(0, 8, 500), 0.25 + 1.1 * pick.random(500) ** 2], -1)
    size = pick.uniform(0.6, 2.0, 500)
    take.BESIDE["mist"] = np.c_[p, size, np.full(500, 0.010 * full)].astype(np.float32)
    take.BESIDE["sun"] = np.array(sun)
    rows = [[*(lap.stand("race_a", k, 0.0) @ (Vector((158, 0, 33)) * SCALE)), lap.blinks(k, 0, "race_a") * full] for k in range(1, 8)]
    take.BESIDE["lights"] = np.array(rows)
    o = take.lamp((120, -260, 120), (30, -20, 20), (240, 120), 1.7 * full, (1.0, 0.80, 0.56), only=True, hard=1)
    o.matrix_world = lap_stand() @ take.Matrix.LocRotScale(o.location, o.rotation_euler, None)


def down(f: float) -> None:
    grid_scene(f)
    take.BESIDE["veil"] = np.array(1 - take.smooth(f, 3, 15))


def grid(f: float) -> None:
    grid_scene(f)


THROUGH = 26.5  # the picture on which the lens is in the middle of the drop


def stop(f: float) -> None:
    """Every drop hangs. One of them hangs on our way: we go through it, and the whole circuit stands on its head in it."""
    grid_scene(f)
    way = lap_stand()
    lens = Vector(eye_stop(f)[0])
    hang = [Vector(eye_stop(THROUGH)[0])]
    pick = np.random.default_rng(21)
    take.kit.drops((0, 0, 0), 0, (0, 0, 0))
    for k in range(330):
        p = Vector((pick.uniform(-170, 190), pick.uniform(-290, 70), 2 + 105 * pick.random() ** 1.5))
        q = way @ (p * SCALE) / SCALE
        r = 0.30 * pick.lognormal(0, 0.60) if k > 14 else pick.uniform(0.9, 2.2)
        if (q - lens).length < 26 + 9 * r or (q - hang[0]).length < 12:
            continue
        o = bpy.data.objects.new("drop", take.kit._wobbled(bpy.data.meshes["drop"], k % 7))
        o.location, o.scale = q * SCALE, (r * SCALE,) * 3
        take.kit.group("water").objects.link(o)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=1)
    big = bpy.context.object
    p = np.empty(len(big.data.vertices) * 3)
    big.data.vertices.foreach_get("co", p)
    p = p.reshape(-1, 3)
    p *= (1 + 0.030 * np.sin(2.1 * p[:, 2] + 1) + 0.018 * np.sin(3 * p[:, 0] + 2 * p[:, 1]))[:, None]
    big.data.vertices.foreach_set("co", p.ravel())
    big.data.shade_smooth()
    big.location, big.scale = hang[0] * SCALE, (4.6 * SCALE, 4.6 * SCALE, 4.8 * SCALE)
    big.data.materials.append(bpy.data.materials["drop"])
    bird(f, way)


def bird(f: float, way) -> None:
    """A crow that hangs over the track with its wings up, upper right."""
    body = [(-4, 0, 0), (0, 0.5, 0.4), (0, -0.5, 0.4), (4.4, 0, 0.1), (0, 0, -0.5)]
    wing = [(1.2, 0.3, 0.3), (-1.4, 0.3, 0.3), (-1.8, 4.6, 3.0), (-0.2, 8.6, 3.6), (2.6, 7.2, 3.0), (2.0, 3.0, 2.0)]
    rows = body + wing + [(x, -y, z + 0.5) for x, y, z in wing]
    faces = [(0, 1, 4), (0, 2, 4), (3, 1, 4), (3, 2, 4), (0, 1, 2), (3, 1, 2), tuple(range(5, 11)), tuple(range(11, 17))]
    o = take.mesh("crow", [(x * 1.5, y * 1.5, z * 1.5) for x, y, z in rows], faces, take.kit.plain("crow", (0.006, 0.006, 0.007), 0.5))
    o.matrix_world = way @ take.Matrix.Translation(Vector((-250, 90, 105)) * SCALE) @ take.Matrix.Rotation(0.5, 4, "Z")


def moves(shot: str, f: float) -> dict:
    """What moves: the car that rolls out, the one wheel that still turns when time stands."""
    import lap

    ours = [o.name for o in take.kit.group("car").objects]
    if shot == "out":
        way = take.Matrix.Translation(Vector((-rolled(f) * SCALE, 0, 0)))
        turn_ = -rolled(f) / 14.15
        out_ = {}
        for name in ours:
            out_[name] = way @ lap.wheel(name, {"steer": 0, "spin": turn_ * -1, "spin_rear": turn_ * -1}, take.Matrix.Identity(4)) if name.startswith("wheel") else way
        return out_
    if shot == "over":
        place = take.Matrix.Translation(Vector((-1.3475, 0, 0.02)))
        return dict.fromkeys(ours, place)
    way, flat = lap.stand("race_a", 0, 0.0), lap_stand()
    left = 41 - f if shot == "stop" else 41.0
    spin = math.radians(1.0 * left + 5.0 * left * left / 82) + (math.radians(6 * (41 - f)) if shot != "stop" else 0)
    import shoot

    state = {"steer": 0.0, "spin": -(shoot.held(37) - spin), "spin_rear": 0.0}
    return {name: lap.wheel(name, state, flat) if name.startswith("wheel") else way for name in ours}


SHOTS = {"out": out, "over": over, "down": down, "grid": grid, "stop": stop}


def build(shot: str, f: float) -> None:
    land.FOLDER[0] = Path(sys.argv[1]).resolve().parent
    import lap

    here = {"out": out_spot, "over": box_spot}.get(shot, lambda: lap.spot("race_a"))()
    land.CLOSE[0] = here.back(Vector(eye(shot, f)[0]) * SCALE)[:2]
    SHOTS[shot](f)


if __name__ == "__main__":
    land.FOLDER[0] = Path(sys.argv[1]).resolve().parent
    take.run(build, eye, moves, lambda shot: 0.5, lambda shot: 0.0004)
