"""What things are made of. Every metal has a stain, a brushed line and marks of use.

All patterns are read from the place in space, so a polishing line runs on across a part line.
"""

import math

import bpy

# Paint that belongs to a thing and travels with it. The gears of `machine.py` stay in the room.
OWN = {"gold", "tyre", "shell", "steel", "turned"}
# From near the walls of a cut are bright. From far, in broad light, they must be old gold, or nobody can read them.
FAR = [False]
WET = [0.0]  # how much water stands on the car in small beads


class Paint:
    """A material written as a few sentences instead of a web of nodes."""

    def __init__(self, name: str) -> None:
        self.mat = bpy.data.materials.new(name)
        self.nodes = self.mat.node_tree.nodes
        self.body = self.nodes["Principled BSDF"]
        room, thing = (self.nodes.new("ShaderNode" + n) for n in ("NewGeometry", "TexCoord"))
        own = name.split("-")[0] in OWN
        self.place = thing.outputs["Object"] if own else room.outputs["Position"]
        self.facing = thing.outputs["Normal"] if own else room.outputs["Normal"]

    def node(self, kind: str, *inputs, **settings):
        n = self.nodes.new("ShaderNode" + kind)
        for key, value in settings.items():
            setattr(n, key, value)
        for i, value in enumerate(inputs):
            if value is not None:
                self.feed(n.inputs[i], value)
        return n

    def feed(self, socket, value) -> None:
        if hasattr(value, "node"):
            self.mat.node_tree.links.new(value, socket)
        elif socket.type == "RGBA" and not isinstance(value, tuple):
            socket.default_value = (value, value, value, 1)
        elif isinstance(value, tuple) and len(value) == 3 and socket.type == "RGBA":
            socket.default_value = (*value, 1)
        else:
            socket.default_value = value

    def math(self, op: str, a, b=0.0):
        return self.node("Math", a, b, operation=op).outputs[0]

    def noise(self, size: float, stretch=(1, 1, 1), detail=3.0, warp=0.0, rough=0.6):
        """Noise whose features are about `size` metres across, longer where `stretch` is small."""
        at = self.node("VectorMath", self.place, stretch, operation="MULTIPLY").outputs[0]
        n = self.node("TexNoise")
        self.feed(n.inputs["Vector"], at)
        for key, value in {
            "Scale": 1 / size,
            "Detail": detail,
            "Distortion": warp,
            "Roughness": rough,
        }.items():
            n.inputs[key].default_value = value
        return n.outputs[0]

    def between(self, x, low: float, high: float, a: float, b: float):
        return self.node("MapRange", x, low, high, a, b).outputs[0]

    def mix(self, amount, a, b, how="MIX"):
        return self.node("MixRGB", amount, a, b, blend_type=how).outputs[0]

    def relief(self, height, depth: float, strength: float, under=None, sunk=False):
        n = self.node("Bump", invert=sunk)
        for key, value in {
            "Strength": strength,
            "Distance": depth,
            "Height": height,
            "Normal": under,
        }.items():
            if value is not None:
                self.feed(n.inputs[key], value)
        return n.outputs[0]

    def written(self, name: str):
        """A number the mesh carries at every point; 0 where it has none."""
        return self.node("Attribute", attribute_name=name).outputs["Fac"]

    def rounded(self, radius: float, samples=6):
        """The direction of the surface with its sharp edges rounded off."""
        n = self.node("Bevel", samples=samples)
        n.inputs[0].default_value = radius
        return n.outputs[0]

    def edges(self, rounded):
        """1 on an edge that hands and cloths have reached, 0 on the open surface."""
        true = self.nodes.new("ShaderNodeNewGeometry").outputs["Normal"]
        same = self.node("VectorMath", rounded, true, operation="DOT_PRODUCT").outputs["Value"]
        return self.between(same, 0.995, 0.93, 0, 1)

    def finish(self, **sockets):
        for key, value in sockets.items():
            self.feed(self.body.inputs[key.replace("_", " ")], value)
        return self.mat


