"""The hall round our wind tunnel: pillars, gallery and roof of NVIDIA's Robot Badminton (Apache 2.0), made once: `hall.blend`.

Their `build.py` makes the scene (see `film-work/hall.py`); its concrete is the calculated one, the licensed photographs of their
library are not used. Here the row of forks and the roof are taken out, their pictures made smaller and packed.

python hall_bake.py <their scene.blend> <out.blend>
"""

import os
import sys

import bpy
from mathutils import Vector

come, out = map(os.path.abspath, sys.argv[1:3])
bpy.ops.wm.open_mainfile(filepath=come)
bpy.context.view_layer.update()
row, roof = bpy.data.collections.new("nv row"), bpy.data.collections.new("nv roof")
for o in list(bpy.data.collections["HALL"].all_objects):
    if o.type == "MESH" and min((o.matrix_world @ Vector(c)).y for c in o.bound_box) > 9.5:
        row.objects.link(o)
for o in list(bpy.data.collections["ROOF"].all_objects):
    if o.type == "MESH":
        roof.objects.link(o)
for o in [*row.objects, *roof.objects]:
    world = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = world
    for m in list(o.modifiers):
        if m.type not in ("BEVEL", "WEIGHTED_NORMAL", "SOLIDIFY", "ARRAY", "MIRROR", "SUBSURF"):
            o.modifiers.remove(m)
used = set()


def walk(tree):
    for n in tree.nodes:
        if getattr(n, "image", None):
            used.add(n.image)
        if getattr(n, "node_tree", None):
            walk(n.node_tree)


for o in [*row.objects, *roof.objects]:
    for slot in o.material_slots:
        if slot.material and slot.material.node_tree:
            walk(slot.material.node_tree)
for i in used:
    if max(i.size) > 1024:
        k = 1024 / max(i.size)
        i.scale(int(i.size[0] * k), int(i.size[1] * k))
    i.pack()
    print(i.name, i.size[:])
bpy.data.libraries.write(out, {row, roof}, compress=True)
print("hall", len(row.objects), len(roof.objects), os.path.getsize(out) / 1e6, "MB")
