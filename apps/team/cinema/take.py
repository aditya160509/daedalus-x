"""Takes one shot of version 3: the clock, the keys between two pictures, the raw file. Used by `box.py` and `opened.py`.

Places are millimetres of the real car, counted from the FRONT AXLE: x to the tail, +y to the driver's right, z up.
The height maps of `cuts.npz` count from the MIDDLE. On the car GARUDA stands at x = 118, the 26 at 110, the crest at 87.
A picture depends on nothing but its own number, so any of the twenty machines can make any of them.

Every picture is written twice: NAME.exr is the raw light with depth, movement and a mask of the gold, for the work
after the render; NAME.png is the same picture developed at once, only to look at.
"""

import os
import argparse
import math
import time
from collections.abc import Callable
from pathlib import Path

import bpy
import cut
import kit
import lens as glass
import metal
import numpy as np
import shoot
from kit import GLINTS, MIDDLE, SCALE
from mathutils import Matrix, Vector
from works import cycles

FPS = 24
MORE = {"open_still": 4}  # times as many samples: nothing moves there, and one looks for two seconds
BESIDE: dict = {}  # what a shot leaves for the work after the render: mist, lamps, the sun
LONG = {shot: count for shot, (_, count) in cut.V3.items()}


def spot(p) -> Vector:
    """A place of the car in metres of the film."""
    return Vector(p) * SCALE


def lamp(where, to, *rest, **more):
    """`kit.lamp`, which counts from the middle of the car, for places that count from the front axle."""
    return kit.lamp((where[0] - MIDDLE, *where[1:]), (to[0] - MIDDLE, *to[1:]), *rest, **more)


def answer(eye, at, out, size, glow: float, colour, far=260.0):
    """A sheet that stands just where the lens at `eye` finds it in the metal at `at`, whose surface faces `out`.

    Cuts in a bright face are dark and can be read. To light the face itself would make both of them bright.
    """
    at = Vector(at)
    ray = (at - Vector(eye)).normalized()
    return lamp(at + ray.reflect(Vector(out).normalized()) * far, at, size, glow, colour, only=True, hard=1)


def box(low, high, look):
    return kit.box((low[0] - MIDDLE, *low[1:]), (high[0] - MIDDLE, *high[1:]), look)


def tube(a, b, r: float, look) -> None:
    kit.tube((a[0] - MIDDLE, *a[1:]), (b[0] - MIDDLE, *b[1:]), r, look)


def smooth(x: float, low=0.0, high=1.0) -> float:
    u = min(1.0, max(0.0, (x - low) / (high - low)))
    return u * u * (3 - 2 * u)


def about(middle, turn: Matrix, off=(0, 0, 0)) -> Matrix:
    """Turns a thing round its own middle and moves it by `off`, all in mm: as a matrix in metres."""
    m = spot(middle)
    return Matrix.Translation(m + spot(off)) @ turn.to_4x4() @ Matrix.Translation(-m)


def mesh(name: str, points, faces, look, where: str | None = None):
    """A mesh in mm of the car. Its origin stays at the front axle, so that `about` can move it."""
    data = bpy.data.meshes.new(name)
    data.from_pydata((np.asarray(points, float) * SCALE).tolist(), [], faces)
    data.materials.append(look)
    o = bpy.data.objects.new(name, data)
    (kit.group(where) if where else bpy.context.scene.collection).objects.link(o)
    return o


def whole_car(file: str, art: Path) -> None:
    """The car with its bottle of gas and the closed seat, all in the group `car`, each with its middle written on it."""
    shoot.car(file, art, False)
    shoot.plug()
    shoot.cartridge()
    bpy.context.view_layer.update()
    for name in ("cartridge", "Cylinder"):
        o = bpy.data.objects[name]
        for home in tuple(o.users_collection):
            home.objects.unlink(o)
        kit.group("car").objects.link(o)
    for o in kit.group("car").objects:
        corners = [o.matrix_world @ Vector(c) for c in o.bound_box]
        o["middle"] = [(min(c[k] for c in corners) + max(c[k] for c in corners)) / 2 / SCALE for k in range(3)]


