"""The grass beside the track: plants of NVIDIA's Rally (`kit/flora/under.py`, Apache 2.0), made once and kept as `verge.blend`.

python verge_bake.py <folder rally/scene/kit> <out.blend>
"""

import os
import sys

kit, out = map(os.path.abspath, sys.argv[1:3])
sys.path[:0] = [kit, kit + "/flora"]

import bpy  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
import under  # noqa: E402

# Kind: how many of them, which of its three levels (0 near, 2 far).
WANTED = {"turf": (5, 1), "seedgrass": (4, 1), "tussock": (3, 1), "sward": (4, 1), "dock": (2, 1), "umbel": (2, 1), "nettle": (2, 1)}
for kind, (count, level) in WANTED.items():
    shelf = bpy.data.collections.new(f"verge {kind}")
    for seed in range(count):
        made = under.make(kind, seed=11 + seed, wet=0.75, dry=0.25 + 0.12 * (seed % 3))
        o = made["lods"][level]
        for home in tuple(o.users_collection):
            home.objects.unlink(o)
        o.parent = None
        shelf.objects.link(o)
        print(kind, seed, made["tris"], [round(v, 2) for v in made["size_m"]], flush=True)
bpy.ops.file.pack_all()
bpy.data.libraries.write(out, {c for c in bpy.data.collections if c.name.startswith("verge ")}, compress=True)
print("verge", os.path.getsize(out) / 1e6, "MB")
