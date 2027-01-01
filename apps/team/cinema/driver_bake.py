"""Freezes one pose of NVIDIA's rally driver and steering wheel (code2video-rally, Apache 2.0) into a small library.

Run in film-work/ after `drv.py` has built them:    blender/bin/python ../apps/team/cinema/driver_bake.py out/driver.blend data/driver.blend [picture]

`pilot` is what he himself sees: gloves, sleeves, wheel. `helmet` is what others see. Origin: his eyes; +x ahead, +z up, metres.
"""

import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

bpy.ops.wm.open_mainfile(filepath=sys.argv[1])
scene = bpy.context.scene
scene.frame_set(int(sys.argv[3]) if len(sys.argv) > 3 else 24)
solid = bpy.context.evaluated_depsgraph_get()
eyes = bpy.data.objects["RIG_head"].matrix_world.translation.copy()
wheel = bpy.data.objects["RIG_steer"].matrix_world.translation.copy()
ahead = Vector(((wheel - eyes).x, (wheel - eyes).y, 0)).normalized()
home = Matrix((ahead, Vector((0, 0, 1)).cross(ahead), Vector((0, 0, 1)))).to_4x4() @ Matrix.Translation(-eyes)
HEAD = ("helmet", ".head", "visor", "bead", "yoke", "brow", "temple", "chin", "belt_fuzz", "peak")
made = {"pilot": [], "helmet": []}
for o in list(scene.objects):
    if o.type not in ("MESH", "FONT", "CURVE") or not any(c.name.startswith(("DRIVER", "WHEEL")) for c in o.users_collection):
        continue
    mesh = bpy.data.meshes.new_from_object(o.evaluated_get(solid), preserve_all_data_layers=True, depsgraph=solid)
    if mesh is None or not len(mesh.polygons):
        continue
    mesh.transform(home @ o.matrix_world)
    if max(v.co.length for v in mesh.vertices) > 2.5:  # something of the road that hangs in the same group
        continue
    head = o.name.startswith("DRIVER") and (any(w in o.name.lower() for w in HEAD) or not any(w in o.name for w in ("glove", "suit", "harness", "patch")))
    new = bpy.data.objects.new("DRV_" + o.name, mesh)
    made["helmet" if head else "pilot"].append(new)
keep = set()
for name, things in made.items():
    c = bpy.data.collections.new(name)
    for o in things:
        c.objects.link(o)
    keep.add(c)
    p = np.array([c for o in things for c in o.bound_box])
    print(name, len(things), "things", sum(len(o.data.polygons) for o in things), "faces", p.min(0).round(2), p.max(0).round(2))
print("wheel at", [round(v, 3) for v in home @ wheel])
for image in bpy.data.images:  # sharp enough for a hand that is half a metre away
    if image.size[0] > 1024 and image.users:
        image.scale(1024, max(1, round(1024 * image.size[1] / image.size[0])))
        image.pack()
bpy.data.libraries.write(sys.argv[2], keep, compress=True)