def mark_gold() -> None:
    """Writes into the raw file where the gold is, so that colour can be treated there alone."""
    layer = bpy.context.view_layer
    layer.aovs.add().name = "gold"
    layer.aovs["gold"].type = "VALUE"
    layer.aovs.add().name = "car"
    layer.aovs["car"].type = "VALUE"
    ours = {slot.material for o in kit.group("car").objects for slot in o.material_slots if slot.material}
    ours |= {m for m in bpy.data.materials if m.name.startswith(("cockpit", "tub", "brake"))}
    for look in bpy.data.materials:
        for word, mine in (("gold", look.name.startswith("gold")), ("car", look in ours)):
            if mine and look.node_tree:
                out = look.node_tree.nodes.new("ShaderNodeOutputAOV")
                out.aov_name, out.inputs["Value"].default_value = word, 1.0


def on_its_axle(o) -> Matrix:
    """Moves the zero of a wheel into the middle of its axle; what its material knows of places moves with it.

    Between two moments the renderer goes straight from place to place. A wheel whose zero lies elsewhere was thrown about on a
    chord, and at three hundred kilometres an hour its rubber was gone: that was the bad back tyre, for three films."""
    middle = sum((Vector(c) for c in o.bound_box), Vector()) / 8
    home = o.matrix_world @ Matrix.Translation(middle)
    if o.data.users > 1:
        o.data = o.data.copy()
    o.data.transform(Matrix.Translation(-middle))
    for slot in o.material_slots:
        if not slot.material or not slot.material.node_tree:
            continue
        look = slot.material = slot.material.copy()
        for n in [n for n in look.node_tree.nodes if n.type == "TEX_COORD" and n.outputs["Object"].links]:
            add = look.node_tree.nodes.new("ShaderNodeVectorMath")
            add.operation, add.inputs[1].default_value = "ADD", middle
            for to in [link.to_socket for link in n.outputs["Object"].links]:
                look.node_tree.links.new(add.outputs[0], to)
            look.node_tree.links.new(n.outputs["Object"], add.inputs[0])
    o.matrix_world = home
    return home.copy()


def expose(eye: Callable, moves: Callable, f: float, shutter: float, seed: int, loose: float) -> None:
    """Keys for camera and things around the moment: five of them, so that a blur can be a curve.

    `eye(f)` gives eye, look, lens, stop and focus. `moves(f)` gives a matrix for each thing that is not at home.
    """
    shift = Vector((-MIDDLE, 0, 0))
    where, look, lens, stop, focus = eye(f)
    camera = kit.camera(Vector(where) + shift, Vector(look) + shift, lens, stop, Vector(focus) + shift)
    camera.data.clip_end = 30000
    camera.cycles.use_motion_blur, camera.cycles.motion_steps = True, 3  # as many steps as the things have: else what rides with the lens is smeared
    homes = {o.name: o.matrix_world.copy() for o in bpy.data.objects}
    for name in moves(f):
        if "wheel" in name:
            homes[name] = on_its_axle(bpy.data.objects[name])
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    for part in (-0.5, -0.25, 0.0, 0.25, 0.5):
        now, key = f + part * shutter, 1 + part * shutter
        where, look, lens, *_ = eye(now)
        camera.location, turned = kit.place(Vector(where) + shift, Vector(look) + shift, now / FPS, seed, loose)
        turned.make_compatible(camera.rotation_quaternion)
        camera.rotation_quaternion = turned
        camera.data.lens = lens
        camera.data.keyframe_insert("lens", frame=key)
        things = [(camera, None)] + [(bpy.data.objects[name], m) for name, m in moves(now).items()]
        for o, way in things:
            if way is not None:
                o.rotation_mode = "QUATERNION"
                place, turned, _ = (way @ homes[o.name]).decompose()
                turned.make_compatible(o.rotation_quaternion)
                o.location, o.rotation_quaternion = place, turned
                o.cycles.use_motion_blur, o.cycles.motion_steps = True, 3
            o.keyframe_insert("location", frame=key)
            o.keyframe_insert("rotation_quaternion", frame=key)
    scene = bpy.context.scene
    scene.render.use_motion_blur, scene.render.motion_blur_shutter = True, shutter
    scene.render.motion_blur_position = "CENTER"
    scene.frame_set(1)


def keep_raw(file: Path) -> None:
    """Light, depth, movement and mask in one file, half floats."""
    scene, kind = bpy.context.scene, bpy.context.scene.render.image_settings
    kind.media_type = "MULTI_LAYER_IMAGE"
    kind.file_format, kind.color_depth, kind.exr_codec = "OPEN_EXR_MULTILAYER", "16", "ZIP"
    bpy.data.images["Render Result"].save_render(str(file), scene=scene)
    kind.media_type, kind.file_format = "IMAGE", "PNG"


