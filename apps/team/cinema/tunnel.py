"""The wind tunnel: the hall in which the car was closed wakes up, and one sees the air (F23 to F25 of the plan).

    tunnel   one take round the car without a stop: fan, smoke, pressure, streamlines, paint and whirls, gold; then over the
             wing to the halo, and out through it, as the driver sees it
    rage     from the side: wheels, belt and air at full speed. `wave.py` lets the race come through it

The air is the accepted solution of our engineering site (`flow.py`). A sheet of laser light runs over the car from nose to
tail; what is behind it has changed. So each change has a cause that one can see. Nothing is written on any wall.
"""

import math
import sys
from functools import cache
from pathlib import Path

import bpy
import kit
import metal
import numpy as np
import cut
import pits
import shoot
import take
from kit import SCALE, plain
from mathutils import Matrix, Vector
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from take import lamp, smooth

WIDE, HIGH, FIRST, LAST = 330.0, 290.0, -820.0, 640.0  # the hall, in mm of the car: half its width, its height, its ends
FAN = (600.0, 0.0, 128.0, 150.0)  # where it turns, and how large
# The four sweeps of the laser: picture on which it touches the nose, and what the car is after it.
GOLD, PRESSURE, LINES, PAINT, GLASS = 0, 1, 2, 3, 4
SWEEPS = ((98, PRESSURE), (142, LINES), (182, PAINT), (218, GLASS), (268, GOLD))
RUNS = 24  # pictures the laser needs from nose to tail
LONG_BUILT = 112
SHOUT = 372  # where the take ends: lights out
TAKE = cut.V3["tunnel"][1]  # so many pictures it lasts now; all keys below are still written in the old ones
HASTE = SHOUT / TAKE
FIRES, TEARS = 226, 346  # the gas bites behind the car; the light before it begins to open


# --- the camera: it slows down where there is something to see, and never stands ------------------------

KEYS = [  # picture, eye, aim, lens. Before 0 lies `built`: the parts come home while the lens goes round to the front
    (-114, (214, -268, 47), (58, 0, 43), 33),
    (-60, (62, -288, 41), (50, 0, 36), 34),
    (-26, (-128, -226, 26), (62, 0, 40), 30),
    (-2, (-250, -128, 20), (96, 0, 50), 27),
    (44, (-206, -138, 21), (60, 0, 40), 30),
    (74, (-142, -132, 24), (-22, 0, 19), 41),
    (98, (-108, -150, 30), (0, 0, 20), 40),
    (124, (-40, -196, 52), (40, 0, 24), 38),
    (150, (30, -206, 84), (56, 0, 24), 38),
    (176, (84, -140, 190), (66, 0, 16), 36),
    (202, (150, -86, 214), (76, 0, 14), 36),
    (228, (262, -112, 104), (108, 0, 30), 40),
    (252, (308, -70, 78), (112, 0, 34), 40),
    (272, (250, -12, 84), (40, 0, 42), 32),
    (290, (128, 0, 76), (-140, 0, 45), 25),
    (308, (80, 0, 54.5), (-300, 0, 44), 21),
    (SHOUT + 4, (73, 0, 50.5), (-400, 0, 45), 21),
]


@cache
def path():
    rows = [[*e, *a, math.log(n)] for _, e, a, n in KEYS]
    return PchipInterpolator([k[0] for k in KEYS], rows), make_smooth([k[0] for k in KEYS], rows)


def make_smooth(at, rows):
    """The keys, and then a hand that weighs something: the mean over eleven pictures. So no key can be felt."""
    first, t = PchipInterpolator(at, rows), np.arange(-132, SHOUT + 24, 0.25)
    v = first(np.clip(t, at[0], at[-1]))
    w = np.hanning(61)
    w /= w.sum()
    v = np.stack([np.convolve(np.pad(c, 30, mode="edge"), w, "valid") for c in v.T], -1)
    return lambda f: np.array([np.interp(f, t, c) for c in v.T])


SIDE = ((50, -238, 19), (50, 0, 27), 33)  # `rage` and the first shot of the race have the same lens in the same place


def eye(shot: str, f: float):
    if shot == "rage":
        where, look, lens = SIDE
        shake = smooth(f, 0, 26) * 0.55
        where = Vector(where) + Vector((-10 * smooth(f, 0, 90), 0, 0)) + shake * shaking(f, 31)
        look = Vector(look) + 1.4 * shake * shaking(f, 41)
        return where, look, lens, 5.6, Vector((52, -30, 20))
    v = path()[1](f - LONG_BUILT if shot == "built" else f)
    where, look = Vector(v[:3]), Vector(v[3:6])
    if shot == "tunnel":  # the floor of the hall shakes, more with every sweep, and at the end the car itself
        hard = 0.16 * wind(shot, f) ** 2 * (1 + 0.8 * smooth(f, FIRES, FIRES + 30))
        where, look = where + 0.35 * hard * shaking(f, 71), look + hard * shaking(f, 81)
    near = Vector((min(150, max(-44, where.x * 0.55 + look.x * 0.45)), 0, 26))
    sharp = near.lerp(Vector((-30, 0, 30)), smooth(f, 285, 306))
    return where, look, math.exp(v[6]), 5.6 + 3 * smooth(f, 285, 306), sharp


def shaking(f: float, seed: int) -> Vector:
    import drive3

    t = f / 24
    return Vector([float(drive3.hum(t, seed + k, 9) * (0.45 + 0.55 * abs(drive3.hum(t, seed + 7 + k, 1.7)))) for k in range(3)])


# --- how fast everything is -----------------------------------------------------------------------------


def wind(shot: str, f: float) -> float:
    """Speed of the air, 1 as solved. The fan needs two seconds; at the end it runs out while five hits fall."""
    if shot == "built":
        return 0.0
    if shot == "rage":
        return 1.0 + 1.5 * smooth(f, 0, 30)
    return 0.9 * smooth(f, 4, 70) + 0.7 * smooth(f, 90, 250) + 0.9 * smooth(f, 262, SHOUT)