def gold(bore, unit, part="body"):
    """Hand-polished gold in four finishes: face, edge, wall of a cut, floor of a cut.

    `part` turns the brushing and shifts the polish, so that no two pieces of the car are the same.
    """
    turn, shift, dull = {
        "body": (0.0, 0.0, 0.0),
        "nose": (0.05, 7.3, 0.03),
        "rearwing": (1.45, 3.1, -0.03),
    }[part]
    g = Paint(f"gold-{part}")
    way = g.node("Mapping", g.place, vector_type="POINT")
    way.inputs["Location"].default_value = (shift, shift * 0.7, shift * 1.3)
    way.inputs["Rotation"].default_value = (0, 0, turn)
    whole, g.place = g.place, way.outputs[0]
    stain = g.noise(0.42, detail=4, warp=0.4)
    cloud = g.noise(0.085, detail=5)
    fine = g.noise(0.0034, (0.022, 1, 1), detail=2)
    coarse = g.noise(0.011, (0.03, 1, 1), detail=2)
    swept = g.math("ADD", g.math("MULTIPLY", fine, 0.6), g.math("MULTIPLY", coarse, 0.4))
    # The flat tail was faced on a lathe: its rings run around the bore.
    ahead = g.between(g.node("SeparateXYZ", g.facing).outputs[0], 0.93, 0.985, 0, 1)
    _, y, z = g.node("SeparateXYZ", whole).outputs
    y, z = g.math("SUBTRACT", y, bore[0]), g.math("SUBTRACT", z, bore[1])
    far = g.math("SQRT", g.math("ADD", g.math("POWER", y, 2.0), g.math("POWER", z, 2.0)))
    rings = g.node("TexNoise", noise_dimensions="1D")
    g.feed(rings.inputs["W"], g.math("DIVIDE", far, unit * 0.11))
    rings.inputs["Detail"].default_value = 2
    brushed = g.mix(ahead, swept, rings.outputs[0])
    edge_normal = g.rounded(0.011)
    worn = g.edges(edge_normal)
    # An engraved patch keeps its own edges: that rounding is wider than the lines of the crest.
    own = g.written("patch")
    worn = g.math("MULTIPLY", worn, g.math("SUBTRACT", 1.0, own))
    edge_normal = g.mix(own, edge_normal, g.nodes.new("ShaderNodeNewGeometry").outputs["Normal"])

    # The brushing carries the surface. Clouds as large as a hand read as leather: they only breathe.
    tone = g.math("ADD", g.math("MULTIPLY", stain, 0.35), g.math("MULTIPLY", brushed, 0.65))
    colour = g.mix(g.between(tone, 0.3, 0.7, 0, 1), (0.94, 0.605, 0.215), (1.0, 0.675, 0.262))
    rough = g.math("ADD", g.math("MULTIPLY", brushed, 0.88), g.math("MULTIPLY", cloud, 0.12))
    rough = g.between(rough, 0.3, 0.7, 0.26 + dull, 0.17 + dull)
    # Where a cloth went the brushing is a little duller, where hands lift it a little brighter.
    smear = g.between(g.noise(0.12, (0.12, 1.5, 1.5), detail=4, warp=0.3), 0.56, 0.72, 0, 1)
    palm = g.between(g.noise(0.2, (0.6, 1, 1), detail=3, warp=1.2), 0.6, 0.7, 0, 1)
    rough = g.math("ADD", rough, g.math("MULTIPLY", smear, 0.03))
    rough = g.math("SUBTRACT", rough, g.math("MULTIPLY", palm, 0.03))
    # A few long scratches, crowded in patches. The hair-fine ones are only roughness at this size.
    scratch = 0.0
    for angle, seed in ((0.18, 3.1), (-0.5, 17.7)):
        path = g.node("Mapping", whole, vector_type="POINT")
        path.inputs["Location"].default_value = (seed, seed * 1.7, seed * 0.6)
        path.inputs["Rotation"].default_value = (angle * 0.4, angle, angle)
        path.inputs["Scale"].default_value = (2.4, 95, 95)
        one = g.node("TexNoise", path.outputs[0])
        one.inputs["Scale"].default_value, one.inputs["Detail"].default_value = 1.0, 0
        scratch = g.math("MAXIMUM", scratch, g.between(one.outputs[0], 0.8, 0.815, 0, 0.7))
    scratch = g.math("MULTIPLY", scratch, g.between(g.noise(0.6, detail=2), 0.55, 0.63, 0, 1))
    # Dirt stays in the hollows and is wiped off the edges.
    dirt = g.between(g.noise(0.06, detail=6), 0.68, 0.88, 0, 0.06)

    wall, sunk = g.written("wall"), g.written("sunk")
    # The floor of a cut keeps the tool's marks and the dirt; its walls are bright from the tool.
    # a cutter of six millimetres went over it in lanes: fine arcs, half a millimetre apart, hardly deeper than a breath
    x_, y_, z_ = g.node("SeparateXYZ", whole).outputs
    lane = g.math("SUBTRACT", g.math("PINGPONG", g.math("ADD", y_, z_), unit * 3.0), unit * 1.5)
    arc = g.math("SUBTRACT", x_, g.math("MULTIPLY", g.math("MULTIPLY", lane, lane), 0.11 / unit))
    wander = g.math("MULTIPLY", g.math("SUBTRACT", g.noise(0.05, detail=2), 0.5), 1.2)
    chatter = g.math("ADD", 0.5, g.math("MULTIPLY", g.math("SINE", g.math("ADD", g.math("MULTIPLY", arc, math.tau / (unit * 0.42)), wander)), 0.5))
    colour = g.mix(dirt, colour, (0.05, 0.032, 0.018))
    colour = g.mix(sunk, colour, g.mix(cloud, (0.40, 0.222, 0.076), (0.47, 0.268, 0.094)))
    colour = g.mix(wall, colour, (0.78, 0.47, 0.17) if FAR[0] else (1.0, 0.765, 0.40))
    colour = g.mix(worn, colour, (1.0, 0.77, 0.42))
    rough = g.math("ADD", rough, g.math("MULTIPLY", dirt, 0.6))
    rough = g.mix(sunk, rough, g.between(chatter, 0.0, 1.0, 0.33, 0.40))
    rough = g.mix(wall, rough, 0.18 if FAR[0] else 0.15)
    rough = g.mix(worn, rough, 0.13)
    quiet = g.math("SUBTRACT", 1.0, g.math("MULTIPLY", wall, 0.85))
    normal = g.relief(brushed, 0.0015, g.math("MULTIPLY", quiet, 0.13), edge_normal)
    normal = g.relief(scratch, 0.0016, 0.35, normal, sunk=True)
    normal = g.relief(g.math("MULTIPLY", chatter, sunk), 0.0006, 0.22, normal)
    if WET[0]:  # rain that stays: beads of many sizes, in some places none, each a small lens on the gold
        beads = 0.0
        for size, share, seed in ((0.030, 0.46, 1.3), (0.013, 0.40, 7.7)):
            cell = g.node("TexVoronoi", g.node("VectorMath", whole, (seed, seed, seed), operation="ADD").outputs[0])
            cell.inputs["Scale"].default_value = 1 / size
            chance = g.node("SeparateColor", cell.outputs["Color"]).outputs
            big = g.math("MULTIPLY", g.between(chance[0], 1 - share, 1.0, 0.0, 0.40), g.between(chance[1], 0, 1, 0.7, 1.0))
            left = g.math("SUBTRACT", 1.0, g.math("POWER", g.math("DIVIDE", cell.outputs["Distance"], g.math("MAXIMUM", big, 0.001)), 2.0))
            dome = g.math("MULTIPLY", g.math("SQRT", g.math("MAXIMUM", left, 0.0)), g.math("MULTIPLY", big, size))
            beads = g.math("MAXIMUM", beads, dome)
        beads = g.math("MULTIPLY", beads, g.between(g.noise(0.35, detail=3), 0.46, 0.60, 0, WET[0]))
        # the wind of the drive draws long threads from front to back; each is born at a bead and wanders a little
        wander = g.node("VectorMath", whole, g.node("VectorMath", g.node("TexNoise", g.node("VectorMath", whole, (3.0, 3.0, 3.0), operation="MULTIPLY").outputs[0]).outputs["Color"], (0.030, 0.030, 0.030), operation="MULTIPLY").outputs[0], operation="ADD").outputs[0]
        for across, seed, least in ((88.0, 2.2, 0.675), (170.0, 9.4, 0.690)):
            path = g.node("VectorMath", g.node("VectorMath", wander, (seed, seed, seed), operation="ADD").outputs[0], (2.6, across, across), operation="MULTIPLY").outputs[0]
            thread = g.node("TexNoise", path)
            thread.inputs["Scale"].default_value, thread.inputs["Detail"].default_value = 1.0, 1.5
            beads = g.math("MAXIMUM", beads, g.math("MULTIPLY", g.between(thread.outputs[0], least, least + 0.05, 0, 1), 0.0011 * WET[0]))
        on = g.between(beads, 0.0002, 0.0008, 0, 1)
        film = g.math("MULTIPLY", g.between(g.noise(0.30, (0.35, 1, 1), detail=4), 0.42, 0.60, 0, 1), WET[0])  # between them a skin of water: the brushing drowns in it
        rough = g.mix(g.math("MULTIPLY", film, 0.55), rough, 0.07)
        rough = g.mix(on, rough, 0.03)
        normal = g.relief(beads, 1.0, 0.8, normal)
    return g.finish(
        Base_Color=colour,
        Metallic=1.0,
        Roughness=rough,
        Normal=normal,
        Anisotropic=g.math("MULTIPLY", quiet, 0.4),
        Coat_Weight=0.12 + 0.55 * WET[0],
        Coat_Roughness=0.08 - 0.05 * WET[0],
        Emission_Color=(1.0, 0.34, 0.06),
        Emission_Strength=g.math("MULTIPLY", g.written("ember"), 0.22),  # the 27 keeps a little of the heat it was poured with
    )


