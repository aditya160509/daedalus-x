"""The entrance (F23): one never sees the car, one sees what the light allows. The room is that of `box.py`, its lamps are out.

Seven cuts on the beats of December's first film, each with one slow move and one light. The song falls on the crest.
"""

import json
import math
import sys
from pathlib import Path

import box
import bpy
import kit
import numpy as np
import shoot
import take
from kit import COLD, GLINTS, MIDDLE, WARM, WHITE
from mathutils import Matrix, Vector
from take import LONG, lamp, smooth

EVENING = (1.0, 0.66, 0.36)
# Shot: eye and aim at its beginning and at its end, lens, opening. Two to five centimetres a second, for a car of five metres.
MOVES = {
    "n_line": (((262, -58, 33), (40, 4, 30)), ((246, -51, 33), (40, 4, 30)), 34, 5.0),
    "n_name": (((96, -112, 37), (106, -13, 35.5)), ((116, -109, 37), (124, -13, 35.5)), 56, 5.6),
    "n_wheel": (((-86, -128, 15), (4, -32, 15)), ((-52, -104, 14.5), (2, -32, 14.5)), 46, 4.0),
    "n_number": (((92, -30, 148), (106, -1, 43)), ((116, -20, 140), (112, -1, 43)), 52, 5.6),
    "n_seat": (((74, -52, 70), (15, -2, 43)), ((62, -45, 65), (13, -2, 44)), 74, 4.0),
    "n_door": (((312, -9, 47), (40, 0, 44)), ((282, -6, 45), (40, 0, 45)), 31, 6.3),
    "n_crest": (((62, -118, 33), (84, -14, 29)), ((74, -110, 32), (87, -14, 29)), 62, 6.3),
    "n_half": (((-178, -112, 17), (44, 0, 25)), ((-164, -124, 19), (50, 0, 25)), 41, 5.0),
}
DROP = 33  # in `n_crest`: the picture on which the song falls


def eye(shot: str, f: float):
    a, b, lens, stop = MOVES[shot]
    u = (f + 6) / (LONG[shot] + 12)
    u = 0.75 * u + 0.25 * u * u * (3 - 2 * u)  # it is already moving when we see it, and still when we leave
    where, look = (Vector(a[k]).lerp(Vector(b[k]), u) for k in (0, 1))
    return where, look, lens, stop, look if shot != "n_door" else Vector((150, 0, 40))


def moves(shot: str, f: float) -> dict:
    if shot != "n_wheel":
        return {}
    a = math.radians(9) * smooth(f, 50, 80)  # a few degrees, and it stops: two tonnes
    return {o.name: take.about((0, 0, 14.15), Matrix.Rotation(-a, 3, "Y")) for o in kit.group("car").objects if o.name.startswith("wheel_front")}


def wake(f: float, first: float, long: float) -> float:
    return smooth(f, first, first + long)


def flicker(f: float, first: int, seed: int) -> float:
    """A tube that tries: dark, twice nearly, and then it stands, never quite still."""
    since = f - first
    if since < 0:
        return 0.0
    if since < 13:
        return (0.5, 0.12, 0, 0, 0.75, 0.25, 0.06, 0, 0, 0, 0.5, 0.9, 0.55)[int(since)]
    return 0.86 + 0.14 * smooth(since, 13, 40) + 0.03 * kit.sway(since / 7, seed)


def tube(a, b, on: float, colour, glow=7.0, throw=26.0) -> None:
    """One lamp of the room, with the light it throws."""
    if on <= 0:
        return
    look = kit.plain("lit tube", colour, 0.3, glow=glow * on)
    look.cycles.emission_sampling = "NONE"
    take.tube(a, b, 1.5, look)
    box.sheet(Vector(a), Vector(b), 9, throw * on, colour)


