"""The hand from the sky: our car stands alone on the wet track, a glove comes down through the clouds and takes it, and all of
Silverstone is rolled over by its own drawing. Joins the crest with the desk, without a cut. Shot `reach`.

python apps/team/cinema/giant.py <car.npz> <art folder> <out folder> reach [--at .5 | --run COUNT FIRST LAST EVERY]

The car and the hand keep their size. What shrinks is the world under them: land, paper, cup and lamp hang on one hook, and its
scale falls from 1 to 1:204, the scale of the drawing on the desk. So going up and growing small are the same movement.
The hand, its glove and the desk are those of `race.py`; the land is that of the race.
"""

import math
import sys
import time
from pathlib import Path

import bench
import bpy
import dusk
import kit
import land
import lap
import numpy as np
import race
import take
from kit import SCALE
from mathutils import Matrix, Vector

LONG = take.LONG["reach"]
END = 10.0  # the picture of the story of the hand with which `hand` goes on
SMALLEST = bench.MM * SCALE  # metres of the film for one metre of Silverstone, on the desk
COMES, TAKES, LIFTS = 22, 64, 70  # pictures: the clouds open, the fingers close, the car leaves the road
ROLLS, PASSES, GONE = 46, 84, 98  # the roll is seen on the horizon, is under the car, has left the picture behind us
SHRINKS = (84, LONG - 5)
ROLL = 2.3  # metres: how thick the rolled drawing is


def soft(x: float, a=0.0, b=1.0) -> float:
    u = min(1.0, max(0.0, (x - a) / (b - a)))
    return u * u * u * (u * (6 * u - 15) + 10)


def high(f: float) -> float:
    """How high the car hangs, in mm: on the road, up before the roll comes, and down to where the desk takes over."""
    return 330 * soft(f, LIFTS, PASSES + 2) + (92 - 330) * soft(f, PASSES + 4, LONG - 4)


def carried(seconds: float) -> tuple[float, float]:
    """In place of `race.carried`: the car in the hand by the clock of this shot, and at its end that of the desk."""
    f = seconds * 24
    if f >= LONG:
        return FIRST_CARRIED((f - LONG + END) / 24)
    last_high, last_nose = FIRST_CARRIED(END / 24)
    swing = math.radians(4.0) * math.sin((f - LIFTS) / 6.5) * soft(f, LIFTS, LIFTS + 8) * (1 - soft(f, PASSES, LONG - 8))
    return high(f) + (last_high - 92) * soft(f, PASSES + 4, LONG - 1), last_nose * soft(f, LIFTS + 2, LONG - 6) + swing


FIRST_CARRIED = race.carried


def scale(f: float) -> float:
    return math.exp(math.log(SMALLEST) * soft(f, *SHRINKS))


def front(f: float) -> float:
    """Where the roll touches the land: metres behind the car, seen from the lens. Far away it seems slow, near it is a wall."""
    u = (f - ROLLS) / (PASSES - ROLLS)
    return 330.0 * (1 - u) * (1 - 0.35 * u) if u < 1 else -6.1 * (f - PASSES)


LANDS = 53  # the picture on which the fingers touch the road


def quake(f: float) -> float:
    """How much the land trembles: first one only feels that something comes, then it lands, and when it lets go of the road once more."""
    return 0.22 * soft(f, 30, LANDS) * (f < LANDS) + (f >= LANDS) * math.exp(-(f - LANDS) / 7.5) + 0.35 * (f >= LIFTS) * math.exp(-(f - LIFTS) / 5.0)