@cache
def blown(shot: str) -> tuple[np.ndarray, np.ndarray]:
    """How far the air has gone until a picture, in mm. 20 m/s are 833 mm a picture: one would see nothing. We slow it 60 times."""
    t = np.arange(-4, 480, 0.25)
    return t, np.cumsum([wind(shot, x) * 24.0 * 0.25 for x in t])


def gone(shot: str, f: float) -> float:
    return float(np.interp(f, *blown(shot)))


def turned(shot: str, f: float) -> float:
    """The angle of the fan. It is heavy."""
    t = np.arange(-4, 480, 0.25)
    return float(np.interp(f, t, np.cumsum([(0.02 + 0.30 * wind(shot, x) ** 1.3) * 0.25 for x in t])))


def rolled(shot: str, f: float) -> float:
    t = np.arange(-4, 480, 0.25)
    return float(np.interp(f, t, np.cumsum([(min(5.0, 3.4 * wind(shot, x) ** 1.5)) * 0.25 for x in t])))


def moves(shot: str, f: float) -> dict:
    out = {}
    if shot == "built":  # December's five hits: axles, wheels, seat and halo, wings, gas. The last is the click
        import parts

        for name, (off, spin) in parts.pose("close" if f < 88 else "lock", f if f < 88 else f - 88).items():
            out[name] = Matrix.Translation(off * SCALE) @ spin.to_matrix().to_4x4()
        return out
    spin, shake = rolled(shot, f), 0.13 * min(2.2, wind(shot, f) ** 2) + (0.30 * smooth(f, 4, 26) if shot == "rage" else 0)
    jolt = take.spot(shake * shaking(f, 61))
    for o in kit.group("car").objects:
        part = Matrix.Translation(Vector((0, 0, jolt.z if o.name.startswith("wheel") else jolt.z * 2)) if not o.name.startswith("wheel") else (0, 0, 0))
        if o.name.startswith(("wheel", "axle")):
            part = take.about((o["middle"][0], 0, 14.15), Matrix.Rotation(-spin, 3, "Y"))
        out[o.name] = part
    for name in RIDES:
        out[name] = Matrix.Translation(Vector((0, 0, jolt.z * 2)))
    out["fan"] = take.about(FAN[:3], Matrix.Rotation(turned(shot, f), 3, "X"))
    return out


# --- the colour of the car -------------------------------------------------------------------------------


@cache
def air() -> dict:
    d = np.load(Path(sys.argv[1]).resolve().parent / "flow.npz")
    return {k: d[k] for k in d.files}


def laser(shot: str, f: float) -> tuple[float, int, int]:
    """Where the sheet of light stands, what is before it, what behind it."""
    before = after = GOLD
    where = -400.0
    if shot == "tunnel":
        for first, kind in SWEEPS:
            if f >= first - 3:
                before, after = after, kind
                where = -56 + 226 * (f - first) / RUNS
    return where, before, after


def write_pressure() -> None:
    """Gives every point of the car the solved pressure of the nearest place of the solved skin, and how hard the air rubs there."""
    d = air()
    tree, rub = cKDTree(d["skin"]), cKDTree(d["paint"])
    for o in kit.group("car").objects:
        if o.type != "MESH" or not len(o.data.vertices):
            continue
        p = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", p)
        m = np.array(o.matrix_world)
        p = (p.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]) / SCALE
        p[:, 1] = np.abs(p[:, 1])
        if d["skin"][:, 1].mean() < 0:
            p[:, 1] *= -1
        far, k = tree.query(p, k=6)
        w = 1 / (far + 0.3) ** 2
        cp = (d["cp"][k] * w).sum(1) / w.sum(1)
        q = p.copy()
        if d["paint"][:, 1].mean() * p[:, 1].mean() < 0:
            q[:, 1] *= -1
        for name, v in (("cp", cp), ("rub", d["rub"][rub.query(q)[1]])):
            if name not in o.data.attributes:
                o.data.attributes.new(name, "FLOAT", "POINT")
            o.data.attributes[name].data.foreach_set("value", v.astype(np.float32))


SCALE_CP = ((-1.0, (0.020, 0.030, 0.22)), (-0.60, (0.015, 0.14, 0.50)), (-0.32, (0.02, 0.42, 0.50)), (-0.12, (0.10, 0.50, 0.20)), (0.08, (0.72, 0.58, 0.05)), (0.38, (0.85, 0.20, 0.02)), (0.9, (0.55, 0.012, 0.012)))


