"""A gloved hand in two poses, holding the car and letting it go, for the first scene.

    uv run --no-project --python 3.13 --with bpy python hand.py <hand.glb> <out.bin>

The hand is "3D Human Hand Model" from willitblender.dev, CC0. It is thinned out, made a little
thicker so that it reads as a glove, and posed with its own skeleton. Both poses share one list of
triangles.
File: two whole numbers (points, triangles x 3), then the points of both poses as 1/8192 metre,
then the triangles. x is along the car, y up and z across, with the point of the grip at the origin.
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

args = sys.argv[1:]
SOURCE, OUT = args[0], Path(args[1])
PREFIX = "mixamorig:RightHand"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SOURCE)
rig = bpy.data.objects["hand_rig"]
skin = bpy.data.objects["hand_skin_mesh"]
if rig.animation_data:
    rig.animation_data.action = None
if skin.data.shape_keys:
    skin.animation_data_clear()
    skin.shape_key_clear()
bpy.context.view_layer.objects.active = skin
thin = skin.modifiers.new("thin", "DECIMATE")
thin.ratio = 0.1
with bpy.context.temp_override(object=skin):
    bpy.ops.object.modifier_move_to_index(modifier="thin", index=0)
    bpy.ops.object.modifier_apply(modifier="thin")
print("points", len(skin.data.vertices), "faces", len(skin.data.polygons))


def turn(name: str, axis: tuple[float, float, float], degrees: float) -> None:
    """Turns a bone about its own joint, around an axis given in the space of the whole hand."""
    bone = rig.pose.bones[PREFIX + name]
    at = bone.matrix.to_translation()
    move = Matrix.Translation(at)
    spin = Matrix.Rotation(math.radians(degrees), 4, Vector(axis))
    bone.matrix = move @ spin @ move.inverted() @ bone.matrix
    bpy.context.view_layer.update()


def pose(
    bend: dict[str, tuple[float, float, float]], thumb: tuple[float, float, float, float]
) -> np.ndarray:
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    for finger, angles in bend.items():
        for k, angle in enumerate(angles, 1):
            turn(f"{finger}{k}", (1, 0, 0), -angle)
    turn("Thumb1", (0, 0, 1), -thumb[0])
    turn("Thumb1", (1, 0, 0), -thumb[1])
    turn("Thumb2", (1, 0, 0), thumb[2])
    turn("Thumb3", (1, 0, 0), thumb[3])
    seen = skin.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = seen.to_mesh()
    points = np.array([seen.matrix_world @ v.co for v in mesh.vertices])
    normals = np.array([seen.matrix_world.to_3x3() @ v.normal for v in mesh.vertices])
    seen.to_mesh_clear()
    return points + normals * 0.0009  # the thickness of the glove


hold = pose(
    {"Index": (0, 20, 12), "Middle": (1, 23, 14), "Ring": (12, 42, 24), "Pinky": (18, 50, 28)},
    (74, 4, 14, 10),
)
tip = {n: np.array(rig.pose.bones[f"{PREFIX}{n}Tip"].head) for n in ("Thumb", "Index", "Middle")}
grip = (tip["Thumb"] + (tip["Index"] + tip["Middle"]) / 2) / 2
print(
    "opening mm",
    1000 * np.linalg.norm(tip["Thumb"] - (tip["Index"] + tip["Middle"]) / 2),
    {k: v.round(3) for k, v in tip.items()},
)
free = pose(
    {"Index": (-10, 14, 8), "Middle": (-8, 16, 9), "Ring": (-3, 22, 12), "Pinky": (0, 26, 14)},
    (66, 24, 4, 2),
)
skin.data.calc_loop_triangles()
faces = np.array([t.vertices for t in skin.data.loop_triangles])


def stage(points: np.ndarray) -> np.ndarray:
    p = points - grip
    return np.c_[p[:, 0], -p[:, 2], p[:, 1]]


both = np.concatenate([stage(hold), stage(free)])
OUT.write_bytes(
    np.array([len(hold), faces.size], "<u4").tobytes()
    + np.round(both * 8192).astype("<i2").tobytes()
    + faces.astype("<u2").tobytes()
)
print("bytes", OUT.stat().st_size, "from", both.min(0).round(3), "to", both.max(0).round(3))
