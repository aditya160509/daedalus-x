"""The scenes of December, told anew for version 3: their programs build them, here they get new time, new light, a new lens.

python apps/team/cinema/again.py <car.npz> <art folder> <out folder> <shot> [--at .5 | --run COUNT FIRST LAST EVERY]
"""

import math
import sys
import time

import bpy
import kit
import numpy as np
import take
from kit import GLINTS
from mathutils import Matrix, Vector

WATCH = ("click", "tick", "heart", "names", "teeth", "anchor", "balance", "train", "flight")


def along(f: float, *stops: tuple[float, float]) -> float:
    """From a picture of version 3 to one of December, by straight pieces between `stops`."""
    new, old = zip(*stops, strict=True)
    if f > new[-1]:
        return old[-1] + (f - new[-1]) * (old[-1] - old[-2]) / (new[-1] - new[-2])
    return float(np.interp(f, new, old))


FALLS, WRITES = 46, 162  # the point is down; the last letter stands


def pace(u: float) -> float:
    """How far the sentence is after the share `u` of the time. A hand is slow in the bends and quick in the strokes, and between
    two words it travels; the old clock gave each dot of the line the same time, and that was what felt rough."""
    import quill

    d = np.hypot(*np.diff(quill.PEN, axis=0).T)
    w = (d / np.median(d)) ** 0.62 + 0.25
    hand = np.hanning(31)
    w = np.convolve(np.pad(w, 15, "edge"), hand / hand.sum(), "valid")
    t = np.r_[0, np.cumsum(w)]
    u = min(1.0, max(0.0, u))
    u = u + 0.035 * math.sin(2 * math.pi * u) * -1  # it begins and ends without haste
    return float(np.interp(u, t / t[-1], np.linspace(0, 1, len(t))))


def feather(f: float) -> None:
    """It falls slowly, writes in one calm breath, lifts off, and it is dark. No line runs away from the last word."""
    import quill

    old = along(f, (0, 10), (FALLS, quill.FALL)) if f < FALLS else quill.FALL + (quill.WRITE - quill.FALL) * pace((f - FALLS) / (WRITES - FALLS)) if f < WRITES else quill.WRITE + 13 * take.smooth(f, WRITES, WRITES + 22)
    first = quill.eye
    try:
        quill.eye = lambda g: wide(first, g, old)
        quill.build(old)
    finally:
        quill.eye = first
    for o in bpy.data.objects:  # less metal, more feather
        for slot in getattr(o, "material_slots", ()):
            tree = slot.material.node_tree if slot.material else None
            for n in tree.nodes if tree and o.parent else ():
                if n.type == "BSDF_PRINCIPLED" and not n.inputs["Metallic"].links:
                    n.inputs["Metallic"].default_value = min(0.5, n.inputs["Metallic"].default_value)


def wide(first, g: float, old: float):
    """Their lens, but it draws back before the second word, so that no word is ever cut off."""
    where, look, lens, sharp = first(g)
    late = first(200)
    u = min(1.0, max(0.0, (g - 62) / 80))
    u = u * u * (3 - 2 * u)
    return where.lerp(late[0], u), look.lerp(late[1], u), lens, sharp


def into(f: float) -> None:
    """The last metre at the wheel. It begins where time stopped, and the evening goes out round it."""
    import dusk
    import land
    import parts

    land.FOLDER[0] = take.Path(sys.argv[1]).resolve().parent
    old, scale = f * 23 / 39, 23 / 39
    take.whole_car(sys.argv[1], take.Path(sys.argv[2]))
    dark = take.smooth(f, 2, 30)
    dusk.grid_scene(0.0, 1 - 0.97 * dark)
    way = dusk.lap_stand()
    before = set(bpy.data.objects)
    parts.into(old)
    for o in set(bpy.data.objects) - before:  # its lamps were made for a car that stands in the middle of the world
        o.matrix_world = way @ Matrix.LocRotScale(o.location, o.rotation_euler, None)

    def eye(now):
        where, look, lens, stop, focus = parts.eye_into(now * scale)
        return dusk.on_grid(where), dusk.on_grid(look), lens, stop, dusk.on_grid(focus)

    def moves(now):
        out = {}
        for name, (off, spin) in parts.pose("into", now * scale).items():
            out[name] = way @ Matrix.Translation(off * kit.SCALE) @ spin.to_matrix().to_4x4()
        return out

    take.expose(eye, moves, f, 0.5, 9, 0.0004)


