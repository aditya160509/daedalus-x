"""The pit building and its kind, for a lens that comes near: bays of six metres in real shapes, not a pattern on a box.

Below a roller door deep in its frame, over it a balcony with a glass rail, then rooms that one looks into, one of five with
light, and a roof that stands out over all of it. Photographed concrete and steel (ambientCG, Poly Haven, CC0), stained
by our own rain. A bay is built six times with other insides and laid along the outline that the map gives.
"""

import math

import bpy
import metal
import numpy as np
import tarmac
from mathutils import Matrix, Vector

BAY = 6.0
STOREY = 3.6


def photo(name: str, surface: str, metres: float, tint=(1, 1, 1), rough=(0.45, 0.85), stained=0.6, metallic=0.0):
    """A photographed surface, laid from three sides, with the run-off of years on it."""
    p = metal.Paint(name)
    place = p.node("TexCoord").outputs["Object"]
    scaled = p.node("VectorMath", place, operation="SCALE")
    scaled.inputs["Scale"].default_value = 1 / metres
    folder = tarmac.LIBRARY[0] / "surfaces" / "pbr" / surface

    def image(kind, data=True):
        n = p.node("TexImage")
        n.image = bpy.data.images.load(str(folder / f"{kind}.jpg"), check_existing=True)
        if data:
            n.image.colorspace_settings.name = "Non-Color"
        n.projection, n.projection_blend = "BOX", 0.25
        p.feed(n.inputs["Vector"], scaled.outputs[0])
        return n.outputs["Color"]

    if (folder / "color.jpg").exists():
        colour = p.mix(1.0, image("color", False), tint, "MULTIPLY")
        grain = image("rough")
        high = image("disp")
    else:
        colour, grain, high = tint, p.noise(0.2), p.noise(0.1)
    world = p.node("NewGeometry").outputs["Position"]
    x, y, z = p.node("SeparateXYZ", world).outputs
    run = p.node("TexNoise", p.node("CombineXYZ", x, y, p.math("MULTIPLY", z, 0.10)).outputs[0])
    run.inputs["Scale"].default_value, run.inputs["Detail"].default_value = 2.2, 6.0
    dirt = p.math("MULTIPLY", p.between(run.outputs[0], 0.48, 0.72, 0, 1), stained)
    colour = p.mix(dirt, colour, p.mix(1.0, colour, (0.34, 0.33, 0.31), "MULTIPLY"))
    return p.finish(Base_Color=colour, Roughness=p.between(grain, 0.1, 0.9, *rough), Metallic=metallic, Normal=p.relief(high, 0.012, 0.6))


def pane(name: str, tint=(0.75, 0.82, 0.84)):
    """Glass that mirrors the evening and lets one look in; shadows do not stop at it."""
    p = metal.Paint(name)
    tree = p.mat.node_tree
    out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    clear, mirror, both = (tree.nodes.new(k) for k in ("ShaderNodeBsdfTransparent", "ShaderNodeBsdfGlossy", "ShaderNodeMixShader"))
    clear.inputs[0].default_value = (*tint, 1)
    mirror.inputs["Roughness"].default_value = 0.02
    wave = p.node("TexNoise", p.node("TexCoord").outputs["Object"])
    wave.inputs["Scale"].default_value = 0.35  # no large pane is quite flat
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.12, 0.01
    p.feed(bump.inputs["Height"], wave.outputs[0])
    tree.links.new(bump.outputs[0], mirror.inputs["Normal"])
    fresnel = tree.nodes.new("ShaderNodeFresnel")
    fresnel.inputs[0].default_value = 1.9  # two faces, and a coat
    for socket, value in zip(both.inputs, (fresnel.outputs[0], clear.outputs[0], mirror.outputs[0]), strict=True):
        tree.links.new(value, socket)
    tree.links.new(both.outputs[0], out.inputs["Surface"])
    return p.mat


def light(name: str, colour, strong: float):
    p = metal.Paint(name)
    return p.finish(Base_Color=(0, 0, 0), Emission_Color=colour, Emission_Strength=strong)