def eye(f: float):
    first = (Vector((-205, -262, 13)), Vector((66, 40, 62)), 20.0)
    second = (Vector((-120, -355, 345)), Vector((66, 0, 262)), 22.0)
    last, look, lens, stop, sharp = bench.race_eye(END)
    a, b = soft(f, 58, 86), soft(f, 84, LONG - 1)
    push = Vector((18, 24, 0)) * soft(f, 0, 70)
    where = (first[0] + push).lerp(second[0], a).lerp(last, b)
    aim = first[1].lerp(second[1], a).lerp(look, b)
    up = Vector((0, 0, 40)) * soft(f, 24, 44) * (1 - soft(f, 46, 72))  # it looks up at what comes
    shake = quake(f)
    if shake > 0.002:  # the lens stands on this ground: one hard knock down and back, and behind it a rolling tremble
        t = f / 24
        roll = Vector([float(lap.drive3.hum(t, 820 + k, 7.5)) + 0.45 * float(lap.drive3.hum(t, 830 + k, 15)) for k in range(3)])
        knock = -math.cos((f - LANDS) * 1.15) * math.exp(-(f - LANDS) / 4.0) if f >= LANDS else 0.0
        where = where + 1.3 * shake * roll + Vector((0, 0, 2.6 * knock))
        up = up + 6.5 * shake * roll + Vector((0, 0, 11 * knock))
    return where, aim + up, (first[2] + (second[2] - first[2]) * a) * (1 - b) + lens * b, 8.0 * (1 - b) + stop * b, Vector((60, -14, high(f) + 22)).lerp(Vector(sharp), b)


def seated(big) -> None:
    """Who reaches down. Made as `race.seated` makes him, but he comes from above, and his arm vanishes in the clouds."""
    import operate
    from operate import Bar, Body, Plan, Target, mount

    grip, reach = race.GRIP, race.REACH
    operate.plan.OPEN_S, operate.plan.CLOSE_S = 0.36, 0.42
    rate = 48
    n = int((LONG + 4) / 24 * rate) + 1
    person = Body(stature=1.78, build=-0.1, recline=-3, cover="gloves")
    mounts = []
    for i in range(n):
        lifted, nose = carried(i / rate)
        c, s = math.cos(nose), math.sin(nose)
        x, z = grip[0] * c + grip[2] * s, grip[0] * s + grip[2] * c
        mounts.append(mount((reach[0] - (x - grip[0]) / 1000, reach[1], race.DESK + (z + lifted) / 1000), (c, 0, -s)))
    held = Target("car", Bar(0.0225, 0.055), np.stack(mounts))
    above = Target("above", Bar(0.045, 0.06), mount((reach[0], reach[1], race.DESK + 0.118), (1, 0, 0)))
    rest = Target("rest", Bar(0.020, 0.05), mount((-0.34, 0.20, race.DESK + 0.05), (1, 0, 0)))
    plan = Plan(person, rate, steps=n)
    plan.hold("R", above)
    plan.hold("R", held, t=14 / 24, seconds=14 / 24)  # above the clouds it is ready: what comes down is one calm movement
    plan.hold("L", rest)
    motion = plan.solve(hands="allow", strict=False)
    man = operate.figure("man", body=person, head="cap", harness=False, leather=True, glove=(0.010, 0.010, 0.011), palm=(0.009, 0.009, 0.010),
                         thread=(0.55, 0.33, 0.09), suit=(0.012, 0.013, 0.016), second=(0.42, 0.24, 0.06), worn=0.5, seed=4,
                         detail={"suit": 0.5, "gloves": 1.0, "head": 0.25}, patches=False)  # fmt: skip
    man.bake(motion, fps=24, first_frame=1, quiet=True)
    sky = bpy.data.objects.new("from the sky", None)
    bpy.context.scene.collection.objects.link(sky)
    sky.parent = big
    man.root.parent = sky
    man.root.rotation_mode = "XYZ"
    man.root.rotation_euler = (0, 0, math.pi)
    man.root.location = ((grip[0] + reach[0] * 1000) / 1000, reach[1], -race.DESK)
    for part in man.parts.values():
        for m in part.modifiers:
            if m.type == "SUBSURF":
                m.render_levels = m.levels = 1


def descends(f: float) -> Matrix:
    """The whole person hangs over the clouds and comes down: turned round the back of the car, so that the arm points to the sky.
    In the metres of the real car. Large things are slow: it needs two seconds for the last forty metres."""
    u = soft(f, COMES, TAKES - 8)
    tilt = math.radians(60) * (1 - 0.12 * soft(f, 40, TAKES)) * (1 - soft(f, PASSES, LONG - 6))
    about = Vector((race.GRIP[0] / 1000, 0, (race.GRIP[2] + high(f)) / 1000))
    down = Matrix.Translation(Vector((0.10, 2.6, 1.75)) * (1 - u))
    return down @ Matrix.Translation(about) @ Matrix.Rotation(tilt, 4, "X") @ Matrix.Translation(-about)


