"""Film B, inside the wheel. Leon Lin's shots and NVIDIA's watch, run as they are and rendered in Cycles.

`leon/` holds three files of Escapement (MIT), `nvidia/` six of The Watchmaker (Apache 2.0): see licenses/.
They are changed only where a comment says "Garuda". What is ours is done to the scene after they built it:
the gold, the light, the words, the picture's shape.

python apps/team/cinema/works.py <car.npz> <art folder> <out folder> <shot> [--at .5 | --run COUNT FIRST LAST EVERY]
"""

import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE / "leon"), str(HERE / "nvidia")]

# Our shot: whose, his shot, the first of his frames, how many we take.
PLAN = {
    "click": ("nvidia", "click", 0, 20),
    "tick": ("nvidia", "tick", 0, 14),
    "heart": ("nvidia", "heart", 0, 40),
    "names": ("graver", "names", 0, 82),
    "teeth": ("leon", "1A", 13, 24),
    "train": ("leon", "1D", 11, 12),
    "flight": ("leon", "1E", 15, 48),
}


def leon(shot: str, frame: float) -> None:
    """Builds one of his shots and stands it at a frame. His fog is made for a game engine and stays out."""
    import act1_gears
    import act1_kit
    import common

    nothing = lambda *a, **k: None  # noqa: E731
    for module in (common, act1_gears):
        module.add_world_fog = nothing
        module.compositor = nothing
    for name in ("haze", "haze_glow", "haze_window", "vol", "vol_only", "dof_settings"):
        setattr(act1_kit, name, nothing)
    act1_gears.hash = lambda s: sum(map(ord, s))  # Python's own differs from machine to machine
    act1_gears.SHOTS[shot]()
    scene = bpy.context.scene
    bpy.app.handlers.frame_change_pre.clear()
    scene.render.use_compositing = False
    scene.frame_set(int(frame), subframe=frame % 1)


WHEEL = 2 * 11.7 / 0.95 * 2.35 * 0.92  # mm of picture, so that their balance wheel fills it as our tyre does
TICK = 24 * 60 / 87.4 / 2  # frames between two ticks: half a beat of the song
WHITE, WARM, COLD = (1.0, 0.95, 0.88), (1.0, 0.80, 0.58), (0.50, 0.70, 1.0)


