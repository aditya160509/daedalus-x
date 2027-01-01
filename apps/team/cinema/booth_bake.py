"""Freezes the workbench wall of NVIDIA's `The Projection Booth` (Apache 2.0) for our garage: bench, power corner, racks, chair, jacket.

Run in film-work/ after `booth_build.py`:    blender/bin/python ../apps/team/cinema/booth_bake.py out/booth.blend data/booth.blend

What belongs to films alone (reels, splicer, strips) is left out. Life-size in metres; the wall stands at y = 0, the room is at -y.
"""

import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

bpy.ops.wm.open_mainfile(filepath=sys.argv[1])
bpy.context.view_layer.update()
solid, WALL = bpy.context.evaluated_depsgraph_get(), -3.72
home = Matrix.Rotation(np.pi, 4, "Z") @ Matrix.Translation((0.3, -WALL, 0))
NOT = ("reel", "rewind", "splic", "strip", "film", "leader", "cue", "note", "spool", "word", "label", "text", "flap")
shelf, kept = bpy.data.collections.new("workshop"), 0
for name in ("ROOM", "POWER", "BENCH", "BREAK"):
    for o in list(bpy.data.collections[name].all_objects):
        if o.type not in ("MESH", "CURVE", "FONT") or any(w in o.name.lower() for w in NOT) or o.type == "FONT" or o.hide_render:
            continue
        mesh = bpy.data.meshes.new_from_object(o.evaluated_get(solid), preserve_all_data_layers=True, depsgraph=solid)
        if mesh is None or not len(mesh.polygons):
            continue
        mesh.transform(o.matrix_world)
        p = np.array([v.co for v in mesh.vertices])
        low, high = p.min(0), p.max(0)
        if name == "ROOM" and (high[1] > WALL + 0.45 or low[2] > 2.9):  # only the back wall with its skirting
            continue
        if high[0] - low[0] > 9:
            continue
        mesh.transform(home)
        shelf.objects.link(bpy.data.objects.new("SHOP_" + o.name, mesh))
        kept += len(mesh.polygons)
p = np.array([list(c) for o in shelf.objects for c in o.bound_box])
print("workshop", len(shelf.objects), "things", kept, "faces", p.min(0).round(2), p.max(0).round(2))
for image in bpy.data.images:  # the photographs travel inside, or cloth is pink on every other machine
    if image.users and image.source == "FILE":
        if image.size[0] > 1024:
            image.scale(1024, max(1, round(1024 * image.size[1] / image.size[0])))
        image.pack()
        print("packed", image.name, tuple(image.size))
bpy.data.libraries.write(sys.argv[2], {shelf}, compress=True)
