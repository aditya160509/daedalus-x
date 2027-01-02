"""The entrance in liquid gold: a second version of `entry.py`, shot by shot with the same lens, the same length and the same light,
so that one can take the place of the other.

The car stands there matte black. From above, where the feather wrote, one drop too much falls and becomes a thread of molten gold. It
runs over the car in fingers with a thick hot rim; where it has passed, there stand GARUDA, the wheel in a lake of gold, the 27, and a
river towards the shutter. On the song's great beat a ring runs out from the star of the crest and everything is hard at once.

No fluid is calculated. Gold that has run over a smooth body is that body with a rim, a few slow waves and heat where it is fresh; all of
this is known at each point from how long ago the front came by. So a picture depends on its own number alone.
"""

import math
import os
import sys

import bpy
import entry
import kit
import metal
import numpy as np
import take
from kit import SCALE
from mathutils import Vector
from take import lamp, smooth

for _name in [n for n in take.LONG if n.startswith("m_")]:
    entry.MOVES[_name] = entry.MOVES["n_" + _name[2:]]
POURS = (112.0, 0.0, 44.5)  # where the thread meets the car, mm behind the front axle
CAST = os.environ.get("CAST", "1") == "1"  # there is no car: the gold makes it out of nothing. Else it runs over a black one
STAR = (87.0, -14.0, 27.0)
HIT = 15  # in `m_line`: the picture on which it meets the car


def old(shot: str) -> str:
    return "n_" + shot[2:]


def front(shot: str, f: float) -> tuple:
    """How far the gold has come, on the car and on the floor, in mm of its way."""
    if shot == "m_line":
        return -10 + 128 * smooth(f, HIT - 9, 56), -99
    if shot == "m_name":
        return -12 + 150 * smooth(f, -6, 44), -99
    if shot == "m_wheel":
        return 20 + 190 * smooth(f, -4, 66), 8 + 150 * smooth(f, 6, 96)
    if shot == "m_number":
        return -14 + 150 * smooth(f, -4, 40), -99
    if shot == "m_door":
        return 999, 95 + 230 * smooth(f, -10, 92)
    return 999, 220


def wrapped(look) -> metal.Paint:
    p = metal.Paint.__new__(metal.Paint)
    p.mat, p.nodes = look, look.node_tree.nodes
    return p