def leave_beside(file: Path) -> None:
    """Where the lens was and what hangs in the air, for `air3.py`. Everything in metres of the scene."""
    camera = bpy.context.scene.camera
    m = np.array(camera.matrix_world)
    BESIDE["burns"] = np.array([[u, v, size] for u, v, size, kind in shoot.burned_in(bpy.context.scene) if kind == "star"]).reshape(-1, 3)
    np.savez_compressed(file.with_suffix(".npz"), eye=m[:3, 3], turn=m[:3, :3], lens=camera.data.lens, **BESIDE)


def arguments() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("car")
    p.add_argument("art", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("shot")
    p.add_argument("--at", type=float, nargs="+", default=[0.5])
    p.add_argument("--run", type=int, nargs=4, metavar=("COUNT", "FIRST", "LAST", "EVERY"))
    p.add_argument("--wide", type=int, default=960)
    p.add_argument("--samples", type=int, default=14)
    return p.parse_args()


def run(build: Callable, eye: Callable, moves: Callable, shutter: Callable, loose: Callable) -> None:
    """The command line that every program of the film has. All five are asked with the name of the shot first."""
    a, wanted = asked()
    for name, f in wanted:
        file = a.out.resolve() / f"{name}.png"
        if a.run and file.exists():
            continue
        begun = time.time()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        GLINTS.clear()
        BESIDE.clear()
        metal.FAR[0], metal.WET[0] = True, 1.0 if a.shot == "dive" or a.shot.startswith("race_") else 0.0  # out there it rains on us too
        whole_car(a.car, a.art)
        build(a.shot, f)
        # The seed of the drift belongs to the take and not to the shot: it must run on over the joins.
        expose(lambda now: eye(a.shot, now), lambda now: moves(a.shot, now), f, shutter(a.shot), 9, loose(a.shot))
        picture(file, a.wide, a.samples, f)
        print(f"{a.shot} at {f:g}: {time.time() - begun:.1f} s in all", flush=True)


def picture(file: Path, wide: int, samples: int, f: float) -> None:
    """Renders the scene that stands, and writes the raw file, what lies beside it, and a first look."""
    mark_gold()
    cycles(wide, MORE.get(file.parent.name if file.stem.isdigit() else file.stem.rsplit("-", 1)[0], 1) * samples, round(f * 997) % 9973)
    scene = bpy.context.scene
    scene.render.resolution_y = round(wide * 9 / 32) * 2
    layer = bpy.context.view_layer
    layer.use_pass_z = True
    hold = None
    if os.environ.get("ONE_RENDERS"):  # on the farm the next scene is built while this one renders, but only one renders
        import fcntl

        hold = open(os.environ["ONE_RENDERS"], "w")
        fcntl.flock(hold, fcntl.LOCK_EX)
    built = time.time()
    bpy.ops.render.render()
    if hold:
        hold.close()
    file.parent.mkdir(parents=True, exist_ok=True)
    half = file.with_suffix(".part.exr")
    keep_raw(half)
    half.replace(file.with_suffix(".exr"))
    leave_beside(file)
    if wide < 1900:
        glass.develop(file)
    else:
        file.write_bytes(b"")  # a mark that this picture is done; `air3.py` makes the real one
    print(f"rendered in {time.time() - built:.1f} s", flush=True)


def asked() -> tuple[argparse.Namespace, list[tuple[str, float]]]:
    """The command line, and the pictures it wants: names and places in the shot."""
    a = arguments()
    if a.run:
        _, first, last, every = a.run
        return a, [(f"{a.shot}/{i:04}", float(i)) for i in range(first, last + 1, every)]
    return a, [(f"{a.shot}-{round(t * 1000):04}", t * (LONG[a.shot] - 1)) for t in a.at]

def turn(x=0.0, y=0.0, z=0.0) -> Matrix:
    """Degrees round the three axes, the upright one last."""
    return Matrix.Rotation(math.radians(z), 3, "Z") @ Matrix.Rotation(math.radians(x), 3, "X") @ Matrix.Rotation(math.radians(y), 3, "Y")