def watch(shot: str, f: float) -> None:
    """Built by `works.py`. The names get a low light from the side, so that every cut has a dark wall."""
    import works

    whose, theirs, first, count = works.PLAN[shot]
    old = f * (count - 1) / (take.LONG[shot] - 1) if shot == "names" else f
    kept, sys.argv = sys.argv, sys.argv[:1]  # their files read the command line too
    try:
        {"leon": works.leon, "nvidia": works.nvidia, "graver": works.graver}[whose](theirs, first + old)
    finally:
        sys.argv = kept
    if shot == "names":
        strips = [o for o in bpy.data.objects if o.name.startswith("strip")]
        for o, much in zip(strips, (0.40, 0.30, 0.55, 0.75), strict=False):
            o.data.energy *= much
            o.data.size, o.data.size_y = o.data.size * 1.6, o.data.size_y * 1.3
        for m in bpy.data.materials:  # the wall of a cut is in its own shade
            if "edge" in m.name.lower() or "honey" in m.name.lower() or "filet" in m.name.lower():
                for n in m.node_tree.nodes:
                    if n.type == "BSDF_PRINCIPLED":
                        for link in list(n.inputs["Base Color"].links):
                            m.node_tree.links.remove(link)
                        n.inputs["Base Color"].default_value = (0.20, 0.105, 0.030, 1)
                        for link in list(n.inputs["Roughness"].links):
                            m.node_tree.links.remove(link)
                        n.inputs["Roughness"].default_value = 0.42
        bpy.context.scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.030, 0.028, 0.027, 1)


def old_race(shot: str, theirs: str, old: float) -> None:
    import race

    race.GLINTS.clear()
    race.scene_of(theirs, old, sys.argv[1], take.Path(sys.argv[2]))
    race.shoot.world(0.010)
    world = bpy.context.scene.world.node_tree
    for n in world.nodes:  # a grey night: blue light in every puddle was the first thing that said "computer"
        if n.type == "BACKGROUND" and n.inputs[0].default_value[2] > 0.5:
            n.inputs[0].default_value = (0.42, 0.52, 0.70, 1)


def evening(shot: str, place: float, gain: float, sun: float, seconds=52.0) -> None:
    """The real sky of the race behind a scene that December built in the dark."""
    import dusk
    import land

    land.FOLDER[0] = take.Path(sys.argv[1]).resolve().parent
    at, way, _ = land.track(np.array(place))
    spot = land.Spot(float(at[0]), float(at[1]), math.degrees(math.atan2(way[0], way[1])))
    dusk.sky(shot, spot, seconds, gain=1.7 * gain)
    for o in bpy.data.objects:
        if o.name.startswith("sun") and o.type == "LIGHT":
            o.data.energy *= sun


def truss(race) -> None:
    """The lamps hang under a steel bridge over the whole track, as on a real grid, not in a frame on two legs."""
    for o in list(bpy.data.objects):
        if o.type != "MESH" or not o.name.startswith(("box", "pipe")):
            continue
        at, size = o.location / kit.SCALE, o.dimensions / kit.SCALE
        if abs(at.x - race.GANTRY) < 30 and (abs(abs(at.y) - 96) < 3 or (o.name.startswith("pipe") and at.z < 42)):
            bpy.data.objects.remove(o)
        elif size.y > 150 and abs(at.x - race.GANTRY) < 30:
            o.scale.y *= 1.05
    steel, rust = kit.metal.painted(), kit.metal.steel()
    x, low, high = race.GANTRY - 12, 88.0, 112.0
    for dx in (-9, 9):
        for z in (low, high):
            take.tube((x + dx, -420, z), (x + dx, 420, z), 1.7, steel)
        for k in range(-21, 21):
            a, b = (low, high) if k % 2 else (high, low)
            take.tube((x + dx, 20 * k, a), (x + dx, 20 * (k + 1), b), 0.8, steel)
    for k in range(-21, 22):
        for z in (low, high):
            take.tube((x - 9, 20 * k, z), (x + 9, 20 * k, z), 0.7, steel)
    for y in (-72, -24, 24, 72):  # what the box hangs on, each with its bolts
        take.box((x - 2, y - 2.2, 83), (x + 3, y + 2.2, low + 1), rust)
        take.tube((x + 3, y, 86), (x + 4.2, y, 86), 0.8, rust)
    for k, y in enumerate((-60, 8, 47)):  # cables, none of them straight
        rows = [(x + 9, y + 90 * u + 2 * math.sin(9 * u + k), low - 1.5 - 5 * math.sin(math.pi * u)) for u in np.linspace(0, 1, 12)]
        for a, b in zip(rows[:-1], rows[1:], strict=True):
            take.tube(a, b, 0.35, kit.plain("cable", (0.01, 0.01, 0.01), 0.5))