def skin_of(p: metal.Paint, kind: int):
    """What the car wears behind the laser. Gives a shader."""
    tree = p.mat.node_tree
    s = tree.nodes.new("ShaderNodeBsdfPrincipled")
    if kind == PRESSURE:
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "B_SPLINE"
        while len(ramp.color_ramp.elements) < len(SCALE_CP):
            ramp.color_ramp.elements.new(0.5)
        for e, (v, c) in zip(ramp.color_ramp.elements, SCALE_CP, strict=True):
            e.position, e.color = (v + 1.0) / 2.0, (*c, 1)
        p.feed(ramp.inputs[0], p.between(p.node("Attribute", attribute_name="cp").outputs["Fac"], -1.0, 1.0, 0, 1))
        p.feed(s.inputs["Base Color"], ramp.outputs[0])
        p.feed(s.inputs["Emission Color"], ramp.outputs[0])
        s.inputs["Emission Strength"].default_value = 0.35
        s.inputs["Roughness"].default_value, s.inputs["Coat Weight"].default_value, s.inputs["Coat Roughness"].default_value = 0.42, 1.0, 0.08
    elif kind == GLASS:  # the gold becomes glass: only its edges stay, and one looks at the heart
        clear, rim, both = (tree.nodes.new(k) for k in ("ShaderNodeBsdfTransparent", "ShaderNodeEmission", "ShaderNodeMixShader"))
        edge = tree.nodes.new("ShaderNodeLayerWeight")
        edge.inputs["Blend"].default_value = 0.30
        share = p.math("POWER", edge.outputs["Facing"], 2.2)
        p.feed(rim.inputs[0], p.mix(share, (0.25, 0.55, 1.0), (1.0, 0.78, 0.42)))
        p.feed(rim.inputs[1], p.math("ADD", p.math("MULTIPLY", share, 1.5), 0.02))
        clear.inputs[0].default_value = (0.93, 0.95, 0.97, 1)
        p.feed(both.inputs[0], p.math("ADD", p.math("MULTIPLY", share, 0.75), 0.035))
        tree.links.new(clear.outputs[0], both.inputs[1])
        tree.links.new(rim.outputs[0], both.inputs[2])
        return both.outputs[0]
    elif kind == LINES:  # the gold goes back, so that the air is the picture
        s.inputs["Base Color"].default_value, s.inputs["Metallic"].default_value = (0.055, 0.042, 0.030, 1), 1.0
        s.inputs["Roughness"].default_value = 0.34
    else:  # flow paint: black primer, over it oil with light in it
        rub = p.node("Attribute", attribute_name="rub").outputs["Fac"]
        calm = p.between(rub, 0.0, 1.0, 1.0, 0.0)
        s.inputs["Base Color"].default_value, s.inputs["Roughness"].default_value = (0.006, 0.007, 0.008, 1), 0.38
        s.inputs["Coat Weight"].default_value, s.inputs["Coat Roughness"].default_value = 0.6, 0.15
        s.inputs["Emission Color"].default_value = (0.30, 1.0, 0.16, 1)
        p.feed(s.inputs["Emission Strength"], p.math("MULTIPLY", p.math("POWER", calm, 2.0), 0.10))
    return s.outputs[0]


def heart(shot: str, f: float) -> None:
    """The dream of our car: where the real one has a bottle of gas, behind the glass runs the turbo engine of RallyBench (Matthew
    Abides, MIT; `film-work/engine.py`). Its exhaust side grows hot, it trembles with its own revs."""
    if GLASS not in laser(shot, f)[1:]:
        return
    file = Path(sys.argv[1]).resolve().parent / "engine.blend"
    if not file.exists():
        return
    with bpy.data.libraries.load(str(file)) as (there, here):
        here.collections = ["engine"]
    hot = smooth(f, 214, 262)
    glow = metal.Paint("hot pipe")
    cloud = glow.noise(0.05, detail=5)
    iron = glow.finish(Base_Color=(0.05, 0.035, 0.03), Metallic=0.9, Roughness=0.42, Emission_Color=(1.0, 0.20 + 0.10 * hot, 0.03), Emission_Strength=glow.math("MULTIPLY", glow.between(cloud, 0.3, 0.7, 0.45, 1.0), 9.0 * hot**1.6))
    shiver = 0.0035 * shaking(f * 3.1, 91)
    way = Matrix.Translation(Vector(((99 - kit.MIDDLE) * SCALE, 0, 24.5 * SCALE)) + shiver) @ Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Scale(0.98, 4) @ Matrix.Translation((0, -1.44, -0.49))
    for o in list(here.collections[0].objects):
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world = way @ o.matrix_world
        if o.name.startswith(("HEADER", "COLLECTOR", "TURBINE", "DOWNPIPE", "WASTEGATE")):
            o.data = o.data.copy()
            for i in range(len(o.data.materials)):
                o.data.materials[i] = iron
    for where, size, much, colour in (((92, 0, 30), (16, 16), 70.0 * hot, (1.0, 0.36, 0.10)), ((84, -6, 60), (40, 20), 46.0, (1.0, 0.86, 0.66)), ((120, 8, 62), (40, 20), 40.0, (0.66, 0.82, 1.0))):
        lamp(where, (98, 0, 22), size, much, colour).visible_camera = False


def wear(shot: str, f: float) -> None:
    """Puts both states into each material of the car, and the line of the laser between them."""
    at, before, after = laser(shot, f)
    done = set()
    for o in kit.group("car").objects:
        for look in [m for m in o.data.materials if m] if o.type == "MESH" else ():
            if look.name in done:
                continue
            done.add(look.name)
            tyre = o.name.startswith(("wheel", "bearing", "axle"))
            tree = look.node_tree
            out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
            gold = out.inputs["Surface"].links[0].from_socket
            p = metal.Paint.__new__(metal.Paint)
            p.mat, p.nodes = look, tree.nodes
            x = p.node("SeparateXYZ", p.nodes.new("ShaderNodeNewGeometry").outputs["Position"]).outputs[0]
            states = [gold if k == GOLD or tyre else skin_of(p, k) for k in (before, after)]
            if states[0] != states[1]:
                both = tree.nodes.new("ShaderNodeMixShader")
                p.feed(both.inputs[0], p.math("LESS_THAN", x, at * SCALE))
                tree.links.new(states[0], both.inputs[1])
                tree.links.new(states[1], both.inputs[2])
                last = both.outputs[0]
            else:
                last = states[0]
            tree.links.new(beam(p, x, at, last), out.inputs["Surface"])


def beam(p: metal.Paint, x, at: float, body):
    """The thin line that the sheet of light draws on whatever it meets."""
    if at < -390:
        return body
    tree = p.mat.node_tree
    off = p.math("ABSOLUTE", p.math("SUBTRACT", x, at * SCALE))
    core = p.math("EXPONENT", p.math("MULTIPLY", p.math("MULTIPLY", off, off), -1 / (0.55 * SCALE) ** 2))
    halo = p.math("EXPONENT", p.math("MULTIPLY", off, -1 / (4.5 * SCALE)))
    glow = tree.nodes.new("ShaderNodeEmission")
    glow.inputs[0].default_value = (0.45, 1.0, 0.92, 1)
    p.feed(glow.inputs[1], p.math("ADD", p.math("MULTIPLY", core, 9.0), p.math("MULTIPLY", halo, 0.35)))
    both = tree.nodes.new("ShaderNodeAddShader")
    tree.links.new(body, both.inputs[0])
    tree.links.new(glow.outputs[0], both.inputs[1])
    return both.outputs[0]


