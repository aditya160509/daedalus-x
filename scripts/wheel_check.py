"""One rolling wheel on a moving ground, solved like our car, to compare with a wind tunnel.

    uv run python scripts/wheel_check.py <base cell in m> <new run folder>

The wheel has the width to diameter ratio of the Fackrell and Harvey wheel (191 mm by 416 mm),
our diameter, and air thinned until the Reynolds number on diameter is 5.3e5. It is a flat sided
cylinder; the tested wheel had rounded shoulders.
"""

import json
import sys
from pathlib import Path

import trimesh

from daedalus import cfd

D = 0.0283  # m, our wheel
WIDTH = D * 191 / 416
RE = 5.3e5  # recalled for the experiment, not yet checked against the paper
CAR = {"length_m": 0.204298, "width_m": 0.0661, "height_m": 0.052982}  # same domain and boxes

cell, out = float(sys.argv[1]), Path(sys.argv[2])
design, x = out / "design", 0.048177  # the car's front axle
(design / "cfd").mkdir(parents=True)
wheel = trimesh.creation.cylinder(radius=D / 2, height=WIDTH, sections=180)
wheel.apply_transform(trimesh.transformations.rotation_matrix(1.5707963267948966, [1, 0, 0]))
wheel.apply_translation([x, 0, D / 2])
wheel.export(design / "cfd" / "wheels_front.stl")
axle = {"axis": [0, 1, 0], "origin": [x, 0, D / 2], "radius_m": D / 2}
geometry = CAR | {"frontal_area_m2": D * WIDTH, "axles": {"wheels_front": axle}}
(design / "geometry.json").write_text(json.dumps(geometry))

# The settings of the car's accepted run (garuda_10mm_settled), apart from the air's viscosity.
cfg = cfd.CaseConfig.preset(
    "final",
    speed_m_s=20.0,
    nu_m2_s=20 * D / RE,
    base_cell_m=cell,
    domain_cell_m=0.02,
    acceptance_mode="averaged",
    max_iterations=1800,
    startup_iterations=200,
    n_procs=4,
)
cfd.write_case(out / "case", design, cfg)
result = cfd.run_case(out / "case", cfg.n_procs)
print((out / "case" / "daedalus_result.json").read_text())
sys.exit(0 if result.succeeded else 1)
