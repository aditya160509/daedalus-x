"""What things are made of. Every metal has a stain, a brushed line and marks of use.

All patterns are read from the place in space, so a polishing line runs on across a part line.
"""

import bpy

# How far the world has moved past the car, in metres. The car itself always stays where it is.
SHIFT = [0.0]


class Paint:
    """A material written as a few sentences instead of a web of nodes."""

    def __init__(self, name: str) -> None:
        self.mat = bpy.data.materials.new(name)
        self.nodes = self.mat.node_tree.nodes
        self.body = self.nodes["Principled BSDF"]
        self.place = self.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
        if name in ("floor", "painted") and SHIFT[0]:
            moved = self.node("VectorMath", self.place, (SHIFT[0], 0, 0), operation="SUBTRACT")
            self.place = moved.outputs[0]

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

    def picture(self, file: str, centre, wide: float, ratio: float):
        """A height map laid on both sides of the car, `wide` metres across, 0 outside of it."""
        x, y, z = self.node("SeparateXYZ", self.place).outputs
        side = self.math("SIGN", y)  # it reads the right way round on both sides
        u = self.math("DIVIDE", self.math("SUBTRACT", x, centre[0]), wide)
        u = self.math("SUBTRACT", 0.5, self.math("MULTIPLY", u, side))
        v = self.math(
            "ADD", self.math("DIVIDE", self.math("SUBTRACT", z, centre[1]), wide * ratio), 0.5
        )
        image = self.node("TexImage", self.node("CombineXYZ", u, v).outputs[0], extension="CLIP")
        image.image = bpy.data.images.load(file, check_existing=True)
        image.image.colorspace_settings.name = "Non-Color"
        faces_side = self.nodes.new("ShaderNodeNewGeometry").outputs["Normal"]
        flat = self.math("ABSOLUTE", self.node("SeparateXYZ", faces_side).outputs[1])
        return self.math("MULTIPLY", image.outputs[0], self.between(flat, 0.5, 0.65, 0, 1))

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


def touch(p: Paint, x: float, z: float, unit: float):
    """A fingerprint on the side of the car, life size: ridges half a millimetre apart."""
    px, _, pz = p.node("SeparateXYZ", p.place).outputs
    facing = p.node("SeparateXYZ", p.node("NewGeometry").outputs["Normal"]).outputs[1]
    side = p.between(p.math("ABSOLUTE", facing), 0.55, 0.8, 0, 1)
    across = p.math("DIVIDE", p.math("SUBTRACT", px, x), unit)
    up = p.math("DIVIDE", p.math("SUBTRACT", pz, z), unit * 1.35)
    far = p.math("SQRT", p.math("ADD", p.math("POWER", across, 2.0), p.math("POWER", up, 2.0)))
    bent = p.math("ADD", far, p.math("MULTIPLY", p.noise(unit * 5, detail=1), 3.2))
    ridge = p.between(p.math("SINE", p.math("MULTIPLY", bent, 12.566)), -0.3, 0.5, 0, 1)
    frayed = p.math("ADD", far, p.math("MULTIPLY", p.noise(unit * 3, detail=3), 2.5))
    pressed = p.between(frayed, 5.2, 7.8, 1, 0)
    patchy = p.between(p.noise(unit * 1.6, detail=3), 0.36, 0.56, 0.1, 1)
    return p.math("MULTIPLY", ridge, p.math("MULTIPLY", side, p.math("MULTIPLY", pressed, patchy)))


