"""The air of the site: lines traced through the solved flow itself, not through a coarse copy.

    uv run python apps/team/tools/air.py <solved case folder> <out.bin>

The case is the artifact of the accepted run (garuda_10mm_settled, 2.76 million cells, half a car).
Every line is 64 points of x, y, z, speed as whole numbers of 1/4096, in stage units (ten to the
metre... of a car ten times its size) with y up. Lines are in random order, so a weak device can
take the first few hundred and still see all of the car.
"""

import sys
from pathlib import Path

import numpy as np
import pyvista as pv

CASE, OUT = Path(sys.argv[1]), Path(sys.argv[2])
POINTS, HALF = 64, 520
U = 20.0
rng = np.random.default_rng(7)

(CASE / "case.foam").touch()
reader = pv.OpenFOAMReader(str(CASE / "case.foam"))
reader.set_active_time_value(reader.time_values[-1])
reader.cell_to_point_creation = True
flow = reader.read()["internalMesh"]
flow = flow.clip_box((-0.12, 0.62, -0.001, 0.12, 0.0, 0.16), invert=False, crinkle=True)
flow.set_active_vectors("U", preference="point")
print("cells near the car", flow.n_cells, flush=True)


def trace(seeds: np.ndarray, direction: str) -> list[np.ndarray]:
    found = flow.streamlines_from_source(
        pv.PolyData(seeds),
        vectors="U",
        integration_direction=direction,
        max_length=1.1,
        initial_step_length=0.3,
        max_step_length=0.6,
        max_steps=4000,
        terminal_speed=0.02,
    )
    speed = np.linalg.norm(found["U"], axis=1) / U
    lines, at = [], 0
    cells = found.lines
    while at < len(cells):
        ids = cells[at + 1 : at + 1 + cells[at]]
        lines.append(np.c_[found.points[ids], speed[ids]])
        at += cells[at] + 1
    return lines


# From in front, thickest where the car is, and from inside the wake, where the air turns.
n = 900
front = np.c_[
    rng.uniform(-0.07, -0.03, n),
    np.abs(rng.normal(0, 0.021, n)) + 0.0006,
    np.clip(np.abs(rng.normal(0.018, 0.02, n)), 0.0022, 0.085),
]
wake = np.c_[
    rng.uniform(0.05, 0.29, n), rng.uniform(0.001, 0.045, n), rng.uniform(0.0022, 0.056, n)
]
picked = []
for seeds, way, share in ((front, "forward", 0.66), (wake, "both", 0.34)):
    good = []
    for line in trace(seeds, way):
        length = np.linalg.norm(np.diff(line[:, :3], axis=0), axis=1).sum()
        if len(line) > 12 and length > 0.12:
            good.append(line)
    rng.shuffle(good)
    print(way, "usable", len(good), flush=True)
    picked += good[: int(HALF * share)]

out = []
for line in picked:
    keep = line[line[:, 0] < rng.uniform(0.34, 0.5)]
    if len(keep) < 8:
        continue
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(keep[:, :3], axis=0), axis=1))]
    at = np.linspace(0, d[-1], POINTS)
    x, y, z, s = (np.interp(at, d, keep[:, i]) for i in range(4))
    for side in (1, -1):  # the solved half and its mirror
        out.append(np.c_[x * 10, z * 10, -y * 10 * side, s])
rng.shuffle(out)
data = np.clip(np.round(np.array(out) * 4096), -32768, 32767).astype("<i2")
OUT.write_bytes(data.tobytes())
print("lines", len(out), "bytes", data.nbytes, "fastest", float(data[..., 3].max() / 4096))