def lights(f: float) -> None:
    """Five lamps, now from left to right, on the beats of the clock, a little farther away, the red light on a wet road."""
    import race

    race.FIRST, race.OUT, race.FROM_LEFT[0] = 16, 115, True
    near = race.eye_lamps

    def eye(g):
        (x, y, z), look, lens, stop, focus = near(g * 0.85)
        return (race.GANTRY + (x - race.GANTRY) * 1.17, -y * 0.8, z - 5), (look[0], -look[1] * 0.6, look[2] - 4), lens, stop, (focus[0], -focus[1], focus[2])

    race.EYE["lamps"] = eye
    old_race("lights", "lamps", f)
    evening("day", 20, 0.55, 0.0)
    for o in bpy.data.objects:
        if o.name.startswith("Plane"):
            o.data.materials[0] = take.metal.floor(True)
    truss(race)
    on = sum(f >= 16 + k * race.BEAT for k in range(5)) * (f < 115)
    if on:  # it lies on the wet road, and on everything else
        o = race.lamp((race.GANTRY + 40, 0, 92), (race.GANTRY + 150, 0, 0), (170, 30), 7.0 * on, (1.0, 0.045, 0.018))
        o.visible_glossy = False


def wings(f: float) -> None:
    """Single drops hang in the sun behind the car. Each pulls out into a thread; the threads are the lines of the wind."""
    import race

    old = along(f, (0, 44), (45, 78), (148, race.TING), (164, race.HOLD))
    old_race("wings", "wind", old)
    for o in bpy.data.objects:  # tubes under a roof that is not there
        if o.type == "MESH" and any(s.material and s.material.name.startswith("shine") for s in o.material_slots):
            o.hide_render = True
    afterglow(1 - (1 - GLOW) * take.smooth(f, 4, 70), 0.5 * (1 - take.smooth(f, 4, 52)) + 0.02)  # the sun sets while the wind begins, its sky stays
    left = 1 - min(1.0, f / 46)
    if left > 0:
        pick = np.random.default_rng(61)
        eye = Vector(race.EYE["wind"](old)[0])
        x0 = race.take(old)["x"]
        gold = kit.plain("gold drop", (1.0, 0.62, 0.24), 0.05, metallic=0.9, glow=2.2)
        rows, faces = [], []
        for _ in range(520):
            p = Vector((x0 + pick.uniform(60, 420), pick.normal(0, 46), 4 + 46 * pick.random() ** 1.3))
            if (p - eye).length < 26:
                continue
            out = min(1.0, max(0.0, (f - pick.uniform(4, 22)) / 20))
            long, r = 0.6 + 62 * out * out * pick.random(), pick.uniform(0.10, 0.42) * (1 - 0.75 * out) * (0.3 + 0.7 * left)
            way = Vector((1, 0.10 * pick.normal(), 0.05 * pick.normal())).normalized()
            side = way.cross(Vector((0, 0, 1))).normalized()
            up, first = side.cross(way), len(rows)
            rows += [p - way * r, *(p + (side * math.cos(a) + up * math.sin(a)) * r for a in np.linspace(0, math.tau, 6, endpoint=False)), p + way * long]
            faces += [(first, first + 1 + (k + 1) % 6, first + 1 + k) for k in range(6)] + [(first + 7, first + 1 + k, first + 1 + (k + 1) % 6) for k in range(6)]
        o = take.mesh("threads", [tuple(p) for p in rows], faces, gold)
        o.data.shade_smooth()