def gold(bore, unit, prints=(), line=0.0065, along=(0.03, 1, 1), marks=1.0, crest=None):
    """Hand-polished gold. `line`: width of a polishing line in metres, `along`: its direction."""
    g = Paint("gold")
    stain = g.noise(0.42, detail=4, warp=0.4)
    cloud = g.noise(0.085, detail=5)
    # Lines run along the car. The flat tail was faced on a lathe: its rings run around the bore.
    ahead = g.node("SeparateXYZ", g.node("NewGeometry").outputs["Normal"]).outputs[0]
    ahead = g.between(ahead, 0.93, 0.985, 0, 1)
    _, y, z = g.node("SeparateXYZ", g.place).outputs
    y, z = g.math("SUBTRACT", y, bore[0]), g.math("SUBTRACT", z, bore[1])
    far = g.math("SQRT", g.math("ADD", g.math("POWER", y, 2.0), g.math("POWER", z, 2.0)))
    rings = g.node("TexNoise", noise_dimensions="1D")
    g.feed(rings.inputs["W"], g.math("DIVIDE", far, unit * 0.11))
    rings.inputs["Detail"].default_value = 2
    brushed = g.mix(ahead, g.noise(line, along, detail=2), rings.outputs[0])
    hair = g.noise(line * 0.42, tuple(min(1, v * 1.7) for v in along), detail=1)
    hair = g.mix(ahead, hair, 0.5)
    edge_normal = g.rounded(0.011)
    worn = g.edges(edge_normal)
    tone = g.math("ADD", g.math("MULTIPLY", stain, 0.6), g.math("MULTIPLY", brushed, 0.4))
    colour = g.mix(g.between(tone, 0.36, 0.64, 0, 1), (0.83, 0.47, 0.125), (1.0, 0.665, 0.25))
    rough = g.math("ADD", g.math("MULTIPLY", brushed, 0.45), g.math("MULTIPLY", cloud, 0.55))
    rough = g.between(rough, 0.3, 0.7, 0.27, 0.15)
    # Hairline scratches: short, nearly straight, in three directions. Never a closed curve.
    scratch = 0.0
    for turn, seed in ((0.12, 3.1), (-0.35, 17.7), (0.9, 41.3)):
        way = g.node("Mapping", g.place, vector_type="POINT")
        way.inputs["Location"].default_value = (seed, seed * 1.7, seed * 0.6)
        way.inputs["Rotation"].default_value = (turn * 0.4, turn, turn)
        way.inputs["Scale"].default_value = (2.2, 60, 60)
        one = g.node("TexNoise", way.outputs[0])
        one.inputs["Scale"].default_value, one.inputs["Detail"].default_value = 1.0, 0
        scratch = g.math("MAXIMUM", scratch, g.between(one.outputs[0], 0.79, 0.81, 0, 0.8))
    scratch = g.math("MULTIPLY", scratch, g.between(g.noise(0.9, detail=2), 0.52, 0.62, 0, marks))
    # Where a cloth went last: a dull smear that shows only while light passes over it.
    smear = g.between(g.noise(0.45, (0.8, 1.7, 1.7), detail=6, warp=2.2), 0.55, 0.7, 0, marks)
    # Dirt stays in the hollows and beside the edges, and is wiped off the edges themselves.
    dirt = g.between(g.noise(0.06, detail=6), 0.62, 0.82, 0, 0.16 * marks)
    colour = g.mix(dirt, colour, (0.05, 0.032, 0.018))
    colour = g.mix(worn, colour, (0.99, 0.74, 0.38))
    rough = g.math(
        "ADD", rough, g.math("ADD", g.math("MULTIPLY", smear, 0.07), g.math("MULTIPLY", dirt, 0.6))
    )
    rough = g.math("SUBTRACT", rough, g.math("MULTIPLY", scratch, 0.06))
    for x, z in prints:
        rough = g.math("ADD", rough, g.math("MULTIPLY", touch(g, x, z, unit), 0.05 * marks))
    rough = g.mix(worn, rough, 0.17)
    if crest:
        # The crest is cut into the flank: clean floor, bright shoulders, a little dirt.
        cut = g.picture(*crest)
        shoulder = g.math("MULTIPLY", g.math("MULTIPLY", cut, g.math("SUBTRACT", 1.0, cut)), 4.0)
        colour = g.mix(g.math("MULTIPLY", cut, 0.16), colour, (0.32, 0.15, 0.04))
        colour = g.mix(shoulder, colour, (1.0, 0.76, 0.42))
        rough = g.mix(shoulder, g.math("ADD", rough, g.math("MULTIPLY", cut, 0.12)), 0.14)
        edge_normal = g.relief(cut, 0.0026, 1.0, edge_normal, sunk=True)
    normal = g.relief(brushed, 0.0024, 0.17, edge_normal)
    normal = g.relief(hair, 0.0014, 0.09, normal)
    normal = g.relief(scratch, 0.002, 0.4, normal, sunk=True)
    return g.finish(
        Base_Color=colour,
        Metallic=1.0,
        Roughness=rough,
        Normal=normal,
        Anisotropic=0.35,
        Coat_Weight=0.22,
        Coat_Roughness=0.1,
    )


