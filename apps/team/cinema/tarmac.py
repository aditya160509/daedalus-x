"""The track near the lens: the worn road and the water of NVIDIA's Rally (`nvidia/rally`, unchanged), laid on Silverstone.

`paving.py` gives a road a history: stones, paver joints, cracks sealed with bitumen, patches, tyre marks, and where water
stays. `wet.py` wets each of them in its own way. What is ours: where it lies, how a race track differs from a forest road,
and the rubber on the line that our own cars drive.
"""

import os
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

KIT = Path(__file__).parent / "nvidia" / "rally"
LIBRARY = [Path(sys.argv[1]).resolve().parent if len(sys.argv) > 1 else Path()]  # the photographed surfaces, CC0 (setup.sh)
WET = 0.62


def ready() -> bool:
    for folder in (os.environ.get("C2V_ASSETS"), LIBRARY[0] / "surfaces"):
        if folder and (Path(folder) / "index.json").exists():
            os.environ["C2V_ASSETS"] = str(Path(folder).resolve())
            return True
    return False


def lay(o, name: str, s, wide, drive, seed: int, wet=WET, cell=0.03) -> None:
    """Gives a stretch of road (points with `s` along, `d` to the left of its middle) its surface.

    The same stretch for every picture of a shot: so it is made once, kept, and taken from there.
    """
    kept = Path(tempfile.gettempdir()) / f"tarmac-{name}-{seed}-{s[0]:.0f}-{s[1]:.0f}-{wet:.2f}-{cell}.blend"
    if not kept.exists():
        make(o, name, s, wide, drive, seed, wet, cell)
        part = kept.with_suffix(f".{os.getpid()}.blend")
        bpy.data.libraries.write(str(part), {o.data.materials[0]}, fake_user=True, compress=False)
        os.replace(part, kept)
        return
    with bpy.data.libraries.load(str(kept)) as (there, here):
        here.materials = [m for m in there.materials if m.startswith("TARMAC")]
    only(o, here.materials[0])


def make(o, name, s, wide, drive, seed, wet, cell) -> None:
    sys.path[:0] = [str(KIT / "scene" / "kit"), str(KIT / "water")]
    import paving
    import wet as water

    long = s[1] - s[0]
    here = [(float(a), float(w)) for a, w in wide]
    middle = float(np.median(drive))
    p = paving.Paving("asphalt_aged", s=s, width=here, seed=seed, cell=cell, aggregate="coarse", name="TARMAC_" + name, verge="grass",
                      shoulder=0.0, margin=0.0, tracks=(middle - 0.85, middle + 0.85), track_w=1.1, laid=2)  # fmt: skip
    # a race track: laid by machines, looked after, sealed at once where it opens, and black where they brake
    paving.cracks(p, long=0.25, cross=17.0, alligator=0.02, edge=0.05, joint=0.5, fill=0.9, grass=0.0)
    paving.patches(p, per_100m=2.5, potholes=0.0, blobs=0.1, over_alligator=0.1, sealed=0.8)
    paving.seams(p, share=0.6, patch_edges=0.9, age=0.5)
    paving.paint(p, centre=None, edge=True, line_w=0.15, inset=0.28, wear=0.45)
    paving.marks(p, skids=5.0, rubber=[(s[0], s[0] + 0.45 * long, 0.8), (s[0] + 0.45 * long, s[1], 0.95)])
    paving.deposits(p, grit=0.12, stones=False, leaves=0.0)
    o.data.materials.clear()
    paving.surface(o, p, relief="bump", far=(14.0, 70.0), loose=False)
    if wet > 0:
        water.wetten(o, wet, kind="asphalt", uneven=0.45, sheen=0.4, seed=float(seed % 97))
    look = next(m for m in o.data.materials if m and m.name.startswith("TARMAC"))
    only(o, look)
    lighter(look)


def lighter(look) -> None:
    """Every stone for the eye, one grey for light that only comes by: a third of the time and no difference in the picture."""
    tree = look.node_tree
    out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    full = out.inputs["Surface"].links[0].from_socket
    plain, both = tree.nodes.new("ShaderNodeBsdfPrincipled"), tree.nodes.new("ShaderNodeMixShader")
    plain.inputs["Base Color"].default_value, plain.inputs["Roughness"].default_value = (0.035, 0.035, 0.037, 1), 0.3
    tree.links.new(tree.nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], both.inputs[0])
    tree.links.new(plain.outputs[0], both.inputs[1])
    tree.links.new(full, both.inputs[2])
    tree.links.new(both.outputs[0], out.inputs["Surface"])


def only(o, look) -> None:
    o.data.materials.clear()
    o.data.materials.append(look)
    o.data.polygons.foreach_set("material_index", np.zeros(len(o.data.polygons), np.int32))