def cut_by(look, kind: str, f: float) -> None:
    """`land`: everything that the roll has passed is gone. `person`: what is farther than the sleeve vanishes in the clouds."""
    tree = look.node_tree
    out = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) if tree else None
    if not out or not out.inputs["Surface"].links:
        return
    p = take.metal.Paint.__new__(take.metal.Paint)
    p.mat, p.nodes = look, tree.nodes
    place = p.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    if kind == "land":
        y = p.node("SeparateXYZ", place).outputs[1]
        gone = p.math("GREATER_THAN", y, front(f) * scale(f))
    else:
        grip = tuple(descends(f) @ Vector((race.GRIP[0] / 1000, 0, (race.GRIP[2] + high(f)) / 1000)) * 25)
        far = p.node("VectorMath", place, grip, operation="DISTANCE").outputs["Value"]
        torn = p.node("TexNoise", place)
        torn.inputs["Scale"].default_value, torn.inputs["Detail"].default_value = 0.22, 5
        edge = 5.4 + 42 * soft(f, LONG - 26, LONG - 4)
        gone = p.between(p.math("ADD", far, p.math("MULTIPLY", p.math("SUBTRACT", torn.outputs[0], 0.5), 4.0)), edge, edge + 6.0, 0, 1)
    both, clear = p.nodes.new("ShaderNodeMixShader"), p.nodes.new("ShaderNodeBsdfTransparent")
    old = out.inputs["Surface"].links[0].from_socket
    p.feed(both.inputs[0], gone)
    tree.links.new(old, both.inputs[1])
    tree.links.new(clear.outputs[0], both.inputs[2])
    tree.links.new(both.outputs[0], out.inputs["Surface"])


def drawing(f: float, hook) -> None:
    """The blueprint as large as Silverstone, flat behind the roll and wound up in it. Places in metres of the land."""
    k = bench.MM  # mm of the sheet for a metre of land
    x0, y0, x1, y1 = (v / k for v in bench.SHEET)
    hx = bench.HOME[0] / k
    touch = max(y0, min(front(f), y1))
    rows, uv, faces = [], [], []
    xs = np.r_[np.linspace(x0, hx - 260, 24)[:-1], np.linspace(hx - 260, hx + 260, 66), np.linspace(hx + 260, x1, 24)[1:]]
    flat = touch + (y1 - touch) * np.linspace(1, 0, 90) ** 2
    lines = [(y, 0.0, y) for y in flat]  # place, height, and which line of the sheet lies there
    left = touch - y0
    if left > 1 and f < GONE:
        r, turns = ROLL, min(4.5, left / (math.tau * ROLL))
        for a in np.linspace(0, turns * math.tau, int(44 * turns))[1:]:
            here = r * (1 - 0.035 * a / math.tau)
            lines.append((touch - here * math.sin(a), r - here * math.cos(a), touch - here * a))
    for y, z, v in lines:
        place = 0.5 * (y - touch) + 0.7 * z  # where the layer is, not which one it is: so all layers wave together, and none comes through another
        wave = min(1.0, z / 1.2) * (0.10 * np.sin(xs / 7.3 + 0.9 * math.sin(place)) + 0.06 * np.sin(xs / 3.1 + place)) if z > 0.02 else 0 * xs
        rows += [(x - hx, y + w, z + 0.02 + 0.4 * w * (z > 0.3)) for x, w in zip(xs, wave, strict=True)]
        uv += [((x - x0) / (x1 - x0), (v - y0) / (y1 - y0)) for x in xs]
    n = len(xs)
    for j in range(len(lines) - 1):
        faces += [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for i in range(n - 1)]
    data = bpy.data.meshes.new("rolled drawing")
    data.from_pydata(rows, [], faces)
    data.shade_smooth()
    layer = data.uv_layers.new(name="uv")
    index = np.zeros(len(data.loops), np.int32)
    data.loops.foreach_get("vertex_index", index)
    layer.data.foreach_set("uv", np.asarray(uv, np.float32)[index].ravel())
    data.materials.append(bpy.data.materials["blueprint"])
    o = bpy.data.objects.new("rolled drawing", data)
    bpy.context.scene.collection.objects.link(o)
    o.parent = hook
    if f < GONE:  # its thickness, so that the edge of the roll is paper and not a line
        m = o.modifiers.new("thick", "SOLIDIFY")
        m.thickness, m.offset = 0.05, 1