# --- the air ------------------------------------------------------------------------------------------------


def strands(name: str, p: np.ndarray, radius, look, **written) -> None:
    """Many thin curves as one thing. Every array that is written has one value for each point."""
    curves = bpy.data.hair_curves.new(name)
    n, k = p.shape[:2]
    curves.add_curves([k] * n)
    curves.attributes["position"].data.foreach_set("vector", (p * SCALE).astype(np.float32).ravel())
    for word, v in {"radius": np.broadcast_to(radius, (n, k)) * SCALE, **written}.items():
        a = curves.attributes.get(word) or curves.attributes.new(word, "FLOAT", "POINT")
        a.data.foreach_set("value", np.broadcast_to(v, (n, k)).astype(np.float32).ravel())
    curves.materials.append(look)
    o = bpy.data.objects.new(name, curves)
    o.visible_shadow = o.visible_diffuse = False
    bpy.context.scene.collection.objects.link(o)


def thread(name: str, colour, strong: float):
    """A thread that shines by itself and lets through what is behind it: `much` says how much of it is there."""
    p = metal.Paint(name)
    tree = p.mat.node_tree
    out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    clear, glow, both = (tree.nodes.new(k) for k in ("ShaderNodeBsdfTransparent", "ShaderNodeEmission", "ShaderNodeMixShader"))
    if callable(colour):
        p.feed(glow.inputs[0], colour(p))
    else:
        glow.inputs[0].default_value = (*colour, 1)
    glow.inputs[1].default_value = strong
    p.feed(both.inputs[0], p.node("Attribute", attribute_name="much").outputs["Fac"])
    tree.links.new(clear.outputs[0], both.inputs[1])
    tree.links.new(glow.outputs[0], both.inputs[2])
    tree.links.new(both.outputs[0], out.inputs["Surface"])
    p.mat.cycles.emission_sampling = "NONE"
    return p.mat


def by_speed(p: metal.Paint):
    ramp = p.nodes.new("ShaderNodeValToRGB")
    for _ in range(3):
        ramp.color_ramp.elements.new(0.5)
    for e, (v, c) in zip(ramp.color_ramp.elements, ((0.0, (0.05, 0.10, 0.9)), (0.42, (0.02, 0.55, 0.9)), (0.66, (0.75, 0.85, 0.75)), (0.82, (1.0, 0.55, 0.10)), (1.0, (1.0, 0.16, 0.03))), strict=True):
        e.position, e.color = v, (*c, 1)
    p.feed(ramp.inputs[0], p.between(p.node("Attribute", attribute_name="fast").outputs["Fac"], 0.25, 1.15, 0, 1))
    return ramp.outputs[0]


def blow(shot: str, f: float) -> None:
    d, far, strong = air(), gone(shot, f), wind(shot, f)
    at, before, after = laser(shot, f)
    pick = np.random.default_rng(8)

    def shown(p, kind):  # a thing of one state is there on that side of the laser on which the car wears it
        behind = 1 / (1 + np.exp(np.clip((p[..., 0] - at) / 5, -40, 40)))
        return behind * (after == kind) + (1 - behind) * (before == kind)

    # Smoke: it comes in from the front, puff after puff, each thread with its own.
    p, t = d["smoke/p"], d["smoke/t"] + 360
    n = len(p)
    puffs = 0.5
    for size, much, seed in ((70, 0.30, 1), (26, 0.24, 2), (11, 0.13, 3)):
        puffs = puffs + much * wave((far - t) / size + 50 * np.random.default_rng(seed).random((n, 1)), seed)
    head = 1 / (1 + np.exp(np.clip((t - far) / 9, -40, 40)))  # the first smoke has a front
    # One thread at first, then a comb. It stands in the middle of the car and behind it: what is before the car would only hide it.
    side = p[:, :1, 1]
    open_ = smooth(f, 262, 300) * 0.5 if shot == "tunnel" else 0.10
    rows = np.where(np.abs(side) < 3, 1.0, np.where(side > 0, 0.55, 0.9 * open_)) * (np.abs(side) < 70 * smooth(f, 52, 92) + 3.2 if shot == "tunnel" else 1.0)
    less = {GOLD: 1.0, PRESSURE: 0.30, LINES: 0.05, PAINT: 0.06, GLASS: 0.16}
    mode = sum(shown(p, k) * v for k, v in less.items())
    last = smooth(f, 262, 290) if shot == "tunnel" else 1.0
    much = np.clip(puffs, 0.03, 1) ** 1.4 * head * rows * mode * (0.50 + 0.1 * last) * (1.0 if shot == "tunnel" else 0.62) * min(1, strong * 2.5 + 0.0)
    much *= np.clip(1 - (p[..., 0] - 180) / 330, 0.12, 1)
    look = thread("smoke", (0.80, 0.90, 1.0), 0.62)
    strands("smoke", p, 0.075 + 0.0007 * np.clip(t - 300, 0, 500), look, much=np.clip(much, 0, 0.92))
    # The soft part of it is not a thread: parcels for `air3.py`.
    k = pick.integers(0, p.shape[1], (n, 26))
    row = np.arange(n)[:, None]
    q, w = p[row, k], much[row, k]
    size = 0.055 + 0.00045 * np.clip(t[row, k] - 300, 0, 500)
    take.BESIDE["mist"] = np.c_[q.reshape(-1, 3) * SCALE, size.ravel(), (w * 0.00022 * (1.0 if shot == "tunnel" else 2.4)).ravel()].astype(np.float32)
    # Streamlines over the skin, coloured by how fast the air is there.
    p, speed, t = d["near/p"], d["near/speed"], d["near/t"] + 160
    lines = shown(p, LINES)
    if lines.max() > 0.01:
        run = ((far * 1.0 - t) / 120 + np.random.default_rng(4).random((len(p), 1))) % 1.0
        beads = 0.20 + 0.80 * np.exp(-((run - 0.5) ** 2) / 0.035)
        strands("streamlines", p, 0.075, thread("streamline", by_speed, 2.3), much=np.clip(lines * beads, 0, 1), fast=speed)
    # Behind the ends of wings and wheels it turns.
    p, speed, t = d["turning/p"], d["turning/speed"], d["turning/t"]
    both = shown(p, PAINT) + 0.5 * shown(p, LINES)
    if both.max() > 0.01:
        run = ((far - t) / 60 + np.random.default_rng(5).random((len(p), 1))) % 1.0
        strands("whirls", p, 0.085, thread("whirl", (0.30, 0.85, 1.0), 1.9), much=np.clip(both * (0.22 + 0.7 * np.exp(-((run - 0.5) ** 2) / 0.05)), 0, 1))
    # The paint: each line of oil as the air has drawn it.
    if PAINT in (before, after) and shot == "tunnel" and f > 170:
        paint, cuts = d["paint"], d["cuts"]
        some = [i for i in range(len(cuts) - 1) if cuts[i + 1] - cuts[i] > 24][::1]
        rows = np.stack([paint[np.linspace(cuts[i], cuts[i + 1] - 1, 40).round().astype(int)] for i in some])
        for side in (1, -1):
            q = rows * (1, side, 1)
            q = q + 0.12 * np.sign(q - np.array((54, 0, 20)))  # a hair over the metal
            long = np.sin(np.linspace(0, np.pi, 40)) ** 0.5
            vary = np.random.default_rng(6).uniform(0.35, 1, (len(q), 1))
            strands("paint", q, 0.11 * long * vary, thread("oil", (0.34, 1.0, 0.20), 1.25), much=np.clip(shown(q, PAINT) * 0.9 * vary, 0, 1))