class Shape:
    def __init__(self) -> None:
        self.rows, self.faces, self.kinds = [], [], []

    def box(self, a, b, kind: int) -> None:
        (x0, y0, z0), (x1, y1, z1) = a, b
        first = len(self.rows)
        self.rows += [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        self.faces += [tuple(first + q for q in f) for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
        self.kinds += [kind] * 6

    def mesh(self, name: str, looks) -> bpy.types.Mesh:
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.rows, [], self.faces)
        for look in looks:
            data.materials.append(look)
        data.polygons.foreach_set("material_index", self.kinds)
        data.update()
        return data


CONCRETE, STEEL, SHUTTER, GLASS, ROOM, WARM, COLD, WOOD = range(8)


def looks() -> list:
    return [
        photo("pit concrete", "concrete_wall_006", 2.4, (0.50, 0.51, 0.53)),
        photo("pit steel", "acg_corrugatedsteel005", 3.0, (0.10, 0.11, 0.125), (0.3, 0.6), 0.3),
        photo("pit shutter", "acg_corrugatedsteel005", 1.1, (0.42, 0.44, 0.47), (0.3, 0.55), 0.8),
        pane("pit glass"),
        metal.Paint("pit room").finish(Base_Color=(0.16, 0.145, 0.13), Roughness=0.8),
        light("pit warm", (1.0, 0.62, 0.30), 26.0),
        light("pit cold", (0.80, 0.90, 1.0), 20.0),
        metal.Paint("pit furniture").finish(Base_Color=(0.05, 0.035, 0.022), Roughness=0.5),
    ]


def bay(kind: int, storeys: int, stuff: list) -> bpy.types.Mesh:
    """One bay: x along the front, the front at y = 0, out of the house is -y."""
    pick = np.random.default_rng((26, kind, storeys))
    s, w, top = Shape(), BAY, storeys * STOREY
    # below: a roller door, half a metre deep in its frame
    s.box((0, 0, -0.6), (0.45, 1.0, STOREY - 0.5), CONCRETE)
    s.box((w - 0.45, 0, -0.6), (w, 1.0, STOREY - 0.5), CONCRETE)
    s.box((0, 0, STOREY - 0.75), (w, 1.0, STOREY - 0.25), CONCRETE)
    open_ = (0.0, 0.0, 0.0, 0.35, 1.0, 0.0)[kind % 6]
    low = (STOREY - 0.8) * open_
    rib = 0.11
    for k in range(int((STOREY - 0.75 - low) / rib)):
        z = low + k * rib
        s.box((0.45, 0.55 + (0.02 if k % 2 else 0.0), z), (w - 0.45, 0.60 + (0.02 if k % 2 else 0), z + rib), SHUTTER)
    for x in (0.45, w - 0.53):
        s.box((x, 0.48, -0.1), (x + 0.08, 0.66, STOREY - 0.75), STEEL)
    s.box((0.45, 0.35, STOREY - 1.05), (w - 0.45, 0.75, STOREY - 0.75), STEEL)
    if open_:
        s.box((0.4, 6.0, -0.1), (w - 0.4, 6.1, STOREY), ROOM)
        s.box((0.4, 0.7, STOREY - 0.72), (w - 0.4, 6.0, STOREY - 0.6), ROOM)
        for x in (0.35, w - 0.45):
            s.box((x, 0.7, -0.1), (x + 0.1, 6.0, STOREY - 0.6), ROOM)
        s.box((1.2, 1.5, STOREY - 0.80), (1.35, 5.5, STOREY - 0.73), COLD)
        s.box((4.6, 1.5, STOREY - 0.80), (4.75, 5.5, STOREY - 0.73), COLD)
        for x in (0.8, 1.9, 3.8):
            s.box((x, 5.0, 0), (x + 0.9, 5.7, pick.uniform(0.8, 1.9)), SHUTTER)
    s.box((w / 2 - 0.35, -0.16, STOREY - 0.62), (w / 2 + 0.35, 0.02, STOREY - 0.50), STEEL)
    s.box((w / 2 - 0.30, -0.14, STOREY - 0.645), (w / 2 + 0.30, -0.01, STOREY - 0.62), WARM if kind % 3 else STEEL)
    for floor in range(1, storeys):
        z = floor * STOREY
        balcony = floor == 1
        back = 1.5 if balcony else 0.35
        s.box((0, -1.5 if balcony else -0.15, z - 0.25), (w, 6.5, z), CONCRETE)
        if balcony:
            s.box((0.03, -1.44, z + 0.08), (w - 0.03, -1.42, z + 1.02), GLASS)
            s.box((0, -1.47, z + 1.02), (w, -1.39, z + 1.07), STEEL)
            for x in (0.0, w / 2):
                s.box((x, -1.46, z), (x + 0.05, -1.40, z + 1.03), STEEL)
            for x in (1.0, 4.2):
                if pick.random() < 0.5:
                    s.box((x, -0.6, z), (x + 0.7, 0.1, z + 0.45), WOOD)
                    s.box((x, 0.0, z), (x + 0.7, 0.08, z + 0.95), WOOD)
        # the glass stands back; each pane in a frame
        s.box((0, back, z), (w, back + 0.12, z + 0.16), STEEL)
        s.box((0, back, z + STOREY - 0.62), (w, back + 0.14, z + STOREY - 0.25), STEEL)
        for k in range(5):
            x = min(w - 0.07, k * w / 4)
            s.box((x, back - 0.05, z), (x + 0.07, back + 0.14, z + STOREY - 0.25), STEEL)
        s.box((0, back + 0.06, z + 0.16), (w, back + 0.07, z + STOREY - 0.62), GLASS)
        s.box((0, 6.2, z), (w, 6.3, z + STOREY - 0.25), ROOM)
        s.box((0, back + 0.2, z + STOREY - 0.36), (w, 6.3, z + STOREY - 0.26), ROOM)
        if kind % 2:
            s.box((0, back + 0.2, z), (0.1, 6.3, z + STOREY - 0.3), ROOM)
        for k in range(4):
            if pick.random() < 0.55:
                x, d = 0.4 + 1.4 * k, pick.uniform(back + 1.0, 4.8)
                s.box((x, d, z), (x + 1.1, d + 0.7, z + 0.75), WOOD)
                if pick.random() < 0.5:
                    s.box((x + 0.2, d + 0.3, z + 0.8), (x + 0.85, d + 0.34, z + 1.25), WOOD)
        for k in range(2):  # blinds, each as somebody left it
            if pick.random() < 0.45:
                x, long = k * w / 2 + 0.1, pick.uniform(0.4, 2.2)
                s.box((x, back + 0.2, z + STOREY - 0.62 - long), (x + w / 2 - 0.2, back + 0.22, z + STOREY - 0.62), SHUTTER)
        on = (kind * 7 + floor * 3) % 5
        if on in (0, 3):
            for x in (1.4, 4.4):
                s.box((x, 2.2, z + STOREY - 0.42), (x + 0.9, 2.5, z + STOREY - 0.37), WARM if on else COLD)
                s.box((x, 4.4, z + STOREY - 0.42), (x + 0.9, 4.7, z + STOREY - 0.37), WARM if on else COLD)
    s.box((0, -2.3, top - 0.12), (w, 7.5, top + 0.06), STEEL)
    s.box((0, -2.36, top - 0.20), (w, -2.28, top + 0.12), CONCRETE)
    s.box((w / 2, -2.1, top - 0.34), (w / 2 + 0.14, 0.6, top - 0.12), STEEL)
    if kind % 3 == 0:  # the rain of the roof
        s.box((0.16, -0.12, -0.2), (0.28, 0.0, STOREY - 0.3), STEEL)
    if kind % 2 == 0:
        x = pick.uniform(1, 3)
        s.box((x, 3.0, top), (x + 1.6, 4.4, top + 1.1), SHUTTER)
    data = s.mesh(f"bay {kind}", stuff)
    return data


_KEPT: dict = {}


def building(spot, p: np.ndarray, base: float, tall: float) -> bool:
    """Lays bays along every side of an outline (turning to the left) that is long enough. Gives whether it did."""
    storeys = max(2, min(4, round(tall / STOREY)))
    if "looks" not in _KEPT or _KEPT["looks"][0].name not in bpy.data.materials:
        _KEPT.clear()
        _KEPT["looks"] = looks()
    done = False
    for n, (a, b) in enumerate(zip(p, np.roll(p, -1, axis=0), strict=True)):
        long = float(np.hypot(*(b - a)))
        if long < 5:
            continue
        way = (b - a) / long
        count = max(1, round(long / BAY))
        for k in range(count):
            kind = int((k * 5 + n * 3 + int(abs(a[0]))) % 6)
            if (kind, storeys) not in _KEPT:
                _KEPT[kind, storeys] = bay(kind, storeys, _KEPT["looks"])
            at = a + way * long * k / count
            # along the wall, into the house, up: the outline turns left, so the inside is to the left of it
            turn = Matrix(((way[0], -way[1], 0), (way[1], way[0], 0), (0, 0, 1))).to_4x4()
            o = bpy.data.objects.new("bay", _KEPT[kind, storeys])
            o.matrix_world = Matrix.Translation(Vector(spot.local((*at, base)))) @ turn @ Matrix.Diagonal((long / count / BAY, 1, 1, 1))
            bpy.context.scene.collection.objects.link(o)
            spot.hang(o)
            done = True
    return done