def world(f: float, hook) -> Vector:
    """The track at the place on which our car stands on the drawing, in the last light."""
    at, way, _ = land.track(np.array(bench.UNDER))
    here = land.Spot(float(at[0]), float(at[1]), math.degrees(math.atan2(way[0], way[1])))
    here.at[2] = at[2] + 0.15
    before = set(bpy.data.objects)
    sun = dusk.sky("race_h", here, 40 + f / 24, gain=1.35)
    if f < GONE:
        s = bench.UNDER
        land.EMPTY[:], land.LINE[0], land.SHINE[0] = [], 0.0, 1.0
        ring = (f - LANDS + 2) * 0.62  # where the hand comes down a ring runs out over the water
        land.PRESS[:] = [float(here.at[0]), float(here.at[1]), max(0.2, ring), push(f) * math.exp(-max(0.0, ring) / 9)] if f > 46 else []
        land.ground(here)
        land.road(here, s - 380, s + 420, 1.0, (s - 60.0, s + 50.0), "reach")
        land.kerbs(here)
        land.CLOSE[:], land.NOW[0] = [here.back(eye(f)[0] * SCALE)[:2], 60.0], None
        land.houses(here)
        lens = here.back(eye(f)[0] * SCALE)
        land.verge(here, s - 120, s + 120, lens)
        land.treeline(here, s - 380, s + 420, lens, [(*here.at[:2], 30)])
        land.woods(here, eye(f)[0] * SCALE, 2200)
        lap.rails(here, s - 200, s + 200, (1,))
        birds(f)
        jumps(f)
        for o in bpy.data.objects:
            if o.name.startswith("trees"):
                leaning(f, o)
        if f > PASSES - 3:  # what stood there lies under the paper now
            for o in set(bpy.data.objects) - before:
                if o.type != "LIGHT" and not o.name.startswith(("ground", "road")):  # the kerb would stick through it with its teeth
                    o.hide_render = True
    new = set(bpy.data.objects) - before
    bpy.context.view_layer.update()
    for o in new:
        if o.type != "LIGHT" and o.parent is None:
            o.parent = hook
            o.matrix_parent_inverse = Matrix.Translation(Vector((-bench.HOME[0] * SCALE, 0, 0))) @ Matrix.Identity(4)
            o.matrix_parent_inverse = Matrix.Identity(4)
    looks = {slot.material for o in new for slot in getattr(o, "material_slots", ()) if slot.material}
    dusk.haze(sun, thick=0.0016 * (1 - soft(f, GONE - 2, GONE + 18)) + 1e-9)  # the mist lifts, and out of it come a cup and a lamp as large as hills
    for look in looks:
        cut_by(look, "land", f)
    return sun