def tyre(word: str, ratio: float, centre: tuple[float, float], unit: float, middle=0.0):
    """Moulded rubber with the team's name standing proud of it, around a turned black cover.

    `unit` is one millimetre of the car in metres, `middle` the place of the wheel along its axle.
    The rubber ends 9.6 mm from the axle, as on the real wheel. What makes rubber rubber is
    after "wear.py" of NVIDIA's rally film: the tooth of the mould, a waxy film, a seam, a rubbed band.
    """
    r = Paint("tyre")
    x, deep, z = r.node("SeparateXYZ", r.place).outputs
    across, up = r.math("SUBTRACT", x, centre[0]), r.math("SUBTRACT", z, centre[1])
    far = r.math(
        "DIVIDE",
        r.math("SQRT", r.math("ADD", r.math("POWER", across, 2.0), r.math("POWER", up, 2.0))),
        unit,
    )
    facing = r.node("SeparateXYZ", r.facing).outputs[
        1
    ]
    side = r.math("SIGN", facing)
    face = r.between(r.math("ABSOLUTE", facing), 0.8, 0.95, 0, 1)
    # Three times around, reading clockwise from either side.
    turn = r.math("DIVIDE", r.math("ARCTAN2", up, r.math("MULTIPLY", across, side)), 6.28318)
    u = r.math("FRACT", r.math("ADD", r.math("MULTIPLY", turn, 3.0), 0.75))
    high, radius = 2.1, 11.75
    u = r.math(
        "ADD",
        r.math("MULTIPLY", r.math("SUBTRACT", u, 0.5), 6.28318 * radius / 3 * ratio / high),
        0.5,
    )
    v = r.math("ADD", r.math("DIVIDE", r.math("SUBTRACT", far, radius), high), 0.5)
    image = r.node("TexImage", r.node("CombineXYZ", u, v).outputs[0], extension="CLIP")
    image.image = bpy.data.images.load(word, check_existing=True)
    image.image.colorspace_settings.name = "Non-Color"
    letters = r.math("MULTIPLY", image.outputs[0], face)
    cover = r.math("MULTIPLY", r.between(far, 9.62, 9.56, 0, 1), face)
    groove = r.math(
        "MULTIPLY",
        r.between(r.math("ABSOLUTE", r.math("SUBTRACT", far, 9.7)), 0.0, 0.22, 1, 0),
        face,
    )
    grain, tooth = r.noise(0.0045, detail=4), r.noise(0.0016, detail=2)
    ring = r.node("TexNoise", noise_dimensions="1D")
    r.feed(ring.inputs["W"], r.math("DIVIDE", far, unit * 0.09))
    ring.inputs["Detail"].default_value = 3
    ring = ring.outputs[0]
    aside = r.math("DIVIDE", r.math("ABSOLUTE", r.math("SUBTRACT", deep, middle)), unit)
    tread = r.math("SUBTRACT", 1.0, r.between(r.math("ABSOLUTE", facing), 0.35, 0.6, 0, 1))
    # Around the wheel: what the road rubs is drawn out along the way it rolls.
    round_ = r.node("CombineXYZ", r.math("MULTIPLY", turn, 5.0), r.math("DIVIDE", aside, 0.9), 0.0).outputs[0]
    rubbed = r.node("TexNoise", round_)
    rubbed.inputs["Scale"].default_value, rubbed.inputs["Detail"].default_value = 1.4, 6
    band = r.math("ADD", r.between(aside, 4.2, 6.4, 1, 0), r.math("MULTIPLY", r.math("SUBTRACT", rubbed.outputs[0], 0.5), 1.6))
    band = r.math("MULTIPLY", r.between(band, 0.25, 0.75, 0, 1), tread)
    seam = r.math("MULTIPLY", r.between(aside, 0.05, 0.17, 1, 0), tread)
    # Two fine lines the mould leaves on the side, outside the letters and inside them.
    line = 0.0
    for at_ in (13.25, 10.25):
        line = r.math("MAXIMUM", line, r.between(r.math("ABSOLUTE", r.math("SUBTRACT", far, at_)), 0.03, 0.10, 1, 0))
    line = r.math("MULTIPLY", line, face)

    # The waxy film that comes out of rubber: thin, uneven, wiped away in strokes.
    slow = r.noise(0.17, detail=3, warp=0.5)
    wiped = r.noise(0.05, (0.35, 1, 1.6), detail=3, warp=0.8)
    film = r.math("MULTIPLY", r.between(slow, 0.38, 0.68, 0.1, 0.75), r.between(wiped, 0.35, 0.62, 1.0, 0.25))
    dust = r.between(r.noise(0.05, detail=8, rough=0.7), 0.5, 0.78, 0, 0.55)
    dust = r.math("MULTIPLY", dust, r.between(far, 12.6, 14.0, 0.35, 1.0))

    colour = r.mix(film, (0.0055, 0.0055, 0.006), (0.0135, 0.0132, 0.013))
    colour = r.mix(r.math("MULTIPLY", dust, 0.7), colour, (0.030, 0.027, 0.023))
    colour = r.mix(r.math("MULTIPLY", band, r.between(rubbed.outputs[0], 0.32, 0.68, 0.15, 0.85)), colour, (0.019, 0.018, 0.017))
    top = r.between(r.noise(0.012, detail=5), 0.35, 0.65, 0.35, 1.0)  # the letters stand out, so they rub first
    colour = r.mix(r.math("MULTIPLY", letters, top), colour, (0.060, 0.057, 0.053))
    # The cover: black skin on aluminium, turned, gone at its rim, greasy round the bolt.
    hub = r.math("MULTIPLY", r.between(r.math("ADD", far, r.math("MULTIPLY", r.math("SUBTRACT", slow, 0.5), 3.0)), 2.6, 5.6, 1, 0), cover)
    rounded = r.rounded(0.02)
    bare = r.math("MULTIPLY", r.math("MULTIPLY", r.edges(rounded), cover), r.between(r.noise(0.03, detail=6), 0.38, 0.6, 0.1, 1))
    colour = r.mix(cover, colour, r.mix(ring, (0.020, 0.020, 0.022), (0.040, 0.040, 0.043)))
    colour = r.mix(r.math("MULTIPLY", hub, 0.7), colour, (0.012, 0.010, 0.008))
    colour = r.mix(bare, colour, (0.46, 0.46, 0.47))
    rough = r.math("ADD", r.between(grain, 0.3, 0.7, 0.50, 0.70), r.math("MULTIPLY", film, 0.16))
    rough = r.mix(r.math("MULTIPLY", dust, 0.5), rough, 0.85)
    rough = r.mix(r.math("MULTIPLY", band, 0.8), rough, 0.60)
    rough = r.mix(letters, rough, 0.46)
    smear = r.between(r.noise(0.09, detail=6, warp=0.6), 0.35, 0.65, 0.0, 0.10)
    rough = r.mix(cover, rough, r.math("ADD", r.between(ring, 0.3, 0.7, 0.24, 0.36) if not WET[0] else r.between(ring, 0.3, 0.7, 0.52, 0.66), smear))  # in the race it is dull with road dirt, or it mirrors the white sky like plastic
    rough = r.mix(r.math("MULTIPLY", hub, 0.6), rough, 0.2)
    rubber = r.math("SUBTRACT", 1.0, cover)
    normal = r.relief(r.math("MULTIPLY", grain, rubber), 0.002, 0.45, r.rounded(0.03))
    normal = r.relief(r.math("MULTIPLY", tooth, rubber), 0.0007, 0.5, normal)
    normal = r.relief(letters, 0.012, 1.0, normal)
    normal = r.relief(r.math("MAXIMUM", seam, line), 0.005, 0.9, normal)
    normal = r.relief(groove, 0.012, 1.0, normal, sunk=True)
    normal = r.relief(r.math("MULTIPLY", ring, cover), 0.0005, 0.22, normal)
    return r.finish(
        Base_Color=colour,
        Roughness=rough,
        Normal=normal,
        Metallic=r.math("MULTIPLY", cover, r.mix(bare, 0.75, 1.0)),
        Sheen_Weight=r.math("MULTIPLY", rubber, 0.008),
        Specular_IOR_Level=r.mix(cover, 0.24, 0.5),
    )