GLOW = 0.20  # of the evening sky of the race: deep enough that gold is the brightest thing before it


def afterglow(gain: float, sun: float) -> None:
    """The red sky of the last shot of the race behind wings and crest, and in the wet road under them."""
    evening("race_j", 4700.0, gain, sun, 60.0)


TOUCHES, LASTS = 128, 156  # the feather meets its own picture; the last picture of the film


def last(f: float) -> None:
    """The end. The evening of the race over still water, and one feather that takes its time. It sinks from side to side, as
    the first one did, meets its mirror, one ring goes out from it, and the light goes."""
    import quill

    evening("race_j", 4700.0, 0.62, 0.55, 60.0)
    lamp = next(o for o in bpy.data.objects if o.type == "LIGHT" and o.name.startswith("sun"))
    way = lamp.matrix_world.to_3x3() @ Vector((0, 0, 1)) if lamp.matrix_world.to_3x3() != Matrix.Identity(3) else lamp.rotation_euler.to_matrix() @ Vector((0, 0, 1))
    a = math.atan2(way.y, way.x) + math.radians(13)  # the sun stands left of the middle
    go = Vector((math.cos(a), math.sin(a), 0))
    right = Vector((go.y, -go.x, 0))

    def pose(g):
        u = min(1.0, max(0.0, g / TOUCHES))
        left = 1 - u
        swing = math.sin(2 * math.pi * (2.35 * u + 0.12)) * (0.35 + 0.65 * left) * min(1.0, 6 * left)
        fast = math.cos(2 * math.pi * (2.35 * u + 0.12)) * (0.35 + 0.65 * left) * min(1.0, 6 * left)
        p = right * (0.55 * swing + 0.10) + Vector((0, 0, 0.035 + 2.75 * left**1.05 + 0.13 * swing * swing * min(1, 3 * left)))
        lie = (right * (0.97 * math.cos(0.5 * left)) + go * (-0.25 - 0.3 * left) + Vector((0, 0, 0.05 + 0.50 * swing))).normalized()
        face = (Vector((0, 0, 0.55)) - go * (0.75 * min(1.0, 4 * left) + 0.05) + right * 0.35 * fast).normalized()
        turn = quill.held(lie, face)
        return p - turn @ Vector((quill.LONG * 0.45, 0, 0)), turn

    def eye(g):
        v = take.smooth(g, 0, LASTS)
        where = -go * (7.4 - 1.5 * v) + Vector((0, 0, 1.25 - 0.62 * v))
        return where, Vector((0, 0, 1.52 - 0.92 * v))

    home = bpy.data.objects.new("feather", None)
    bpy.context.scene.collection.objects.link(home)
    quill.feather(home, 0.55 * (1 - take.smooth(f, TOUCHES - 20, TOUCHES)))
    p = take.metal.Paint("still water")
    p.place = p.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    x, y, _ = p.node("SeparateXYZ", p.place).outputs
    r = p.math("SQRT", p.math("ADD", p.math("MULTIPLY", x, x), p.math("MULTIPLY", y, y)))
    calm = p.node("TexNoise", p.node("VectorMath", p.place, (0.55, 0.55, 0), operation="MULTIPLY").outputs[0])
    calm.inputs["Detail"].default_value = 3
    breath = p.relief(calm.outputs[0], 0.010, 0.35)
    gone = f - TOUCHES
    if gone > 0:
        front = 0.25 + gone * 0.085
        ring = p.math("MULTIPLY", p.math("SINE", p.math("MULTIPLY", p.math("SUBTRACT", r, front), 21.0)), p.between(p.math("ABSOLUTE", p.math("SUBTRACT", r, front - 0.35)), 0.05, 0.75, 1, 0))
        breath = p.relief(ring, 0.011 / (1 + 0.05 * gone), 0.6, breath)
    look = p.finish(Base_Color=(0.006, 0.008, 0.012), Roughness=0.02, Specular_IOR_Level=0.8, Normal=breath)
    bpy.ops.mesh.primitive_plane_add(size=24000)
    bpy.context.object.data.materials.append(look)
    lights = bpy.data.lights.new("rim", "AREA")  # the last of the sun on its edge, and a little of the sky from our side
    for name, at, size, watts, colour in (("rim", go * 3.5 - right * 2.2 + Vector((0, 0, 3.6)), 1.4, 1300, (1.0, 0.62, 0.30)), ("front", -go * 4.5 + right * 3 + Vector((0, 0, 3.4)), 2.4, 900, (1.0, 0.78, 0.52))):
        lights = bpy.data.lights.new(name, "AREA")
        lights.size, lights.energy, lights.color = size, watts, colour
        o = bpy.data.objects.new(name, lights)
        o.location, o.rotation_mode = at, "QUATERNION"
        o.rotation_quaternion = (Vector((0, 0, 1.3)) - at).to_track_quat("-Z", "Y")
        o.visible_glossy = False
        bpy.context.scene.collection.objects.link(o)
    data = bpy.data.cameras.new("camera")
    camera = bpy.data.objects.new("camera", data)
    scene = bpy.context.scene
    scene.collection.objects.link(camera)
    scene.camera = camera
    home.rotation_mode = camera.rotation_mode = "QUATERNION"
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    for part in (-0.25, 0.0, 0.25):
        now, key = f + part, 1 + part
        q, turn = pose(now)
        for o, where, way_ in ((home, q, turn.to_quaternion()), (camera, eye(now)[0], (eye(now)[1] - eye(now)[0]).to_track_quat("-Z", "Y"))):
            way_.make_compatible(o.rotation_quaternion)
            o.location, o.rotation_quaternion = where, way_
            o.keyframe_insert("location", frame=key)
            o.keyframe_insert("rotation_quaternion", frame=key)
    scene.render.use_motion_blur, scene.render.motion_blur_shutter, scene.render.motion_blur_position = True, 0.5, "CENTER"
    scene.frame_set(1)
    data.lens, data.clip_start, data.clip_end = 50, 0.05, 30000
    data.dof.use_dof, data.dof.aperture_blades = True, 9
    data.dof.aperture_fstop, data.dof.focus_distance = 0.75, (Vector((0, 0, 1.0)) - eye(f)[0]).length