def sky(gain: float) -> None:
    """The same photographed evening as outside (`dusk.py`), seen from the room."""
    folder = Path(sys.argv[1]).resolve().parent / "skies"
    if not (folder / "industrial_sunset.exr").exists():
        return
    json.loads((folder / "skies.json").read_text())
    world = bpy.context.scene.world
    tree = world.node_tree
    turned, photo, dark = (tree.nodes.new(k) for k in ("ShaderNodeVectorRotate", "ShaderNodeTexEnvironment", "ShaderNodeGamma"))
    turned.rotation_type = "Z_AXIS"
    turned.inputs["Angle"].default_value = -math.atan2(box.SUN.y, box.SUN.x)
    photo.image = bpy.data.images.load(str(folder / "industrial_sunset.exr"), check_existing=True)
    dark.inputs[1].default_value = 1.35
    links = tree.links
    links.new(tree.nodes.new("ShaderNodeTexCoord").outputs["Generated"], turned.inputs["Vector"])
    links.new(turned.outputs[0], photo.inputs["Vector"])
    links.new(photo.outputs[0], dark.inputs[0])
    tint = tree.nodes.new("ShaderNodeMix")
    tint.data_type, tint.blend_type = "RGBA", "MULTIPLY"
    tint.inputs[0].default_value, tint.inputs[7].default_value = 1.0, (1.5, 1.0, 0.62, 1)
    links.new(dark.outputs[0], tint.inputs[6])
    back = tree.nodes["Background"]
    links.new(tint.outputs[2], back.inputs[0])
    back.inputs[1].default_value = gain