def build(f: float) -> Vector:
    race.carried = carried
    race.TOLD["desk"] = 0
    race.EYE["desk"] = eye
    race.printed = lambda: None
    race.seated = seated
    light = soft(f, 92, LONG - 6)  # the lamp of the desk takes over from the sun
    old, race.glow = race.glow, lambda s, g, t, _: old("desk", g, t, light) if light > 0.004 else None
    first = race.laid
    hook = [None]

    def laid(leons, big, things, lit):
        hook[0] = bpy.data.objects.new("world", None)
        bpy.context.scene.collection.objects.link(hook[0])
        room = bpy.data.objects.new("room", None)  # the desk: 204 times as large, as long as the land has its true size
        bpy.context.scene.collection.objects.link(room)
        room.scale = (25, 25, 25)
        before = set(bpy.data.objects)
        first(leons, room, things, 1.0)
        bpy.context.view_layer.update()
        for o in set(bpy.data.objects) - before:  # some things were put down without a parent
            if o.parent is None and o.type != "LIGHT":
                o.parent = room
                o.matrix_parent_inverse = Matrix.Scale(1 / 25, 4)
        room.parent = hook[0]
        room.matrix_parent_inverse = Matrix.Scale(1 / SMALLEST, 4) @ Matrix.Translation((-bench.HOME[0] * SCALE, 0, 0))

    race.laid = laid
    try:
        race.scene_of("desk", f, sys.argv[1], Path(sys.argv[2]))
    finally:
        race.glow, race.laid = old, first
    image = next(n for n in bpy.data.materials["blueprint"].node_tree.nodes if n.type == "TEX_IMAGE")
    image.image = bpy.data.images.load(bench.drawn())
    image.image.colorspace_settings.name = "Non-Color"
    hook = hook[0]
    bpy.context.scene.cycles.transparent_max_bounces = 64
    sun = world(f, hook)
    drawing(f, hook)
    room = bpy.data.objects["room"]
    for o in bpy.data.objects:  # before the roll has passed nobody may see that there is a room
        if o != room and under(o, room):
            o.hide_render = f < GONE
    bpy.data.objects["sheet"].hide_render = True  # ours is rolled up
    bpy.data.objects["top"].hide_render = f < GONE
    his = [o for o in bpy.data.objects if o.type == "MESH" and under(o, bpy.data.objects["from the sky"])]
    if f < LONG - 30:  # only an arm comes out of the clouds; who it belongs to one learns at the desk
        for o in his:
            only_arm(o)
    for look in {s.material for o in his for s in o.material_slots if s.material}:
        cut_by(look, "person", f)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    sky = bpy.data.objects["from the sky"]
    sky.rotation_mode = "QUATERNION"
    for part in (-0.5, -0.25, 0.0, 0.25, 0.5):
        now, key = f + part * 0.5, 1 + part * 0.5
        hook.location, hook.scale = (bench.HOME[0] * SCALE, 0, 0), (scale(now),) * 3
        hook.keyframe_insert("location", frame=key)
        hook.keyframe_insert("scale", frame=key)
        place, turned, _ = descends(now).decompose()
        turned.make_compatible(sky.rotation_quaternion)
        sky.location, sky.rotation_quaternion = place, turned
        sky.keyframe_insert("location", frame=key)
        sky.keyframe_insert("rotation_quaternion", frame=key)
    dim = 1 - soft(f, 90, LONG - 8)
    background = bpy.context.scene.world.node_tree.nodes["Background"]
    background.inputs[1].default_value = background.inputs[1].default_value * (0.03 + 0.97 * dim)
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.name.startswith("sun"):
            o.data.energy *= dim
    lights(f, 1 - light)
    clouds(f, sun)
    bpy.context.scene.frame_set(1)
    return sun


def push(f: float) -> float:
    """How hard the air is pressed down by a hand of twenty metres: it grows as the hand falls, and ends when it stands still."""
    return soft(f, 36, 53) * (1 - 0.75 * soft(f, 56, 68)) + 0.8 * soft(f, 68, 82)


def leaning(f: float, o) -> None:
    """The trees bow away from it, the near ones first, and swing."""
    turn = o.data.attributes.get("turn")
    if turn is None or not len(o.data.vertices):
        return
    from mathutils import Quaternion

    for k, (v, t) in enumerate(zip(o.data.vertices, turn.data, strict=True)):
        flat = Vector((v.co.x, v.co.y, 0))
        far = flat.length
        if far > 400 or far < 1:
            continue
        late = far / 14.0  # the gust runs over the land
        angle = math.radians(13) * push(f - late) * math.exp(-far / 160) * (1 + 0.28 * math.sin(f * 0.55 + 1.7 * k))
        lean = Quaternion(Vector((0, 0, 1)).cross(flat.normalized()), angle) @ Quaternion((0, 0, 1), t.vector[2])
        t.vector = lean.to_euler("XYZ")