def nvidia(shot: str, frame: float) -> None:
    """The movement of The Watchmaker with our words on it, our light and our camera."""
    import base
    import region_heart
    import shot_s3

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    region_heart.build()
    scene = bpy.context.scene
    shot_s3._metals(scene)
    shot_s3._screw_heads(scene)
    root = region_heart.ROOT
    for word in ("Case_axes",):  # their lid, chain and hands: ours is a machine without a case
        for o in list(bpy.data.objects):
            up = o
            while up:
                if word in up.name:
                    o.hide_render = True
                up = up.parent
    # Their watch ticks four times a second. Ours ticks with the song. A tick falls on frame 8 of `tick`.
    # `click` begins on a tick, `tick` has its own, and `heart` goes on from there.
    theirs = base.BEAT_ZERO + 24 + {"click": frame, "tick": frame - 8, "heart": frame + 6}[shot] * base.BEAT_FRAMES / TICK
    scene.frame_set(math.floor(theirs), subframe=theirs % 1)
    bpy.context.view_layer.update()
    place = root.matrix_world.copy()

    def mm(x, y, z=0.0):
        return place @ Vector((x * 0.001, y * 0.001, z * 0.001))

    def strip(where, to, size, watts, colour, seen=False):
        light = bpy.data.lights.new("strip", "AREA")
        light.shape, light.size, light.size_y = "RECTANGLE", size[0] * 0.001, size[1] * 0.001
        light.energy, light.color = watts * power, colour
        light.cycles.max_bounces = 2
        o = bpy.data.objects.new("strip", light)
        o.visible_diffuse = not seen
        scene.collection.objects.link(o)
        o.location = mm(*where)
        o.rotation_euler = (mm(*to) - o.location).to_track_quat("-Z", "Y").to_euler()

    centre = region_heart.B
    if shot == "click":  # our wheel, of a sudden, is their balance wheel: same middle, same size. We go on in
        u = (frame / 19) ** 1.25
        aim, width = (*centre, 13.0), WHEEL + (17.0 - WHEEL) * (1 - (1 - u) ** 1.7)
        tilt, roll, lens, stop, power = (0.09 * u, -0.34 * u), -18 * u, 120, 22, 0.8 * min(1.0, 0.45 + frame / 9)
    elif shot == "tick":  # one tooth, one ruby
        t = frame / 13
        aim, width, tilt, roll = (4.9, -5.9, 10.5), 11.5 - 0.6 * t, (-0.10, -0.34), -12
        lens, stop, power = 150, 40, 0.42
    else:  # the stone in the middle, with our stadium in it; then everything it belongs to
        t = min(1.0, max(0.0, (frame - 13) / 25))
        u = t * t * t * (t * (6 * t - 15) + 10)
        aim = (centre[0] + (5.6 - centre[0]) * u, centre[1] + (-7.0 - centre[1]) * u, 14.2 - 2.6 * u)
        width, power = 15.5 - 0.04 * frame + 61 * u, 0.62 + 0.38 * u
        tilt, roll, lens, stop = (0.10 + 0.03 * u, -0.38 + 0.31 * u), -20 + 2 * u, 120, 26 - 2 * u
    normal = Vector((*tilt, 1.0)).normalized()
    turn = Vector((0, 0, 1)).rotation_difference(normal) @ Quaternion((0, 0, 1), math.radians(roll))
    data = bpy.data.cameras.new("camera")
    camera = bpy.data.objects.new("camera", data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    far = width * lens / 36
    camera.location = mm(*aim) + (place.to_3x3() @ normal).normalized() * far * 0.001
    camera.rotation_euler = (place.to_quaternion() @ turn).to_euler()
    data.lens, data.clip_start = lens, 0.001
    data.dof.use_dof, data.dof.aperture_fstop, data.dof.aperture_blades = True, stop, 9
    data.dof.focus_distance = far * 0.001
    # Slivers of light. The first hangs on a lamp that swings very slowly.
    swing = 6 * math.sin(frame / 19)
    x, y = aim[0], aim[1]
    strip((x + 25 + swing, y + 44, 82), (x, y, 11), (5, 40), 0.030, WARM, True)
    strip((x + 77, y + 25, 30), (x, y, 11), (46, 7), 0.20, COLD)
    strip((x + 11 + swing, y + 67, 100), (x, y, 11), (26, 9), 0.06, WHITE, True)
    strip((x - 72, y - 18, 40), (x, y - 6, 11), (10, 26), 0.05, WARM)
    strip((x - 20, y - 60, 70), (x, y, 11), (50, 16), 0.10, WHITE)
    strip((x + 14, y + 39, 60), (x, y, 11), (20, 4), 0.02, WARM, True)
    if shot == "heart":  # the lights that hang in our stadium, a ring of them, seen only in what is polished
        star = bpy.data.materials.new("star")
        star.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (0.8, 0.9, 1.0, 1)
        star.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 60
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.0024)
        first, pick = bpy.context.object, random.Random(26)
        first.data.materials.append(star)
        for k in range(70):
            a, up = pick.uniform(0, math.tau), pick.uniform(0.30, 0.62)
            o = first if not k else bpy.data.objects.new("star", first.data)
            if k:
                scene.collection.objects.link(o)
            o.location = mm(centre[0] + 95 * math.cos(up) * math.cos(a), centre[1] + 95 * math.cos(up) * math.sin(a), 13 + 95 * math.sin(up))
            o.scale = [pick.lognormvariate(0, 0.45)] * 3
            o.visible_diffuse = o.visible_camera = o.visible_shadow = False
    world = bpy.data.worlds.new("dark")
    scene.world = world
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.013, 0.017, 1)
    scene.render.use_motion_blur, scene.render.motion_blur_shutter = True, 0.12