def melt(look, shot: str, f: float, floor=False, cools=False) -> None:
    """`cools`: a part that is not of gold in the end (rubber, steel): it is cast too and turns into itself when it is cold."""
    tree = look.node_tree
    out = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if not out or not out.inputs["Surface"].links:
        return
    p = wrapped(look)
    M = p.math
    was = out.inputs["Surface"].links[0].from_socket
    place = p.node("VectorMath", p.nodes.new("ShaderNodeNewGeometry").outputs["Position"], operation="SCALE")
    place.inputs["Scale"].default_value = 1 / SCALE
    place = place.outputs[0]
    x, y, z = p.node("SeparateXYZ", place).outputs
    far = lambda q: p.node("VectorMath", place, q, operation="DISTANCE").outputs["Value"]  # noqa: E731
    car_, ground = front(shot, f)
    if floor:
        came, way, across = ground, far((34.0, 0.0, 0.0)), M("MULTIPLY", M("ARCTAN2", y, M("SUBTRACT", x, 34.0)), 60.0)
    elif shot == "m_line":
        came, way, across = car_, far(POURS), M("MULTIPLY", M("ARCTAN2", y, M("SUBTRACT", x, POURS[0])), 26.0)
    else:  # from the tail to the nose, and what is lower comes later
        tail = {"m_name": 150.0, "m_number": 158.0, "m_wheel": 130.0}.get(shot, 150.0)
        came, way, across = car_, M("ADD", M("SUBTRACT", tail, x), M("MULTIPLY", M("SUBTRACT", 46.0, z), 0.62)), M("ADD", y, M("MULTIPLY", z, 1.0))

    def wave(a, b, c, seed, detail=2.0):
        if floor:  # a lake runs where it is low, not along a ray
            n = p.node("TexNoise", p.node("CombineXYZ", M("ADD", M("MULTIPLY", x, b * 0.45), seed), M("MULTIPLY", y, b * 0.45), c + seed * 0.1).outputs[0])
        else:
            n = p.node("TexNoise", p.node("CombineXYZ", M("ADD", M("MULTIPLY", way, a), seed), M("MULTIPLY", across, b), c).outputs[0])
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 1.0, detail
        return M("SUBTRACT", n.outputs[0], 0.5)

    fingers = M("ADD", M("MULTIPLY", wave(0.010, 0.115, 0.0, 3.1), 62.0 if floor else 78.0), M("MULTIPLY", wave(0.045, 0.34, 0.0, 9.4, 3.0), 9.0 if floor else 15.0))
    since = M("SUBTRACT", M("ADD", came, fingers), way)  # mm behind the front
    here = M("MAXIMUM", since, 0.0)
    bell = lambda at, wide: M("EXPONENT", M("MULTIPLY", M("POWER", M("ABSOLUTE", M("DIVIDE", M("SUBTRACT", since, at), wide)), 2.0), -1.0))  # noqa: E731
    fades = lambda wide: M("EXPONENT", M("MULTIPLY", here, -1.0 / wide))  # noqa: E731
    thick = M("ADD", M("SUBTRACT", 1.0, fades(1.7)), M("MULTIPLY", bell(2.2, 1.9), 0.55))
    calm = 1.0 if shot != "m_crest" else 1.0 - 0.45 * smooth(f, 0, entry.DROP)
    swell = M("ADD", M("MULTIPLY", wave(0.055, 0.060, f * 0.030, -f * 0.050, 1.0), 2.6), M("MULTIPLY", wave(0.16, 0.15, f * 0.05, -f * 0.12, 1.0), 0.75))
    height = M("ADD", M("MULTIPLY", thick, 1.15), M("MULTIPLY", swell, M("MULTIPLY", M("ADD", 0.34, M("MULTIPLY", fades(55.0), 0.9)), calm)))
    bump = p.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 1.0, SCALE
    p.feed(bump.inputs["Height"], height)
    body = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if body and body.inputs["Normal"].links and not floor:
        p.feed(bump.inputs["Normal"], body.inputs["Normal"].links[0].from_socket)  # it lies in the letters, too
    heat = M("ADD", M("MULTIPLY", fades(7.0), 1.0), M("MULTIPLY", M("MULTIPLY", fades(190.0 if floor else 60.0), p.between(wave(0.05, 0.05, f * 0.03, 5.0 - f * 0.06), 0.02, 0.16, 0, 1)), 0.26 if floor else 0.13))
    sunk = p.node("Attribute", attribute_name="sunk").outputs["Fac"] if not floor else 0.0
    heat = M("ADD", heat, M("MULTIPLY", M("MULTIPLY", sunk, fades(38.0)), 0.75))  # in the depth of a cut it is thick and stays hot
    if shot == "m_crest":  # the lines of the crest glow until they set
        heat = M("ADD", heat, M("MULTIPLY", sunk, 0.34 + 0.12 * math.sin(f * 0.5)))

    def shader(colour, rough, metallic, normal=None, glow=None):
        b = p.nodes.new("ShaderNodeBsdfPrincipled")
        b.inputs["Base Color"].default_value = (*colour, 1)
        b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metallic, rough
        if normal is not None:
            p.feed(b.inputs["Normal"], normal)
        if glow is not None:
            p.feed(b.inputs["Emission Color"], p.mix(M("MINIMUM", glow, 1.0), (1.0, 0.16, 0.008), (1.0, 0.50, 0.10)))
            p.feed(b.inputs["Emission Strength"], M("MULTIPLY", M("POWER", glow, 1.4), 4.5 if floor else 1.5 if CAST and shot == "m_line" else 2.7 if CAST and shot not in ("m_door", "m_crest") else 6.0))
        return b.outputs[0]

    def mixed(share, a, b):
        m = p.nodes.new("ShaderNodeMixShader")
        p.feed(m.inputs[0], share)
        tree.links.new(a, m.inputs[1])
        tree.links.new(b, m.inputs[2])
        return m.outputs[0]

    liquid = shader((1.0, 0.63, 0.215), 0.055, 1.0, bump.outputs[0], heat)
    skin = shader((1.0, 0.60, 0.19), 0.46, 1.0, bump.outputs[0], heat)  # where it meets the air it has a skin: this takes the soft light a mirror would not
    liquid = mixed(0.28 if floor else 0.14 if shot == "m_crest" else 0.36, liquid, skin)
    bare = was if floor else p.nodes.new("ShaderNodeBsdfTransparent").outputs[0] if CAST else shader((0.0055, 0.0055, 0.006), 0.36, 0.0)
    if cools:
        liquid = mixed(p.between(M("ADD", since, M("MULTIPLY", wave(0.03, 0.08, 2.0, 7.0), 22.0)), 30.0, 62.0, 0, 1), liquid, was)
    now = mixed(p.between(since, 0.0, 0.35, 0, 1), bare, liquid)
    if shot == "m_crest" and not floor and f >= entry.DROP - 0.5:  # it sets: a ring from the star
        ring = 2.0 + 15.0 * (f - entry.DROP + 0.5) ** 1.15
        gone = M("SUBTRACT", ring, M("ADD", far(STAR), M("MULTIPLY", wave(0.05, 0.05, 1.0, 2.0), 7.0)))
        edge = M("EXPONENT", M("MULTIPLY", M("POWER", M("ABSOLUTE", M("DIVIDE", gone, 3.4)), 2.0), -1.0))
        flash = shader((1.0, 0.75, 0.35), 0.1, 1.0, None, M("MULTIPLY", edge, 1.15 * math.exp(-(f - entry.DROP) / 9)))
        now = mixed(p.between(gone, -1.0, 2.5, 0, 1), now, was)
        now = mixed(M("MULTIPLY", edge, 0.85), now, flash)
    tree.links.new(now, out.inputs["Surface"])