def wave(x: np.ndarray, seed: int) -> np.ndarray:
    """Soft noise along one line, between -1 and 1."""
    table = np.random.default_rng((3, seed)).uniform(-1, 1, 1024)
    k = np.floor(x).astype(int)
    u = x - k
    u = u * u * (3 - 2 * u)
    return table[k % 1024] * (1 - u) + table[(k + 1) % 1024] * u


# --- the hall -------------------------------------------------------------------------------------------------


def painted(name: str, colour, rough=(0.30, 0.52), photo="brushed_concrete"):
    """Painted steel sheet, photographed structure under the paint, dull where hands and water were, darker at its foot."""
    look = pits.photo(name, photo, 3.1, colour, rough, 0.35)
    return look


def hall(shot: str, f: float) -> None:
    """A tunnel of steel: sheets with screws, ribs, lamps in the ribs, a belt under the car, honeycomb before and a fan behind."""
    at, *_ = laser(shot, f)
    wall, floor, dark = painted("tunnel wall", (0.30, 0.36, 0.43)), painted("tunnel floor", (0.20, 0.215, 0.235), (0.10, 0.34), "concrete_floor_worn_001"), plain("rib", (0.018, 0.020, 0.024), 0.42, 0.6)
    rubber, steel, screw = plain("belt", (0.010, 0.010, 0.011), 0.34), plain("edge", (0.34, 0.35, 0.37), 0.28, 1.0), plain("screw", (0.16, 0.165, 0.17), 0.35, 1.0)
    pick = np.random.default_rng(12)
    s = pits.Shape()
    add = lambda a, b, k: s.box(Vector(a) * SCALE, Vector(b) * SCALE, k)  # noqa: E731
    theirs = nvidia_hall(dark)
    step = 84.0
    for k in range(int((LAST - FIRST) / step) + 1 if not theirs else 0):
        x = FIRST + k * step
        for side in (-1, 1):
            for z0, z1 in ((0, 96), (96, 192), (192, HIGH)):
                g, d = 0.5, pick.uniform(-0.25, 0.25)
                add((x + g, side * (WIDE + d), z0 + g), (x + step - g, side * (WIDE + 6), z1 - g), 0)
                for sx in np.linspace(x + 5, x + step - 5, 6):
                    for sz in (z0 + 5, z1 - 5):
                        add((sx - 0.7, side * (WIDE - 0.5), sz - 0.7), (sx + 0.7, side * (WIDE + 0.6), sz + 0.7), 3)
            add((x - 4.5, side * (WIDE - 13), 0), (x + 4.5, side * (WIDE + 2), HIGH), 1)
            add((x - 5.5, side * (WIDE - 15), 0), (x + 5.5, side * (WIDE - 13), HIGH), 2)
            add((x - 11, side * (WIDE - 19), 0), (x + 11, side * (WIDE + 2), 5), 1)
        add((x - 4.5, -WIDE, HIGH - 13), (x + 4.5, WIDE, HIGH), 1)
        for y in range(-3, 3):
            add((x + 0.5, y * WIDE / 3 + 0.5, HIGH), (x + step - 0.5, (y + 1) * WIDE / 3 - 0.5, HIGH + 4), 0)
    for side in (-1, 1):  # pipes and a cable tray along the wall: somebody works here
        for z, r in ((214, 4.2), (226, 2.6), (233, 2.0)) if not theirs else ():
            add((FIRST, side * (WIDE - 9) - r, z - r), (LAST, side * (WIDE - 9) + r, z + r), 1 if r > 3 else 2)
        add((-330, side * 62, 0.0), (330, side * 63.5, 0.9), 2)
    data = s.mesh("tunnel", [wall, dark, steel, screw])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("tunnel", data))
    take.box((FIRST, -WIDE, -4), (LAST, -62, 0), floor)
    take.box((FIRST, 62, -4), (LAST, WIDE, 0), floor)
    take.box((FIRST, -62, -4), (-330, 62, 0), floor)
    take.box((330, -62, -4), (LAST, 62, 0), floor)
    take.box((-330, -62, -4), (330, 62, -0.15), rubber)
    belt(shot, f, rubber)
    for side in (-1, 1):  # the rollers of the belt
        take.tube((side * 330, -62, -1.5), (side * 330, 62, -1.5), 3.2, steel)
    honeycomb(shot, f, dark)
    fan(dark, steel)
    import worn

    worn.old([bpy.data.objects.get(n) for n in ("fan", "ring", "hub", "fan wall")], 9.0, "working", floor=0.0)
    for look in (wall, floor, dark, rubber):
        if at > -390:
            tree = look.node_tree
            p = metal.Paint.__new__(metal.Paint)
            p.mat, p.nodes = look, tree.nodes
            out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
            x = p.node("SeparateXYZ", p.nodes.new("ShaderNodeNewGeometry").outputs["Position"]).outputs[0]
            tree.links.new(beam(p, x, at, out.inputs["Surface"].links[0].from_socket), out.inputs["Surface"])