def letters() -> dict:
    """Their alphabet, and the seven letters it has not, drawn in the same hand."""
    import region_heart as h

    old = h.Garuda_alphabets()
    line = lambda *v: list(zip(v[::2], v[1::2], strict=True))  # noqa: E731
    foot = lambda x, y, d=17: (0.062, line(x - d, y, x + d, y))  # noqa: E731
    left, right = (0.145, line(10, 0, 10, 100)), lambda x: (0.145, line(x, 0, x, 100))
    return old | {
        "J": (50, [(0.145, h.path((34, 100), (34, 30), ((34, -9), (5, -9), (3, 17)), n=14)), foot(34, 100)]),
        "M": (92, [(0.073, line(10, 0, 10, 100)), (0.144, line(9, 100, 46, 6)), (0.076, line(46, 6, 82, 100)), right(82),
                   foot(10, 0), foot(8, 100, 11), foot(82, 0), foot(84, 100, 11)]),
        "H": (78, [left, right(68), (0.074, line(10, 52, 68, 52)), foot(10, 0), foot(10, 100), foot(68, 0), foot(68, 100)]),
        "T": (74, [(0.145, line(37, 100, 37, 0)), (0.078, line(3, 82, 6, 100, 68, 100, 71, 82)), foot(37, 0)]),
        "V": (76, [(0.155, line(4, 100, 39, -2)), (0.080, line(39, -2, 73, 100)), foot(4, 100, 13), foot(73, 100, 13)]),
        "L": (66, [left, (0.084, line(10, 0, 58, 0, 64, 22)), foot(10, 100), foot(10, 0)]),
        "Y": (74, [(0.150, line(4, 100, 37, 48)), (0.080, line(70, 100, 37, 48)), (0.145, line(37, 48, 37, 0)),
                   foot(4, 100, 13), foot(70, 100, 13), foot(37, 0)]),
    }  # fmt: skip


ROW, HIGH = 3.3, 1.75  # mm between two names, and how tall their letters are