def jumps(f: float) -> None:
    """The water on the road leaps when it lands: thousands of drops, straight up, all at the same moment, and down again."""
    t = (f - LANDS) / 24
    if t < 0 or t > 0.8:
        return
    pick, n = np.random.default_rng(44), 5200
    far, a = 1.2 + 15 * pick.random(n) ** 0.7, pick.uniform(0, math.tau, n)
    late = far / 60  # the knock runs through the ground
    speed = pick.gamma(3.0, 0.80, n) * np.exp(-far / 13)
    s = np.maximum(0, t - late)
    z = speed * s - 4.9 * s * s
    ok = (s > 0) & (z > 0.004)
    lean = pick.normal(0, 0.12, (n, 2)) * speed[:, None]
    p = np.stack([1.5 + far * np.cos(a) + lean[:, 0] * s, far * np.sin(a) + lean[:, 1] * s, z], -1)[ok]
    u = np.stack([lean[:, 0], lean[:, 1], speed - 9.8 * s], -1)[ok] / 24
    if not len(p):
        return
    cloud = bpy.data.pointclouds.new("leap")
    cloud.resize(len(p))
    for name, kind, key, value in (("position", "FLOAT_VECTOR", "vector", p), ("radius", "FLOAT", "value", pick.lognormal(0, 0.45, len(p)) * 0.0085), ("velocity", "FLOAT_VECTOR", "vector", u)):
        (cloud.attributes.get(name) or cloud.attributes.new(name, kind, "POINT")).data.foreach_set(key, np.asarray(value, np.float32).ravel())
    cloud.materials.append(lap.drop_look(0.5, 1.5))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("leap", cloud))


def birds(f: float) -> None:
    """They feel it before we do. Small black birds out of the trees: everybody knows how large a crow is."""
    age = (f - COMES - 2) / 24
    if age <= 0 or f > PASSES:
        return
    pick, rows, faces = np.random.default_rng(12), [], []
    for _ in range(34):
        late = pick.exponential(0.28)
        t = age - late
        start = np.array((pick.normal(30, 15), pick.normal(50, 9), pick.uniform(3, 7)))
        way = np.array((pick.normal(-5.0, 4.0), pick.normal(-1.5, 2.5), pick.uniform(4.0, 7.5)))
        flap, size = pick.uniform(7, 10), pick.uniform(0.38, 0.52)
        if t <= 0:
            continue
        p = start + way * (t - 0.25 * (1 - math.exp(-t / 0.25))) + np.array((0.5 * math.sin(3 * t + late * 9), 0, 0.3 * math.sin(5 * t)))
        ahead = Vector(way).normalized()
        side = ahead.cross(Vector((0, 0, 1))).normalized()
        up, lift = side.cross(ahead), 0.75 * math.sin(math.tau * flap * t)
        at, n = Vector(p), len(rows)
        tip = lambda s: at + side * (s * size * math.cos(lift)) + up * (size * math.sin(lift)) - ahead * 0.10  # noqa: E731, B023
        rows += [tuple(at + ahead * 0.20), tuple(at - ahead * 0.22), tuple(tip(1)), tuple(tip(-1))]
        faces += [(n, n + 1, n + 2), (n, n + 3, n + 1)]
    if rows:
        mesh = bpy.data.meshes.new("birds")
        mesh.from_pydata(rows, [], faces)
        mesh.materials.append(lap.plain("crow", (0.006, 0.006, 0.007), 0.7))
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("birds", mesh))


def only_arm(o) -> None:
    """Of the person only the right arm and its glove."""
    if o.name.startswith("man.glove.R"):
        return
    names = [g.name for g in o.vertex_groups]
    arm = {i for i, n in enumerate(names) if n.endswith((".R", "_R", "_r", ".r")) and any(w in n.lower() for w in ("arm", "elbow", "wrist", "hand", "sleeve", "cuff"))}
    if not o.name.startswith("man.suit") or not arm:
        o.hide_render = True
        return
    keep = [v.index for v in o.data.vertices if v.groups and sum(g.weight for g in v.groups if g.group in arm) > 0.86 * sum(g.weight for g in v.groups)]  # no torn cloth of the armpit
    o.vertex_groups.new(name="arm only").add(keep, 1.0, "REPLACE")
    m = o.modifiers.new("arm only", "MASK")
    m.vertex_group, m.threshold = "arm only", 0.5
    o.visible_shadow = False  # the edge of the cut would throw a saw on the paper
    o.modifiers.move(len(o.modifiers) - 1, 0)