def nvidia_hall(dark) -> bool:
    """Round the tunnel stands the hall of NVIDIA's Robot Badminton (`hall_bake.py`): forks of old concrete, a gallery with louvres,
    steel trusses under a roof of wired glass. Two rows, each twice as long as theirs. Our lamps hang on posts before them."""
    file = Path(sys.argv[1]).resolve().parent / "hall.blend"
    if not file.exists():
        return False
    with bpy.data.libraries.load(str(file)) as (there, here):
        here.collections = [c for c in there.collections if c.startswith("nv ")]
    row, roof = (next(c for c in here.collections if c.name.startswith(w)) for w in ("nv row", "nv roof"))
    put = bpy.context.scene.collection.objects
    for k in (-1, 1):
        for side in (-1, 1):
            o = bpy.data.objects.new("nv row", None)
            o.instance_type, o.instance_collection = "COLLECTION", row
            o.matrix_world = Matrix.Translation((k * 14.15 - 1.4, side * -1.35, 0)) @ Matrix.Rotation(0 if side > 0 else math.pi, 4, "Z")
            put.link(o)
        o = bpy.data.objects.new("nv roof", None)
        o.instance_type, o.instance_collection = "COLLECTION", roof
        o.matrix_world = Matrix.Translation((k * 14.15 - 1.4, 1.5, 0))
        put.link(o)
    for x in (FIRST - 4, FAN[0] - 62):  # above and beside our own end walls it is closed
        take.box((x - 3, -WIDE - 190, HIGH - 2), (x, WIDE + 190, 560), dark)
        for side in (-1, 1):
            take.box((x - 3, min(side * WIDE, side * (WIDE + 190)), 0), (x, max(side * WIDE, side * (WIDE + 190)), HIGH), dark)
    for side in (-1, 1):
        take.box((FIRST, min(side * WIDE, side * 520), -4), (LAST, max(side * WIDE, side * 520), -0.05), dark)
    return True


def belt(shot: str, f: float, look) -> None:
    """Rubber that runs with the wheels: seams and worn bands, moved by the picture."""
    p = metal.Paint.__new__(metal.Paint)
    p.mat, p.nodes = look, look.node_tree.nodes
    x, y, _ = p.node("SeparateXYZ", p.nodes.new("ShaderNodeNewGeometry").outputs["Position"]).outputs
    way = -14.15 * rolled(shot, f) * SCALE
    blur = 14.15 * min(5.0, 3.4 * wind(shot, f) ** 1.5) * 1.35 * SCALE  # how far it runs while the shutter is open
    place = p.node("CombineXYZ", p.math("MULTIPLY", p.math("SUBTRACT", x, -way), 1 / (1 + blur * 3)), y, 0.0).outputs[0]
    tex = p.node("TexNoise", place)
    tex.inputs["Scale"].default_value, tex.inputs["Detail"].default_value = 2.6, 6
    s = p.nodes["Principled BSDF"]
    p.feed(s.inputs["Base Color"], p.mix(p.between(tex.outputs[0], 0.35, 0.68, 0, 1), (0.007, 0.007, 0.008), (0.030, 0.029, 0.028)))
    p.feed(s.inputs["Roughness"], p.between(tex.outputs[0], 0.3, 0.7, 0.22, 0.48))


def honeycomb(shot: str, f: float, look) -> None:
    """Where the air comes from: thousands of cells, and cold light behind them."""
    rows, faces, x = [], [], FIRST + 20
    r = 9.5
    for j in range(-1, int(HIGH / (1.5 * r)) + 2):
        for i in range(-int(WIDE / (1.732 * r)) - 1, int(WIDE / (1.732 * r)) + 2):
            y, z = 1.732 * r * (i + 0.5 * (j % 2)), 1.5 * r * j
            first = len(rows)
            for a in range(6):
                t = math.radians(60 * a + 30)
                for q in (r * 0.90, r * 1.0):
                    rows += [(x, y + q * math.cos(t), z + q * math.sin(t)), (x - 26, y + q * math.cos(t), z + q * math.sin(t))]
            for a in range(6):
                b = (a + 1) % 6
                faces += [(first + 4 * a, first + 4 * b, first + 4 * b + 2, first + 4 * a + 2), (first + 4 * a, first + 4 * a + 1, first + 4 * b + 1, first + 4 * b)]
    take.mesh("honeycomb", rows, faces, look)
    on = 0.35 + 0.65 * smooth(f, 262, 310) if shot == "tunnel" else 1.0
    take.box((x - 62, -WIDE, 0), (x - 60, WIDE, HIGH), glowing("morning", (0.50, 0.70, 1.0), 0.85 * on, x))