def shell():
    """The halo: a satin black part, moulded and handled."""
    s = Paint("shell")
    grain = s.noise(0.0055, detail=4)
    smear = s.between(s.noise(0.3, detail=6, warp=1.6), 0.5, 0.7, 0, 0.12)
    rough = s.math("ADD", s.between(grain, 0.3, 0.7, 0.3, 0.44), smear)
    cast = s.noise(0.016, detail=5)
    edge = s.rounded(0.012)
    worn = s.math("MULTIPLY", s.edges(edge), s.between(s.noise(0.05, detail=5), 0.4, 0.6, 0.15, 1))
    colour = s.mix(cast, (0.012, 0.012, 0.014), (0.024, 0.024, 0.026))
    colour = s.mix(worn, colour, (0.09, 0.09, 0.092))
    rough = s.mix(worn, rough, 0.22)
    normal = s.relief(cast, 0.003, 0.22, s.relief(grain, 0.0016, 0.14, edge))
    # The two halves of the mould met along the middle: a hair of a ridge, seen only as a line of light.
    aside = s.math("ABSOLUTE", s.node("SeparateXYZ", s.place).outputs[1])
    seam = s.math("MULTIPLY", s.between(aside, 0.001, 0.004, 1, 0), s.between(s.noise(0.02, detail=3), 0.3, 0.6, 0.4, 1))
    normal = s.relief(seam, 0.003, 0.8, normal)
    return s.finish(Base_Color=colour, Roughness=rough, Normal=normal)