def under(o, top) -> bool:
    while o is not None:
        if o == top:
            return True
        o = o.parent
    return False


def lights(f: float, much: float) -> None:
    """What opens over the car when the clouds do: the lamp of the desk, which nobody knows yet."""
    opened = soft(f, COMES - 6, COMES + 22) * much
    o = race.lamp((60, 260, 620), (60, 0, high(f)), (150, 150), 26 * opened, (1.0, 0.80, 0.54))
    o.visible_glossy = False
    race.lamp((40, -190, 210), (60, 0, high(f) + 20), (320, 130), 3.0 * much, (1.0, 0.76, 0.46), only=True, hard=1)
    alone = much * (1 - 0.6 * soft(f, 40, 60))  # alone on the road it is the only thing that the last sun still finds: from behind, low, on the side away from us
    race.lamp((260, 210, 46), (70, 0, high(f) + 24), (240, 34), 22.0 * alone, (1.0, 0.60, 0.26), only=True)
    race.lamp((30, -230, 120), (70, 0, high(f) + 24), (330, 60), 24.0 * alone, (1.0, 0.70, 0.38), only=True)
    race.lamp((-260, -60, 90), (0, 0, high(f) + 20), (90, 120), 3.0 * much, (0.62, 0.76, 1.0), only=True)
    race.lamp((-120, -300, 150), (70, 0, high(f) + 60), (160, 160), 4.0 * opened, (1.0, 0.86, 0.68)).visible_glossy = False


def clouds(f: float, sun) -> None:
    """Parcels of cloud round the arm and at the roll, written beside the picture: `air3.py` puts them in by their depth."""
    pick = np.random.default_rng(91)
    n = 900
    come = descends(f)
    arm = [come @ Vector((race.GRIP[0] / 1000 + 0.05, 0.16 + 0.040 * k, race.GRIP[2] / 1000 + high(f) / 1000 + 0.10 + 0.035 * k)) * 25 for k in range(2, 13)]
    fade = 1 - soft(f, LONG - 30, LONG - 8)
    rows = []
    for _ in range(n):
        a = arm[int(pick.integers(len(arm)))] if _ % 2 else arm[int(pick.integers(5, len(arm)))]
        drift = pick.normal(size=3) * (7.5, 4.0, 2.6)
        p = Vector(a) + Vector((drift[0], drift[1], drift[2])) + Vector((0.02 * f, 0, 0))
        rows.append((*p, pick.uniform(1.4, 4.2), (0.05 + 0.10 * (_ % 2)) * fade * pick.uniform(0.4, 1)))
    if ROLLS < f < GONE:  # the roll pushes air and water before it
        y = front(f)
        for _ in range(260):
            rows.append((pick.uniform(-70, 70), y - pick.uniform(1.5, 6) * 1.3, pick.uniform(0.2, 2.2), pick.uniform(0.9, 2.4), 0.30 * pick.uniform(0.3, 1)))
    if LANDS <= f < PASSES:  # and water is blown off the road, flat, in a ring
        r = (f - LANDS) * 0.75 + 2.2
        strong = min(1.0, r / 5) * math.exp(-(f - LANDS) / 8)
        for _ in range(420):
            a, wide = pick.uniform(0, math.tau), r * pick.uniform(0.75, 1.1)
            rows.append((1.5 + wide * math.cos(a), wide * math.sin(a), pick.uniform(0.05, 0.5), pick.uniform(0.35, 0.9), 0.048 * strong * pick.uniform(0.3, 1)))
    take.BESIDE["mist"] = np.array(rows, np.float32)
    take.BESIDE["sun"] = np.array(sun)


def main() -> None:
    a, wanted = take.asked()
    for name, f in wanted:
        file = a.out.resolve() / f"{name}.png"
        if a.run and file.exists():
            continue
        begun = time.time()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        take.BESIDE.clear()
        build(f)
        take.picture(file, a.wide, a.samples, f)
        print(f"{a.shot} at {f:g}: {time.time() - begun:.1f} s in all", flush=True)


if __name__ == "__main__":
    land.FOLDER[0] = Path(sys.argv[1]).resolve().parent
    main()