def glowing(name: str, colour, strong: float, _):
    """A white wall far behind, brighter in its middle."""
    p = metal.Paint(name)
    _, y, z = p.node("SeparateXYZ", p.nodes.new("ShaderNodeNewGeometry").outputs["Position"]).outputs
    off = p.math("ADD", p.math("POWER", p.math("DIVIDE", y, 190 * SCALE), 2.0), p.math("POWER", p.math("DIVIDE", p.math("SUBTRACT", z, 100 * SCALE), 120 * SCALE), 2.0))
    return p.finish(Base_Color=(0, 0, 0), Emission_Color=colour, Emission_Strength=p.math("MULTIPLY", p.math("EXPONENT", p.math("MULTIPLY", off, -1.0)), strong * 3))


def fan(dark, steel) -> None:
    """Nine blades as long as a car, a ring, a hub, seven struts behind it. One strong lamp stands behind all of it."""
    x, _, z, r = FAN
    blade = painted("blade", (0.34, 0.38, 0.43), (0.22, 0.42), "acg_corrugatedsteel005") if False else plain("blade", (0.10, 0.115, 0.13), 0.33, 0.85)
    rows, faces = [], []
    for k in range(9):
        a, first = math.tau * k / 9, len(rows)
        for i, u in enumerate(np.linspace(0.20, 0.985, 12)):
            pitch, wide = math.radians(64 - 42 * u), (30 + 26 * math.sin(math.pi * min(1, u * 1.05)) ** 0.8)
            for v in np.linspace(-0.5, 0.5, 6):
                away = v * wide
                bow = 3.2 * (1 - 4 * v * v)
                tx, side = away * math.cos(pitch) + bow, away * math.sin(pitch)
                t = a + side / (r * u) + 0.16 * u * u
                for thick in (-0.9, 0.9):
                    rows.append((x + tx + thick * (1 - abs(2 * v) ** 3) * 1.4, r * u * math.sin(t), z + r * u * math.cos(t)))
        for i in range(11):
            for j in range(5):
                q = first + (i * 6 + j) * 2
                faces += [(q, q + 2, q + 14, q + 12), (q + 1, q + 13, q + 15, q + 3)]
    o = take.mesh("fan", rows, faces, blade)
    n, first = 48, len(rows)
    hub, caps = [], []
    for xx, rr in ((-46, 1), (-44, 12), (-36, 21), (-22, 28), (0, 31), (30, 31)):
        hub += [(x + xx, rr * math.cos(math.tau * i / n), z + rr * math.sin(math.tau * i / n)) for i in range(n)]
    for j in range(5):
        caps += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
    nose = take.mesh("hub", hub, caps, dark)
    nose.data.shade_smooth()
    o.data.shade_smooth()
    ring, caps, n = [], [], 96
    for xx, rr in ((-60, 1.16), (-50, 1.03), (40, 1.005), (60, 1.005), (60, 1.3)):
        ring += [(x + xx, r * rr * math.cos(math.tau * i / n), z + r * rr * math.sin(math.tau * i / n)) for i in range(n)]
    for j in range(4):
        caps += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
    take.mesh("ring", ring, caps, steel).data.shade_smooth()
    hole, caps = [], []  # the wall that the ring sits in
    for i in range(n):
        a = math.tau * i / n
        c, q = math.cos(a), math.sin(a)
        far = min(WIDE / max(1e-6, abs(c)), (HIGH - z if q > 0 else z) / max(1e-6, abs(q)))
        hole += [(x - 58, r * 1.15 * c, z + r * 1.15 * q), (x - 58, max(far, r * 1.15) * c, z + max(far, r * 1.15) * q)]
    caps = [(2 * i, 2 * i + 1, (2 * i + 3) % (2 * n), (2 * i + 2) % (2 * n)) for i in range(n)]
    take.mesh("fan wall", hole, caps, dark)
    for k in range(7):
        a = math.tau * k / 7 + 0.2
        take.tube((x + 44, 24 * math.sin(a), z + 24 * math.cos(a)), (x + 50, r * math.sin(a), z + r * math.cos(a)), 3.0, dark)