def light(shot: str, f: float) -> float:
    """Sets the one light of a shot. Gives how far the shutter is up, in mm."""
    breath = lambda much: lamp((-60, 150, 150), (60, 0, 10), (300, 20), much, (0.45, 0.66, 1.0))  # noqa: E731  so that black rubber has an edge
    if shot == "n_line":  # one tube, far away at the door. It makes a tail and a wing, and shines on wet steps
        on = flicker(f, 10, 2)
        tube((-206, 62, 96), (-206, 152, 96), on, (0.70, 0.88, 1.0), 9, 40)
        lamp((-150, 60, 120), (150, 0, 50), (120, 20), 10 * on, COLD, only=True)
        lamp((300, 90, 120), (150, 0, 50), (60, 10), 1.3 * on, COLD, only=True)
        # the golden line of the feather is the first lamp, where the last stroke was, and it dies
        left = max(0.0, 1 - f / 16) ** 1.5
        tube((-180, -170, 78), (40, 170, 78), left, box.GOLDEN, 7, 8)
    elif shot == "n_name":  # a light that reads
        x = 62 + 112 * smooth(f, 2, 46)
        lit_ = wake(f, 0, 9) * (1 - 0.75 * smooth(f, 40, 49))
        lamp((x, -78, 126), (x, -12, 36), (26, 70), 15 * lit_, WHITE)
        lamp((x + 34, -98, 48), (x - 4, -12, 35), (5, 60), 17 * lit_, WHITE, only=True)
        lamp((x - 10, -170, 20), (x - 8, -12, 35), (46, 34), 0.95 * lit_, WARM, only=True, hard=1)
        lamp((118, 150, 76), (116, 0, 44), (300, 7), 4.5, COLD, only=True)
        breath(3)
    elif shot == "n_wheel":  # first its rim, then the letters stand up
        skim, rim = wake(f, 20, 34), wake(f, 2, 26)
        lamp((-46, -39.5, 52), (4, -33.2, 12), (7, 42), 105 * skim, WHITE)
        lamp((-10, -38.5, 66), (0, -33, 16), (46, 6), 52 * skim, WARM)
        lamp((-96, 60, 74), (4, -20, 20), (40, 120), 15 * rim, COLD)
        lamp((40, -130, 92), (60, -14, 26), (170, 30), 3.6 * skim, WARM, only=True, hard=1)
        lamp((-150, -40, 40), (-20, -10, 12), (12, 90), 9 * rim, COLD, only=True)
    elif shot == "n_number":  # the same light, the other way
        y = 130 - 236 * smooth(f, 0, 48)
        dies = 1 - smooth(f, 46, 64)  # not cut off: it goes out while the slits of the shutter are there already
        on = wake(f, 0, 10) * dies
        lamp((112, y, 120), (110, y * 0.06, 42), (230, 26), 5.5 * on, WHITE, only=True, hard=1)
        found = smooth(f, 18, 36) * dies
        lamp((164, 92, 74), (110, 0, 44), (90, 26), 12 * found, WHITE, only=True)
        lamp((54, 0, 72), (110, 0, 44), (22, 40), 10 * found, WARM, only=True)
        breath(4)
    elif shot == "n_seat":  # the place is empty
        on = wake(f, 4, 26) * (1 - smooth(f, 40, 48))
        lamp((-70, 20, 96), (10, 0, 40), (90, 8), 60 * on, COLD)
        lamp((60, 70, 120), (16, 0, 38), (10, 60), 52 * on, WHITE)
        lamp((40, -130, 92), (60, -14, 30), (200, 14), 7 * on, WARM, only=True, hard=1)
        breath(3)
    elif shot == "n_door":  # the shutter. Everything in the room is black against it
        up = shutter(f)
        box.outside(f / 24)
        sky(1.5)
        for o in bpy.data.objects:
            if o.name.startswith("sun"):
                o.data.energy = 15.0
        grow = up / box.OPEN[1]
        lamp((box.DOOR - 34, 0, up * 0.5), (60, 0, 10), (190, max(1.0, up)), 9.0 * grow ** 0.6, EVENING)  # the whole sky in the gap
        lamp((box.DOOR + 20, 0, 130), (150, 0, 54), (190, 12), 20 * grow, EVENING, only=True)
        return up
    elif shot == "n_crest":  # half of it is in the light. Then all
        since = f - DROP
        run = smooth(f, 2, 28)
        full = 1 - math.exp(-(since + 1) / 4.5) if since >= 0 else 0.0
        burst = 2 ** (-since / 3) if since >= 0 else 0.0
        x = 30 + 42 * run + 22 * full
        on = wake(f, 0, 8)
        lamp((x - 24, -124, 92), (x - 6, -14, 28), (70, 40), (2.4 + 3.4 * full) * on, WHITE, only=True, hard=0 if since >= 0 else 1)
        lamp((x + 6, -62, 148), (x + 4, -14, 29), (46, 30), (6 + 11 * full) * on, WHITE, only=True)
        lamp((x - 60, -72, 42), (86, -14, 29), (8, 60), (7 + 9 * full) * on, WARM, only=True)
        lamp((150, -84, 42), (87, -14, 29), (8, 56), 1.0 + 11 * full, COLD, only=True)
        if since >= 0:
            lens = eye(shot, f)[0]
            take.answer(lens, (87, -13, 29), box.faced(lens, (87, -13, 29), 8), (150, 110), 1.3 * full, (1.0, 0.86, 0.66), 118)
            lamp((92, -128, 58), (87, -14, 27), (14, 14), 60 * burst, WHITE, only=True)
            GLINTS.append(((87.0 - MIDDLE, -14.2, 27.0), burst, "star"))
        lamp((40, 130, 92), (87, 0, 36), (120, 16), 2.4, COLD, only=True)
        breath(4)
    else:  # now, and only now, the whole car: in the evening that comes in
        box.outside(4)
        sky(1.5)
        for o in bpy.data.objects:
            if o.name.startswith("sun"):
                o.data.energy = 5.0  # rubber stays black
        on = 0.35 + 0.65 * wake(f, 0, 12)
        lamp((box.DOOR - 30, 0, 60), (40, 0, 14), (190, 120), 7 * on, EVENING)
        lamp((-150, -190, 70), (30, 0, 24), (190, 60), 9.0 * on, EVENING, only=True, hard=1)
        lamp((60, 150, 120), (60, 0, 34), (260, 10), 9 * on, COLD, only=True)
        lamp((60, -160, 140), (60, 0, 30), (300, 26), 6.0 * on, WHITE, only=True, hard=1)
        return 120.0
    return 0.0


