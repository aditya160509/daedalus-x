"""Where things lie in the resting pictures of the films, for the words of the page: 0 to 1 from the left and the top.

BLENDER_PYTHON apps/team/tools/places.py <car.npz>     writes apps/team/content/places.json

`parts`: the middle of each group of parts in the last picture of film B's first half. `plate`: the four corners of the
side pod in the last picture of film C, where a visitor sees their own name.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "cinema"))
CAR = sys.argv[1]
sys.argv = sys.argv[:1]
import parts  # noqa: E402
import race  # noqa: E402
from mathutils import Euler, Vector  # noqa: E402


def seen(eye, look, lens, p) -> list[float]:
    eye, look = Vector(eye), Vector(look)
    turn = (look - eye).to_track_quat("-Z", "Y").to_matrix().transposed()
    q = turn @ (Vector(p) - eye)
    half = 18 / lens
    return [round(0.5 + q.x / -q.z / half / 2, 4), round(0.5 - q.y / -q.z / half / 2 * 2.35, 4)]


data = np.load(CAR)
eye, look, lens, *_ = parts.eye_open(parts.COUNT["open"] - 1)
groups = {}
for name in sorted({k.split("/")[0] for k in data.files}):
    p = data[f"{name}/p"]
    middle = (p.min(0) + p.max(0)) / 2
    kind = name if name in parts.AWAY else name.split("_")[0]
    _, off, _ = parts.AWAY[kind]
    off = np.array(off, float)
    if kind in ("wheel", "bearing"):
        off[1] = math.copysign(off[1] * (0.45 if kind == "bearing" and abs(middle[1]) < 22 else 1), middle[1])
    groups[name] = seen(eye, look, lens, middle + off)
groups["cartridge"] = seen(eye, look, lens, Vector((118 + 66, 0, 31 + 33)))
eye, look, lens, *_ = race.eye_desk(race.COUNT["desk"] - 1)
slant = lambda x: -16.2 - (x - 50) * 12.7 / 36  # the pod widens towards the tail
plate = [seen(eye, look, lens, (x, slant(x), z)) for x, z in ((53, 16.2), (84.5, 16.2), (84.5, 7.8), (53, 7.8))]
(HERE / "content" / "places.json").write_text(json.dumps({"parts": groups, "plate": plate}, indent=1) + "\n")
print(json.dumps({"plate": plate, **{k: groups[k] for k in ("body", "nose", "halo", "rearwing", "wheel_front_right", "wheel_rear_right", "cartridge", "bearing_1")}}))