def light(shot: str, f: float) -> None:
    """One idea: the light is behind the fan, and the blades cut it. The rest is thin lamps in the ribs, for the gold to mirror."""
    on = 0.06 + 0.94 * smooth(f, 2, 46) if shot == "tunnel" else 0.06 if shot == "built" else 1.0
    x, _, z, r = FAN
    hits = (16, 33, 49, 66, 82)
    take.box((x + 128, -r, z - r), (x + 130, r, z + r), glowing("behind the fan", (1.0, 0.70, 0.40), 1.1 * on, x))
    back = lamp((x + 100, 0, z + 20), (40, 0, 20), (230, 230), 30.0 * on, (1.0, 0.74, 0.46))
    back.data.spread = math.radians(70)
    for k in range(int((LAST - FIRST) / 84) + 1):
        xx = FIRST + k * 84
        for side in (-1, 1):
            if (k + (side > 0)) % 2 == 0:
                # each hit wakes the next lamps, from the fan to the front: the hall comes on with the car
                n = min(4, max(0, int((LAST - xx) / 250)))
                lit = 1.0 if shot != "built" else 0.05 if f < hits[n] else 0.62 + 0.9 * math.exp(-(f - hits[n]) / 3)
                if shot == "tunnel":
                    lit *= 1 - 0.80 * smooth(f, 40, 90) * (0.5 - 0.5 * math.cos(math.tau * (xx - chase(f)) / 504)) ** 1.5
                hue = (1.0, 0.66, 0.36) if k % 4 == 0 else (1, 1, 1)
                take.box((xx - 1.6, side * (WIDE - 16.5), 26), (xx + 1.6, side * (WIDE - 15.2), 190), plain("tube", hue, 0.3, glow=5.7 * lit))
    if shot == "built":  # light for the metal comes with the hits too
        on = 0.35 + 0.13 * sum(f >= h for h in hits)
        lamp((-60, -240, 120), (54, 0, 26), (300, 60), 2.6 * on, (1.0, 0.84, 0.62), only=True, hard=1)
        lamp((190, 200, 130), (54, 0, 30), (240, 30), 5.0 * on, (0.62, 0.78, 1.0), only=True)
        for h in hits:
            if 0 <= f - h < 9:
                lamp((54, -60, 120), (54, 0, 10), (60, 60), 26 * math.exp(-(f - h) / 1.8), (1.0, 0.72, 0.42))
    for y in (-96, 96):
        o = lamp((40, y, HIGH - 16), (40, y * 0.2, 0), (560, 7), 6.5 * on, (0.78, 0.88, 1.0))
        o.visible_camera = False
    lamp((-130, -210, 60), (40, 0, 24), (160, 90), 1.3 * on, (0.66, 0.80, 1.0), only=True, hard=1)
    lamp((60, -250, 130), (60, 0, 24), (300, 40), 2.4 * on, (1.0, 0.90, 0.76), only=True, hard=1)
    if (Path(sys.argv[1]).resolve().parent / "hall.blend").exists():
        for x in (-500, -150, 200, 520):  # evening through the glass of the roof
            o = lamp((x, 40, 540), (x + 60, -60, 0), (240, 260), 6.5 * (0.35 + 0.65 * on), (0.62, 0.78, 1.0))
            o.data.spread = math.radians(75)
            o.visible_camera = o.visible_glossy = False
        for k in range(8):
            for side in (-1, 1):  # a small lamp at the foot of each pillar
                lamp((FIRST + 110 + 180 * k, side * (WIDE - 24), 6), (FIRST + 120 + 180 * k, side * (WIDE + 20), 210), (30, 10), 44.0 * on, (1.0, 0.62, 0.34)).visible_camera = False
    if shot == "tunnel" and f > FIRES:  # the engine bites: fire on the steel, on the floor, in its own gold
        fire(f - FIRES)
        hot = smooth(f, FIRES + 4, FIRES + 22) * (0.75 + 0.25 * float(wave(np.array([f * 0.55]), 9)[0]))
        for side in (-1, 1):
            lamp((210, side * 30, 40), (-60, side * WIDE, 70), (40, 40), 1500 * hot, (1.0, 0.42, 0.14))
        lamp((200, 0, 60), (300, 0, 0), (60, 60), 120 * hot, (1.0, 0.50, 0.18))
    if shot == "rage":
        fire(f)
        lamp((40, -210, 90), (50, 0, 20), (260, 120), 2.2, (1.0, 0.86, 0.68))
    sun = Vector((1, 0, 0.16)).normalized()  # for the smoke: its light comes from the fan
    take.BESIDE["sun"] = np.array(sun)


def chase(f: float) -> float:
    """How far the pulse of the lamps has run, in mm."""
    t = np.arange(-4, 480, 0.25)
    return float(np.interp(f, t, np.cumsum([(8 + 30 * wind("tunnel", x) ** 1.5) * 0.25 for x in t])))


def fire(f: float) -> None:
    """What comes out of its back when it is held and wants to go."""
    hot = smooth(f, 4, 22) * (0.8 + 0.2 * math.sin(f * 2.1) * math.cos(f * 0.9))
    rows = []
    pick = np.random.default_rng(int(f * 4) + 5)
    for _ in range(90):
        a, q = pick.uniform(0, math.tau), pick.uniform(0, 5.2)
        long = pick.uniform(14, 62) * hot * (1 - 0.1 * q)
        x = 153 + np.linspace(0, 1, 24) * long
        u = np.linspace(0, 1, 24)
        spread = q * (1 + 0.6 * u)
        wob = pick.normal(0, 0.7, 2)
        rows.append(np.stack([x, spread * math.cos(a) + wob[0] * u * u * 4, 31.2 + spread * math.sin(a) + (wob[1] * 4 + 2.5) * u * u], -1))
    u = np.linspace(0, 1, 24)

    def colour(p):
        ramp = p.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements.new(0.35)
        for e, (v, c) in zip(ramp.color_ramp.elements, ((0, (0.35, 0.55, 1.0)), (0.3, (1.0, 0.62, 0.24)), (1, (1.0, 0.18, 0.03))), strict=True):
            e.position, e.color = v, (*c, 1)
        p.feed(ramp.inputs[0], p.node("Attribute", attribute_name="fast").outputs["Fac"])
        return ramp.outputs[0]

    strands("fire", np.array(rows), 0.75 * np.sin(np.pi * np.clip(u * 0.9 + 0.1, 0, 1)), thread("fire", colour, 16.0), much=0.34 * (1 - u) ** 1.2, fast=u)
    lamp((176, 0, 32), (220, 0, 0), (14, 14), 26 * hot, (1.0, 0.52, 0.20))


RIDES: list = []


def build(shot: str, f: float) -> None:
    RIDES.clear()
    if shot == "rage":  # we have just looked through his eyes: so there he sits
        import lap

        RIDES.extend(lap.seated("helmet", lap.HEAD))
    bpy.context.scene.cycles.transparent_max_bounces = 48
    if shot == "tunnel":
        write_pressure()
        wear(shot, f)
        heart(shot, f)
    hall(shot, f)
    light(shot, f)
    if shot != "built":
        blow(shot, f)
    else:
        import parts

        parts.sparks(f)
    shoot.world(0.012)


if __name__ == "__main__":
    old = lambda do: lambda shot, f: do(shot, f * HASTE if shot == "tunnel" else f)  # noqa: E731
    take.run(old(build), old(eye), old(moves), lambda shot: 0.5 if shot == "tunnel" else 0.62, lambda shot: 0.0003)