def steel():
    s = Paint("steel")
    turned = s.noise(0.005, detail=2)
    return s.finish(
        Base_Color=(0.42, 0.43, 0.45),
        Metallic=1.0,
        Roughness=s.between(turned, 0.3, 0.7, 0.2, 0.36),
        Normal=s.relief(turned, 0.001, 0.15, s.rounded(0.006)),
    )


def floor(outside=False):
    """An old workshop floor: ground concrete with stones in it, cracks, and thin water.

    Outside it is a track after rain: damp all over, water only in long shallow hollows.
    """
    f = Paint("floor")
    stone, sand = f.noise(0.16, detail=8), f.noise(0.018, detail=4)
    # Water lies in the low places, so its shape is round and quiet, not a coast.
    low = f.noise(7.0, (0.45, 1.3, 1), detail=3) if outside else f.noise(1.5, (0.8, 1.2, 1), detail=1.2)
    water = f.between(f.math("ADD", low, f.math("MULTIPLY", stone, 0.05)), *((0.505, 0.545) if outside else (0.515, 0.56)), 0, 1)
    damp = f.between(low, 0.44, 0.53, 0, 1)
    cell = f.node(
        "TexVoronoi",
        f.node("VectorMath", f.place, (0.31, 0.27, 1), operation="MULTIPLY").outputs[0],
        feature="DISTANCE_TO_EDGE",
    )
    bent = f.math(
        "ADD",
        cell.outputs[0],
        f.math("MULTIPLY", f.math("SUBTRACT", f.noise(0.3, detail=5), 0.5), 0.05),
    )
    crack = f.between(f.math("ABSOLUTE", bent), 0.0, 0.0022, 1, 0)
    colour = f.mix(stone, (0.016, 0.0155, 0.015), (0.04, 0.039, 0.037))
    colour = f.mix(f.between(sand, 0.62, 0.7, 0, 0.5), colour, (0.07, 0.068, 0.064))
    colour = f.mix(f.math("MULTIPLY", damp, 0.65), colour, (0.008, 0.008, 0.0085))
    if outside:  # an old track is mended: its cracks are few and filled
        crack = f.math("MULTIPLY", crack, f.between(f.noise(2.2, detail=2), 0.52, 0.62, 0.0, 0.55))
    colour = f.mix(crack, colour, (0.003, 0.003, 0.003))
    dry = f.between(f.math("ADD", stone, f.math("MULTIPLY", sand, 0.4)), 0.4, 0.95, 0.42, 0.7)
    rough = f.mix(water, f.mix(damp, dry, 0.40 if outside else 0.24), 0.02 if outside else 0.03)
    open_ = f.math("SUBTRACT", 1.0, water)
    normal = f.relief(f.math("MULTIPLY", sand, open_), 0.004, 0.4)
    normal = f.relief(f.math("MULTIPLY", crack, open_), 0.012, 0.8, normal, sunk=True)
    return f.finish(Base_Color=colour, Roughness=rough, Normal=normal)


