"""The pressure on the car, as a small block the site can look things up in.

    uv run --no-project --with numpy --with scipy python pressure.py <run folder>/vtk <out.bin>

The run is garuda_10mm_settled. Its flow is stored on a 4 mm grid, with the pressure coefficient.
Out come 60 x 22 x 32 whole numbers from 0 (-1.2) to 255 (+1.0) over x -0.02..0.22, z 0..0.066 and
y -0.048..0.048 metres. Points inside the car take the value of the nearest point in the air.
"""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt, map_coordinates

folder, out = Path(sys.argv[1]), Path(sys.argv[2])
meta = json.loads((folder / "velocity.json").read_text())
nx, ny, nz = meta["dims"]
raw = np.fromfile(folder / "velocity.bin", "<f2").astype(np.float32)
points = nx * ny * nz
valid = raw[: 4 * points].reshape(nz, ny, nx, 4)[..., 3] > 0.5
cp = raw[4 * points :].reshape(nz, ny, nx)
near = distance_transform_edt(~valid, return_distances=False, return_indices=True)
cp = cp[tuple(near)]
origin, step = meta["origin_m"], meta["spacing_m"]
x, z, y = np.linspace(-0.02, 0.22, 60), np.linspace(0, 0.066, 22), np.linspace(-0.048, 0.048, 32)
grid = np.meshgrid(y, z, x, indexing="ij")
at = [
    (grid[1] - origin[2]) / step[2],
    (grid[0] - origin[1]) / step[1],
    (grid[2] - origin[0]) / step[0],
]
value = map_coordinates(cp, at, order=1, mode="nearest")
value = (value + value[::-1]) / 2  # the car is symmetric, and so was the solution
out.write_bytes(np.clip((value + 1.2) / 2.2 * 255, 0, 255).astype("u1").tobytes())
print("Cp from", float(value.min()), "to", float(value.max()), "bytes", value.size)