def thread(f: float) -> None:
    """What falls from above: one thread, thin and never quite round, with its first drop in front."""
    if f < HIT - 7:
        return
    top, low = 190.0, max(POURS[2], POURS[2] + 150 * (1 - ((f - HIT + 7) / 7) ** 2) if f < HIT else 0.0)
    zs, n = np.linspace(low, top, 150), 20
    rows, faces = [], []
    for z in zs:
        t = f / 24 - (top - z) / 900
        r = 0.95 * (1 + 0.20 * math.sin(z / 5.0 + 31 * t) + 0.12 * math.sin(z / 2.1 - 47 * t)) * (1 + 1.5 * math.exp(-(z - low) / 2.6)) * (0.75 + 0.5 * (z / top))
        cx, cy = POURS[0] + 0.5 * math.sin(z / 24 + 5 * t), POURS[1] + 0.5 * math.cos(z / 29 + 4 * t)
        rows += [(cx + r * math.cos(a), cy + r * math.sin(a), z) for a in np.linspace(0, math.tau, n, endpoint=False)]
    for j in range(len(zs) - 1):
        faces += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
    faces.append(tuple(range(n)))
    p = metal.Paint("thread of gold")
    look = p.finish(Base_Color=(1.0, 0.63, 0.215), Metallic=1.0, Roughness=0.06, Emission_Color=(1.0, 0.36, 0.05), Emission_Strength=5.5)
    o = take.mesh("thread of gold", rows, faces, look)
    o.data.shade_smooth()


def build(shot: str, f: float) -> None:
    entry.build(old(shot), f)
    gold = [m for m in bpy.data.materials if m.name.startswith("gold-")]
    for look in gold:
        melt(look, shot, f)
    if CAST and shot not in ("m_door", "m_crest"):
        rest = {slot.material for o in kit.group("car").objects for slot in o.material_slots if slot.material} - set(gold)
        for look in rest:
            melt(look, shot, f, cools=True)
    if front(shot, f)[1] > 0:
        for slot in bpy.data.objects["floor"].material_slots:
            melt(slot.material, shot, f, floor=True)
    if shot == "m_line":
        thread(f)
        on = smooth(f, HIT - 4, HIT + 10)
        lamp((POURS[0], -14, 92), (POURS[0], 0, 40), (10, 60), 16 * on * (0.9 + 0.1 * kit.sway(f / 5, 3)), (1.0, 0.50, 0.16))
        lamp((POURS[0] + 120, -40, 70), (POURS[0], 0, 40), (60, 20), 5 * on, (1.0, 0.56, 0.22), only=True)
    # Liquid gold is a mirror: without something to show it is black. One wide warm sheet, far and dim, that only it sees, and that wanders
    if shot in ("m_name", "m_number", "m_crest", "m_wheel"):
        x, side = (118 - 0.5 * f, -1) if shot != "m_number" else (112, 1)
        lamp((x, side * 210, 120 if shot != "m_number" else 190), (x, 0, 34), (300, 110), 1.15 * smooth(f, 2, 16), (1.0, 0.62, 0.28), only=True, hard=0)
        lamp((x - 120, -150, 24), (x, 0, 26), (36, 150), 1.5 * smooth(f, 6, 24), (1.0, 0.70, 0.40), only=True, hard=0)
    if shot == "m_wheel":  # the lake lights the rubber from below
        lamp((-30, -74, 3), (0, -33, 12), (80, 20), 7.0 * smooth(f, 22, 60), (1.0, 0.56, 0.20))
    if shot == "m_door":
        lamp((150, 0, 4), (120, 0, 40), (90, 80), 2.2, (1.0, 0.52, 0.18))
        lamp((60, 0, 175), (150, 0, 0), (420, 300), 0.55 + 0.5 * smooth(f, 20, 70), (1.0, 0.60, 0.26), only=True, hard=0)  # what the lake mirrors


def moves(shot: str, f: float) -> dict:
    return entry.moves(old(shot), f)


if __name__ == "__main__":
    take.run(build, entry.eye, moves, lambda shot: 0.5, lambda shot: 0.0004)