def turned(
    centre: tuple[float, float],
    unit: float,
    along="x",
    light=(0.5, 0.5, 0.51),
    dark=(0.3, 0.285, 0.27),
    age=1.0,
):
    """Drawn steel, polished on a lathe: fine rings around the axis and a few stains."""
    s = Paint("turned")
    x, y, z = s.node("SeparateXYZ", s.place).outputs
    if along == "y":
        x, y = y, x
    far = s.math(
        "SQRT",
        s.math(
            "ADD",
            s.math("POWER", s.math("SUBTRACT", y, centre[0]), 2.0),
            s.math("POWER", s.math("SUBTRACT", z, centre[1]), 2.0),
        ),
    )
    rings = s.node("TexNoise", noise_dimensions="1D")
    s.feed(rings.inputs["W"], s.math("DIVIDE", s.math("ADD", far, x), unit * 0.16))
    rings.inputs["Detail"].default_value = 3
    stain = s.math("MULTIPLY", s.noise(0.12, detail=6, warp=1.0), age)
    rough = s.math(
        "ADD",
        s.between(rings.outputs[0], 0.3, 0.7, 0.13, 0.27),
        s.between(stain, 0.5, 0.72, 0, 0.16),
    )
    colour = s.mix(s.between(stain, 0.42, 0.7, 0, 1), light, dark)
    normal = s.relief(rings.outputs[0], 0.0012, 0.22, s.rounded(0.006))
    return s.finish(
        Base_Color=colour, Metallic=1.0, Roughness=rough, Normal=normal, Anisotropic=0.3
    )