def crest(f: float) -> None:
    """The car has become the crest. Nothing else. The five names come together and stand for two and a half seconds.

    One name, one feather, one beat: the eye can read each before the next comes."""
    import race

    race.WHEN[:] = [14 + 16.5 * k for k in range(5)]
    old_race("crest", "five", f)
    afterglow(GLOW, 0.02)


def built(shot: str, f: float) -> None:
    """December's hall, which Aditya wants back: the gear is our wheel, it lets go of us, all parts hang over a wet floor, five
    hits, and the gas that clicks. Staging and time are `parts.py`, untouched; car, rubber, floor, lens and film are of today."""
    import parts
    from works import cycles  # noqa: F401

    theirs = shot[2:]
    parts.kit.FALLEN[0] = 0.0
    take.whole_car(sys.argv[1], take.Path(sys.argv[2]))
    bpy.ops.mesh.primitive_plane_add(size=120)
    bpy.context.object.data.materials.append(wet_hall())
    if theirs == "lock":  # a line on the bottle, a line on the car: they meet
        red = kit.plain("sign", (0.75, 0.03, 0.02), 0.4)
        for word, inner, outer, x in (("notch", 1.2, 3.0, 149.35), ("sign", 11.6, 14.6, 148.9)):
            before = set(bpy.data.objects)
            kit.tube((x - kit.MIDDLE, 0, kit.BORE + inner), (x - kit.MIDDLE, 0, kit.BORE + outer), 0.22, red)
            o = (set(bpy.data.objects) - before).pop()
            bpy.context.collection.objects.unlink(o)
            kit.group("car").objects.link(o)
            o.name = word
            o["middle"] = [x, 0, kit.BORE]
        bpy.context.view_layer.update()
    for o in kit.group("car").objects:
        o["home"] = list(o.location)
    parts.SHOTS[{"open": "open"}.get(theirs, theirs)](f)
    if theirs in ("open", "close"):
        import tunnel

        if tunnel.nvidia_hall(kit.plain("hall wall", (0.02, 0.02, 0.022), 0.6)):  # the same hall in which the wind wakes up later
            for x in (-420, 120, 620):
                o = take.lamp((x, 60, 540), (x + 40, -40, 0), (260, 260), 2.2, (0.56, 0.72, 1.0))
                o.data.spread, o.visible_camera, o.visible_glossy = math.radians(70), False, False
            for k in range(7):
                for side in (-1, 1):
                    take.lamp((-640 + 190 * k, side * 300, 8), (-630 + 190 * k, side * 350, 220), (30, 10), 5.5, (1.0, 0.62, 0.34)).visible_camera = False
        now = (f + (0 if theirs == "open" else 33)) / 121
        slides = -420 + 940 * take.smooth(now, 0.05, 0.95)
        take.lamp((slides, -60, 300), (slides * 0.35 + 30, 0, 30), (250, 420), 5.0, (1.0, 0.86, 0.66), only=True, hard=1)  # as large as a wall: what it does to metal is a line that runs
    parts.shoot.world(0.010)
    for n in bpy.context.scene.world.node_tree.nodes:  # no blue in every puddle
        if n.type == "BACKGROUND" and n.inputs[0].default_value[2] > 0.5:
            n.inputs[0].default_value = (0.42, 0.52, 0.70, 1)

    def moves(now):
        return {name: Matrix.Translation(off * kit.SCALE) @ spin.to_matrix().to_4x4() for name, (off, spin) in parts.pose(theirs, now).items()}

    take.expose(parts.EYE[theirs], moves, f, parts.SHUTTER.get(theirs, 0.5), 9, 0.0)