def glove() -> None:
    """One glove hangs over the halo, as its owner left it. In the race he wears it, and at the desk it puts the model down."""
    import lap

    names = lap.seated("pilot", (0, 0, 0))
    keep = [n for n in names if "glove.R" in n or ("glove" in n and "_R" in n)]
    for n in names:
        if n not in keep:
            bpy.data.objects.remove(bpy.data.objects[n])
    main = next((bpy.data.objects[n] for n in keep if "glove.R" in n), None)
    if main is None:
        return
    p = np.empty(len(main.data.vertices) * 3, np.float32)
    main.data.vertices.foreach_get("co", p)
    p = p.reshape(-1, 3)
    middle = p.mean(0)
    _, axes = np.linalg.eigh(np.cov((p - middle).T))  # thin, broad, long
    lie = Matrix(np.stack([axes[:, 2], np.cross(axes[:, 0], axes[:, 2]), axes[:, 0]]).tolist())
    down = ((p - middle) @ np.array(lie).T)[:, 2].min()
    x, y = 11.5, -0.5
    hit, where, *_ = bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(), take.spot((x, y, 90)), Vector((0, 0, -1)))
    high = where.z if hit else 44 * take.kit.SCALE
    lay = Matrix.Translation((x * take.kit.SCALE, y * take.kit.SCALE, high - down - 0.006)) @ Matrix.Rotation(math.radians(118), 4, "Z") @ lie.to_4x4() @ Matrix.Translation(Vector((-middle).tolist()))
    for n in keep:
        bpy.data.objects[n].matrix_world = lay


def workshop(mine: set) -> None:
    """NVIDIA's workbench wall (`booth_bake.py`) behind the car, in the place of the plainer things that stood there."""
    file = Path(sys.argv[1]).resolve().parent / "booth.blend"
    if not file.exists():
        return
    unit = take.kit.SCALE
    bpy.context.view_layer.update()
    for o in mine:
        c = sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8 / unit if o.type == "MESH" else o.matrix_world.translation / unit
        if c.y > 96 and -64 < c.x < 214 and c.z < 132:
            bpy.data.objects.remove(o)
    with bpy.data.libraries.load(str(file)) as (_, here):
        here.collections = ["workshop"]
    for x in (72.0,):
        o = bpy.data.objects.new("workshop", None)
        o.instance_type, o.instance_collection = "COLLECTION", here.collections[0]
        o.location = (x * unit, 171.0 * unit, 0.0)
        bpy.context.scene.collection.objects.link(o)


def shutter(f: float) -> float:
    """Three seconds and more. The chain takes up its slack, it jerks, and then it goes up like something that weighs a tonne."""
    if f < 4:
        return 0.0
    jerk = 1.6 * smooth(f, 4, 6) + 0.35 * math.sin(2.3 * f) * math.exp(-(f - 4) / 3)
    return jerk + 78 * smooth(f, 10, 96) ** 1.15 * 1.22


def build(shot: str, f: float) -> None:
    box.one_feather_less(Path(sys.argv[1]).parent / "cuts.npz")
    look = box.Looks()
    o = take.mesh("floor", [(box.DOOR - 6, -185, 0), (box.BACK + 9, -185, 0), (box.BACK + 9, 185, 0), (box.DOOR - 6, 185, 0)], [(0, 1, 2, 3)], box.painted_floor())
    o.name = "floor"
    shoot.world(0.0)
    up = light(shot, f)
    box.walls(look, up)
    before = set(bpy.data.objects)
    box.things(-100, look)
    workshop(set(bpy.data.objects) - before)
    box.tubes(-100, look, 0)  # they hang there, dark
    where, at, *_ = eye(shot, f)
    kit.dust((where.x - MIDDLE, where.y, where.z), (at.x - MIDDLE, at.y, at.z), f / 60 + len(shot), 46, 0.45, 1.3, 0.030)
    if shot == "n_seat":
        glove()
    if shot == "n_door":  # dust and damp of the lane in the light: parcels for `air3.py`
        pick = np.random.default_rng(6)
        p = np.stack([pick.uniform(-7, 5, 700), pick.normal(0, 2.0, 700), pick.uniform(0.1, 2.6, 700)], -1) + np.array((0.012, 0.004, 0.0)) * f
        seen = p[:, 2] < 0.3 + up * take.kit.SCALE * 1.05
        take.BESIDE["mist"] = np.c_[p, pick.uniform(0.25, 0.8, 700), np.full(700, 0.0016)][seen].astype(np.float32)
        take.BESIDE["sun"] = np.array(box.SUN)


if __name__ == "__main__":
    take.run(build, eye, moves, lambda shot: 0.5, lambda shot: 0.0004)