def painted():
    """The garage: dark paint on folded steel. Dirty at the foot, rubbed at the height of hands."""
    p = Paint("painted")
    cloud, run = p.noise(0.5, detail=8), p.noise(0.1, (1, 1, 0.08), detail=7)
    _, _, z = p.node("SeparateXYZ", p.place).outputs
    foot = p.between(p.math("ADD", z, p.math("MULTIPLY", cloud, 0.9)), 0.35, 1.5, 1, 0)
    colour = p.mix(p.between(cloud, 0.35, 0.7, 0, 1), (0.03, 0.033, 0.038), (0.05, 0.053, 0.058))
    colour = p.mix(p.between(run, 0.5, 0.68, 0, 0.75), colour, (0.017, 0.013, 0.01))
    chip = p.between(p.noise(0.035, detail=6), 0.67, 0.685, 0, 1)
    colour = p.mix(chip, colour, (0.09, 0.05, 0.028))
    colour = p.mix(p.math("MULTIPLY", foot, 0.8), colour, (0.02, 0.018, 0.016))
    rough = p.math("ADD", p.between(cloud, 0.3, 0.7, 0.3, 0.5), p.math("MULTIPLY", foot, 0.25))
    rough = p.math("ADD", rough, p.math("MULTIPLY", chip, 0.25))
    normal = p.relief(chip, 0.004, 0.6, p.relief(cloud, 0.006, 0.25), sunk=True)
    return p.finish(Base_Color=colour, Metallic=0.3, Roughness=rough, Normal=normal)


def stripes():
    """Black and white bands seen in a mirror: any dent in the car bends them."""
    s = Paint("stripes")
    glow = s.nodes.new("ShaderNodeEmission")
    ray = s.nodes.new("ShaderNodeTexCoord").outputs["Reflection"]
    height = s.node("SeparateXYZ", ray).outputs["Z"]
    band = s.math("GREATER_THAN", s.math("SINE", s.math("MULTIPLY", height, 42.0)), 0.0)
    s.feed(glow.inputs["Color"], s.mix(band, (0.02, 0.02, 0.02), (0.8, 0.8, 0.8)))
    s.mat.node_tree.links.new(glow.outputs[0], s.nodes["Material Output"].inputs[0])
    return s.mat