def graver(_: str, frame: float) -> None:
    """Bare gold. With each tick an invisible hand begins a name; what it cuts out lies in a curl before the tool."""
    import region_heart as h

    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not hasattr(h, "Garuda_alphabets"):
        h.Garuda_alphabets = h.alphabets
        h.alphabets = letters
    scene = bpy.context.scene
    h.EDGES, h.LETTERS, h.M, h.rng = [], {}, {}, random.Random(h.SEED)
    h.COL = bpy.data.collections.new("NAMES")
    scene.collection.children.link(h.COL)
    h.ROOT = h.CASE = h.new_obj("Plaque", None)
    h.metallurgy()
    # Their gilding keeps a sixth of its colour as paint. So near, only metal will do, brushed one way.
    tree = h.M["ormolu"].node_tree
    body = tree.nodes["Principled BSDF"]
    body.inputs["Metallic"].default_value = 1.0
    body.inputs["Anisotropic"].default_value = 0.55
    for n in tree.nodes:
        if n.type == "VALTORGB":
            n.color_ramp.elements[0].color, n.color_ramp.elements[1].color = (0.80, 0.47, 0.155, 1), (1.0, 0.66, 0.27, 1)
        if n.type == "VECT_MATH" and n.operation == "MULTIPLY":
            n.inputs[1].default_value = (0.03, 1.0, 1.0)
        if n.type == "MAP_RANGE":
            n.inputs[3].default_value, n.inputs[4].default_value = 0.36, 0.19
    cut, tip = h.Part("burin"), None
    h.LETTERS[0.0] = cut
    chars, beat = letters(), 2 * TICK
    for k, name in enumerate(TEAM):
        done = min(1.0, max(0.0, (frame - k * beat + 1) / 13.0))
        done = 1 - (1 - done) ** 1.35
        pick, strokes = random.Random(name), []
        cursor = -(sum(chars[c][0] + 26 for c in name) - 26) / 2
        for c in name:
            wide, parts = chars[c]
            off, lean = pick.uniform(-1.6, 1.6), 0.05 + pick.uniform(-0.014, 0.014)
            for w, points in parts:
                way = [((x + cursor + y * lean) * HIGH * 0.01, (y - 50 + off) * HIGH * 0.01 - k * ROW) for x, y in points]
                strokes.append((w * HIGH * pick.uniform(0.92, 1.12), way))
            cursor += wide + 26
        long = [sum(math.dist(a, b) for a, b in zip(p[:-1], p[1:], strict=True)) for _, p in strokes]
        left = done * sum(long)
        for (w, way), much in zip(strokes, long, strict=True):
            if left <= 0.02:
                break
            kept, rest = [way[0]], left
            for a, b in zip(way[:-1], way[1:], strict=True):
                step = math.dist(a, b)
                u = min(1.0, rest / max(1e-6, step))
                kept.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
                rest -= step
                if rest <= 0:
                    break
            cut.cut(kept, 0.0, w, "honey", "edge", 0.62 if len(way) > 2 else 0.9)
            if left < much:
                tip = (*kept[-1], w, math.atan2(kept[-1][1] - kept[-2][1], kept[-1][0] - kept[-2][0]))
            left -= much
        for side in (-1, 1):  # a hair line above and below each row, drawn before the letters
            y = -k * ROW + side * ROW / 2
            if side > 0 or k == len(TEAM) - 1:
                cut.cut([(-13 + 26 * i / 40, y + 0.012 * math.sin(i * 1.7 + k)) for i in range(41)], 0.0, 0.05, "antique", "edge", 0.8)
    plate = h.Part("Plaque_doree")
    plate.mill([(-24, -26), (24, -26), (24, 12), (-24, 12)], -1.2, 1.2, "ormolu", 0.06, "edge")
    plate.top(0.0)
    plate.finish()
    rnd = random.Random(8)
    curls = h.Part("Copeaux")  # what was cut away: one curl grows at the tool, others lie about
    spots = [(rnd.uniform(-8, 8), rnd.uniform(-4 * ROW, 1), rnd.uniform(0.10, 0.17), rnd.uniform(0, 6.2), rnd.uniform(5, 11))
             for _ in range(16)]
    spots = [q for k, q in enumerate(spots) if q[1] > -frame / beat * ROW - 0.6]
    if tip:
        spots.append((tip[0] + 0.10 * math.cos(tip[3]), tip[1] + 0.10 * math.sin(tip[3]), 0.16, tip[3], 5 + (frame * 1.3) % 7))
    for x, y, r, a, turns in spots:
        n, first, w = 46, len(curls.v), 0.075
        for i in range(n):
            q, far = turns * i / (n - 1), r * (0.45 + 0.55 * i / (n - 1))
            lift = 0.02 + r + far * math.sin(q)
            along = far * math.cos(q)
            for side in (-1, 1):
                across = side * w * (0.4 + 0.6 * math.sin(math.pi * (i + 1) / (n + 1))) + 0.012 * i / n
                curls.v.append((x + along * math.cos(a) - across * math.sin(a), y + along * math.sin(a) + across * math.cos(a), lift))
            if i:
                j = first + 2 * i
                curls.face((j - 2, j, j + 1, j - 1), "edge", True)
    curls.top_z = -99  # not the plate: nothing is cut into it
    curls.finish()
    # The camera sinks from name to name, always a little behind the tool.
    row = max(0.0, min(4.0, (frame - 5) / beat))
    u = row - math.floor(row)
    row = math.floor(row) + u * u * (3 - 2 * u)
    aim, width, lens = Vector((0.5 - 0.25 * row, -row * ROW - 0.15, 0)), 17.6 - 0.35 * row, 120
    normal = Vector((-0.06 + 0.03 * row, -0.62, 1.0)).normalized()
    turn = normal.to_track_quat("Z", "Y") @ Quaternion((0, 0, 1), math.radians(-5 + 1.4 * row))
    data = bpy.data.cameras.new("camera")
    camera = bpy.data.objects.new("camera", data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    far = width * lens / 36
    camera.location, camera.rotation_euler = (aim + normal * far) * 0.001, turn.to_euler()
    data.lens, data.clip_start = lens, 0.001
    data.dof.use_dof, data.dof.aperture_fstop, data.dof.aperture_blades = True, 13, 9
    data.dof.focus_distance = far * 0.001

    def strip(where, size, watts, colour, seen=False):
        light = bpy.data.lights.new("strip", "AREA")
        light.shape, light.size, light.size_y = "RECTANGLE", size[0] * 0.001, size[1] * 0.001
        light.energy, light.color, light.cycles.max_bounces = watts, colour, 2
        o = bpy.data.objects.new("strip", light)
        o.visible_diffuse = not seen
        scene.collection.objects.link(o)
        o.location = (aim + Vector(where)) * 0.001
        o.rotation_euler = (-Vector(where)).to_track_quat("-Z", "Y").to_euler()

    # Warm from one side, cold from the other, black in between: so each cut has a bright wall and a dark one.
    swing = 7 * math.sin(frame / 17)
    strip((-52 + swing, 40, 50), (16, 40), 0.050, WARM)
    strip((60, 26, 30), (10, 60), 0.045, COLD)
    strip((-16 + swing, 92, 78), (34, 16), 0.022, WHITE, True)  # one sheet the plate mirrors: bright at one side, dark at the other
    strip((-60, -20, 14), (4, 44), 0.030, WARM)
    world = bpy.data.worlds.new("dark")
    scene.world = world
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.013, 0.017, 1)
    scene.render.use_motion_blur = False


