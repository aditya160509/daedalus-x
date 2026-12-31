"""Film B, inside the wheel. Leon Lin's shots and NVIDIA's watch, run as they are and rendered in Cycles.

`leon/` holds three files of Escapement (MIT), `nvidia/` six of The Watchmaker (Apache 2.0): see licenses/.
They are changed only where a comment says "Garuda". What is ours is done to the scene after they built it:
the gold, the light, the words, the picture's shape.

python apps/team/cinema/works.py <car.npz> <art folder> <out folder> <shot> [--at .5 | --run COUNT FIRST LAST EVERY]
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE / "leon"), str(HERE / "nvidia")]

# Our shot: whose, his shot, the first of his frames, how many we take.
PLAN = {
    "teeth": ("leon", "1A", 9, 32),
    "tick": ("nvidia", "tick", 0, 14),
    "heart": ("nvidia", "heart", 0, 54),
    "train": ("leon", "1D", 9, 16),
    "flight": ("leon", "1E", 7, 56),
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
    if shot == "1E":
        names()
    scene = bpy.context.scene
    bpy.app.handlers.frame_change_pre.clear()
    scene.render.use_compositing = False
    scene.frame_set(int(frame), subframe=frame % 1)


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
    theirs = base.BEAT_ZERO + 24 + (frame - 8 if shot == "tick" else frame + 6) * base.BEAT_FRAMES / TICK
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
    if shot == "tick":  # one tooth, one ruby
        t = frame / 13
        aim, width, tilt, roll = (4.9, -5.9, 10.5), 11.5 - 0.6 * t, (-0.10, -0.34), -12
        lens, stop, power = 150, 40, 0.42
    else:  # the heart, then everything it belongs to
        t = min(1.0, max(0.0, (frame - 16) / 34))
        u = t * t * t * (t * (6 * t - 15) + 10)
        aim = (centre[0] + (5.6 - centre[0]) * u, centre[1] + (-7.0 - centre[1]) * u, 13.2 - 1.6 * u)
        width, power = 25.5 - 0.02 * frame + 51 * u, 0.72 + 0.28 * u
        tilt, roll, lens, stop = (0.10 + 0.03 * u, -0.38 + 0.31 * u), -20 + 2 * u, 120, 18 + 6 * u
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
    world = bpy.data.worlds.new("dark")
    scene.world = world
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.013, 0.017, 1)
    scene.render.use_motion_blur, scene.render.motion_blur_shutter = True, 0.12


TEAM = ("JAINAM", "SIDDHANT", "VEVAAN", "ANSHUL", "ADITYA")  # the first names of apps/team/content/site.json


def names() -> None:
    """The people who built the car, one on each of five beams of his corridor. Nobody will read them all."""
    gold = bpy.data.materials.new("name")
    body = gold.node_tree.nodes["Principled BSDF"]
    body.inputs["Base Color"].default_value, body.inputs["Metallic"].default_value = (1.0, 0.8, 0.5, 1), 1.0
    body.inputs["Roughness"].default_value = 0.25
    body.inputs["Emission Color"].default_value, body.inputs["Emission Strength"].default_value = (1.0, 0.72, 0.38, 1), 0.9
    for k, name in enumerate(TEAM):
        beam = bpy.data.objects[f"beam{k + 2}"]
        word = bpy.data.curves.new(name, "FONT")
        word.body, word.size, word.extrude, word.bevel_depth = name, 0.27, 0.012, 0.003
        word.align_x, word.align_y, word.space_character = "CENTER", "CENTER", 1.25
        word.materials.append(gold)
        o = bpy.data.objects.new(name, word)
        o.location = beam.location + Vector((0.5 if k % 2 else -0.5, -0.065, 0))
        o.rotation_euler = (math.pi / 2, 0, 0)
        bpy.context.scene.collection.objects.link(o)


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
        {"leon": leon, "nvidia": nvidia}[whose](theirs, first + i)
        built = time.time()
        cycles(a.wide, a.samples, round(i * 997) % 9973)
        bpy.context.scene.render.filepath = str(file)
        bpy.ops.render.render(write_still=True)
        file.with_suffix(".json").write_text(json.dumps([]))
        print(f"{a.shot} at {i}: built in {built - begun:.1f} s, {time.time() - built:.1f} s")


if __name__ == "__main__":
    main()