def tyre(word: str, ratio: float, centre: tuple[float, float], unit: float):
    """Moulded rubber with the team's name standing proud of it, around a turned black cover.

    `unit` is one millimetre of the car in metres. The rubber ends
    9.6 mm from the axle, as on the real wheel.
    """
    r = Paint("tyre")
    x, _, z = r.node("SeparateXYZ", r.place).outputs
    across, up = r.math("SUBTRACT", x, centre[0]), r.math("SUBTRACT", z, centre[1])
    far = r.math(
        "DIVIDE",
        r.math("SQRT", r.math("ADD", r.math("POWER", across, 2.0), r.math("POWER", up, 2.0))),
        unit,
    )
    facing = r.node("SeparateXYZ", r.nodes.new("ShaderNodeNewGeometry").outputs["Normal"]).outputs[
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
    grain = r.noise(0.0045, detail=4)
    ring = r.math("SINE", r.math("DIVIDE", far, unit * 0.055))
    dust = r.between(r.noise(0.14, detail=6), 0.48, 0.75, 0, 0.4)
    colour = r.mix(dust, (0.011, 0.011, 0.012), (0.04, 0.037, 0.033))
    colour = r.mix(letters, colour, (0.05, 0.048, 0.045))
    colour = r.mix(cover, colour, (0.05, 0.05, 0.053))
    rough = r.mix(letters, r.between(grain, 0.3, 0.7, 0.52, 0.78), 0.42)
    rough = r.mix(cover, rough, r.between(r.noise(0.09, detail=6), 0.35, 0.65, 0.26, 0.42))
    normal = r.relief(grain, 0.002, 0.4, r.rounded(0.03))
    normal = r.relief(letters, 0.012, 1.0, normal)
    normal = r.relief(groove, 0.012, 1.0, normal, sunk=True)
    normal = r.relief(r.math("MULTIPLY", ring, cover), 0.0003, 0.14, normal)
    return r.finish(
        Base_Color=colour,
        Roughness=rough,
        Normal=normal,
        Metallic=r.math("MULTIPLY", cover, 0.8),
        Sheen_Weight=0.04,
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


def floor():
    """An old workshop floor: ground concrete with stones in it, cracks, and thin water."""
    f = Paint("floor")
    stone, sand = f.noise(0.16, detail=8), f.noise(0.018, detail=4)
    # Water lies in the low places, so its shape is round and quiet, not a coast.
    low = f.noise(1.5, (0.8, 1.2, 1), detail=1.2)
    water = f.between(f.math("ADD", low, f.math("MULTIPLY", stone, 0.05)), 0.515, 0.56, 0, 1)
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
    colour = f.mix(crack, colour, (0.003, 0.003, 0.003))
    dry = f.between(f.math("ADD", stone, f.math("MULTIPLY", sand, 0.4)), 0.4, 0.95, 0.42, 0.7)
    rough = f.mix(water, f.mix(damp, dry, 0.24), 0.03)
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