TEAM = ("JAINAM", "SIDDHANT", "VEVAAN", "ANSHUL", "ADITYA")  # the first names of apps/team/content/site.json


def cycles(wide: int, samples: int, seed: int) -> None:
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    c = s.cycles
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, 0.03
    c.max_bounces, c.glossy_bounces, c.diffuse_bounces, c.transmission_bounces = 8, 4, 2, 6
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_direct, c.sample_clamp_indirect = 36, 5
    c.use_light_tree = c.use_denoising = True
    c.denoiser, c.denoising_input_passes, c.denoising_prefilter = "OPENIMAGEDENOISE", "RGB_ALBEDO_NORMAL", "ACCURATE"
    c.seed = seed
    s.render.resolution_x, s.render.resolution_y = wide, round(wide / 2.35 / 2) * 2
    s.render.resolution_percentage = 100
    s.view_settings.view_transform, s.view_settings.look = "AgX", "AgX - Medium High Contrast"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode, s.render.image_settings.color_depth = "RGB", "16"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("car")
    p.add_argument("art", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("shot")
    p.add_argument("--at", type=float, nargs="+", default=[0.5])
    p.add_argument("--run", type=int, nargs=4)
    p.add_argument("--wide", type=int, default=960)
    p.add_argument("--samples", type=int, default=32)
    a = p.parse_args()
    whose, theirs, first, count = PLAN[a.shot]
    if a.run:
        _, start, last, every = a.run
        wanted = [(f"{a.shot}/{i:04}", i) for i in range(start, last + 1, every)]
    else:
        wanted = [(f"{a.shot}-{round(t * 1000):04}", t * (count - 1)) for t in a.at]
    sys.argv = sys.argv[:1]  # their files read the command line too
    for name, i in wanted:
        file = a.out.resolve() / f"{name}.png"
        if a.run and file.exists():
            continue
        begun = time.time()
        {"leon": leon, "nvidia": nvidia, "graver": graver}[whose](theirs, first + i)
        built = time.time()
        cycles(a.wide, a.samples, round(i * 997) % 9973)
        bpy.context.scene.render.filepath = str(file)
        bpy.ops.render.render(write_still=True)
        file.with_suffix(".json").write_text(json.dumps([]))
        print(f"{a.shot} at {i}: built in {built - begun:.1f} s, {time.time() - built:.1f} s")


if __name__ == "__main__":
    main()