def wet_hall():
    """Poured concrete after rain: worn, with joints, stains and shallow water that is a mirror only where it stands."""
    p = take.metal.Paint("hall floor")
    x, y, _ = p.node("SeparateXYZ", p.place).outputs
    lake, cloud, fine = p.noise(1.35, detail=5), p.noise(0.35, detail=8), p.noise(0.018, detail=6)
    water = p.between(p.math("ADD", lake, p.math("MULTIPLY", p.math("SUBTRACT", fine, 0.5), 0.05)), 0.485, 0.515, 0, 1)
    damp = p.between(lake, 0.40, 0.49, 0, 1)
    joint = 0.0
    for a in (x, y):
        cell = p.math("ABSOLUTE", p.math("SUBTRACT", p.math("FRACT", p.math("ADD", p.math("DIVIDE", a, 3.1), 0.37)), 0.5))
        joint = p.math("MAXIMUM", joint, p.between(cell, 0.4975, 0.4985, 0, 1))
    grey = p.mix(p.between(cloud, 0.3, 0.72, 0, 1), (0.060, 0.058, 0.056), (0.026, 0.025, 0.025))
    grey = p.mix(p.math("MULTIPLY", p.between(fine, 0.45, 0.75, 0, 1), 0.35), grey, (0.095, 0.090, 0.084))
    grey = p.mix(p.math("MULTIPLY", damp, 0.65), grey, (0.014, 0.0135, 0.013))
    grey = p.mix(joint, grey, (0.006, 0.006, 0.006))
    rough = p.mix(water, p.mix(damp, p.between(cloud, 0.3, 0.7, 0.34, 0.55), 0.22), 0.035)
    stones = p.relief(fine, 0.004, 0.5, p.relief(cloud, 0.010, 0.25))
    ripples = p.relief(p.noise(0.22, detail=2), 0.0006, 0.25)
    body = p.node("MixRGB", water, stones, ripples).outputs[0]
    return p.finish(Base_Color=grey, Roughness=rough, Normal=body, Specular_IOR_Level=0.5)


SHOTS = {"p_open": None, "p_close": None, "p_lock": None, "feather": feather, "into": into, "lights": lights, "wings": wings, "crest": crest, "last": last}


def main() -> None:
    a, wanted = take.asked()
    for name, f in wanted:
        file = a.out.resolve() / f"{name}.png"
        if a.run and file.exists():
            continue
        begun = time.time()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        GLINTS.clear()
        take.BESIDE.clear()
        take.metal.FAR[0], take.metal.WET[0] = True, 0.0
        if a.shot.startswith("p_"):
            built(a.shot, f)
        elif a.shot in SHOTS:
            SHOTS[a.shot](f)
        else:
            watch(a.shot, f)
        take.picture(file, a.wide, a.samples, f)
        print(f"{a.shot} at {f:g}: {time.time() - begun:.1f} s in all", flush=True)


if __name__ == "__main__":
    main()
