"""Item 122: 3D stress of the body with CalculiX.

The solve (ccx) runs on GitHub Actions (.github/workflows/stress.yml), not on a team laptop.
The mesh is small cubes filling the CFD surface, which tolerates the small gaps in that STL.

The loads and the foam stiffness are assumptions until the team measures them.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]
YOUNGS_MPA = 100.0  # model-block foam: assumed, not measured
POISSON = 0.3
SUPPORT_RADIUS_MM = 4.0


@dataclass(frozen=True)
class LoadCase:
    name: str
    force_n: tuple[float, float, float]
    nodes: IntArray  # zero-based, the force is shared between them


def supports(points_mm: FloatArray, axles_mm: list[tuple[float, float]]) -> IntArray:
    """Nodes around each axle line (x, z); the lowest nodes there if the body has no hole."""
    found: list[IntArray] = []
    for x, z in axles_mm:
        near = np.flatnonzero(
            np.hypot(points_mm[:, 0] - x, points_mm[:, 2] - z) < SUPPORT_RADIUS_MM
        )
        if not near.size:
            strip = np.flatnonzero(np.abs(points_mm[:, 0] - x) < SUPPORT_RADIUS_MM)
            near = strip[points_mm[strip, 2] < points_mm[strip, 2].min() + 1]
        found.append(near)
    return np.unique(np.concatenate(found))


def load_cases(points_mm: FloatArray, axles_mm: list[tuple[float, float]]) -> list[LoadCase]:
    x, z = points_mm[:, 0], points_mm[:, 2]
    nose = np.flatnonzero(x < x.min() + 2)
    middle = sum(a[0] for a in axles_mm) / len(axles_mm)
    strip = np.flatnonzero(np.abs(x - middle) < 5)
    top = strip[z[strip] > z[strip].max() - 1.5]
    return [
        LoadCase("Caught at the finish: 20 N on the nose", (20.0, 0.0, 0.0), nose),
        LoadCase("Handled: 10 N pressed on top, mid-car", (0.0, 0.0, -10.0), top),
    ]


def _listing(ids: IntArray) -> str:
    return "\n".join(", ".join(str(i + 1) for i in ids[k : k + 8]) for k in range(0, len(ids), 8))


def write_case(
    path: Path,
    points_mm: FloatArray,
    bricks: IntArray,
    fixed: IntArray,
    cases: list[LoadCase],
    youngs_mpa: float = YOUNGS_MPA,
) -> None:
    """A CalculiX deck in mm, N and MPa with 8-node bricks (zero-based, Abaqus order)."""
    lines = ["*NODE, NSET=NALL"]
    lines += [f"{i}, {p[0]:.6f}, {p[1]:.6f}, {p[2]:.6f}" for i, p in enumerate(points_mm, 1)]
    # C3D8I: the incompatible-mode brick, which does not lock in bending.
    lines.append("*ELEMENT, TYPE=C3D8I, ELSET=EALL")
    lines += [f"{i}, {', '.join(str(n + 1) for n in row)}" for i, row in enumerate(bricks, 1)]
    lines += [
        "*NSET, NSET=FIXED",
        _listing(fixed),
        "*MATERIAL, NAME=FOAM",
        "*ELASTIC",
        f"{youngs_mpa}, {POISSON}",
        "*SOLID SECTION, ELSET=EALL, MATERIAL=FOAM",
        "*BOUNDARY",
        "FIXED, 1, 3",
    ]
    for case in cases:
        if not case.nodes.size:
            raise ValueError(f"no nodes found for load case: {case.name}")
        lines += ["*STEP", "*STATIC", "*CLOAD, OP=NEW"]
        for axis, force in enumerate(case.force_n, 1):
            if force:
                share = force / case.nodes.size
                lines += [f"{n + 1}, {axis}, {share:.9g}" for n in case.nodes]
        lines += ["*NODE PRINT, NSET=NALL", "U", "*EL PRINT, ELSET=EALL", "S", "*END STEP"]
    path.write_text("\n".join(lines) + "\n")


def read_dat(path: Path) -> list[dict[str, float]]:
    """Largest movement and von Mises stress of each step in a CalculiX .dat file."""
    moves: list[list[float]] = []
    stresses: list[list[float]] = []
    current: list[float] | None = None
    kind = ""
    for line in path.read_text().splitlines():
        head = line.strip()
        if head.startswith(("displacements", "stresses")):
            kind = head.split()[0]
            current = []
            (moves if kind == "displacements" else stresses).append(current)
            continue
        parts = head.split()
        if current is None or not parts:
            continue
        if not parts[0].isdigit():
            current = None  # another section of the file starts here
            continue
        if kind == "displacements":
            current.append(math.hypot(*(float(v) for v in parts[1:4])))
        else:
            try:
                sxx, syy, szz, sxy, sxz, syz = (float(v) for v in parts[2:8])
            except ValueError as error:
                raise ValueError(f"unexpected line in the solver output: {head!r}") from error
            normal = (sxx - syy) ** 2 + (syy - szz) ** 2 + (szz - sxx) ** 2
            current.append(math.sqrt(normal / 2 + 3 * (sxy**2 + sxz**2 + syz**2)))
    if not moves or len(moves) != len(stresses):
        raise ValueError("the solver wrote no complete results")
    return [
        {
            "max_move_mm": max(u),
            "stress_p99_mpa": float(np.percentile(s, 99)),
            "stress_max_mpa": max(s),
        }
        for u, s in zip(moves, stresses, strict=True)
    ]


def voxel_mesh(stl: Path, size_mm: float) -> tuple[FloatArray, IntArray]:
    """Cubes of `size_mm` whose centres lie inside an STL given in metres.

    A vertical ray up each column counts +1 entering a solid and -1 leaving it, by the face
    direction, so faces shared by touching solids cancel.
    """
    import pyvista as pv
    from vtkmodules.vtkCommonCore import vtkIdList, vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator

    surface: Any = pv.read(stl).scale(1000, inplace=False)
    low, high = np.array(surface.bounds[::2]), np.array(surface.bounds[1::2])
    nx, ny, nz = (int(n) for n in np.ceil((high - low) / size_mm))
    corner = np.asarray(surface.points, dtype=np.float64)[surface.faces.reshape(-1, 4)[:, 1:]]
    upward = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])[:, 2]
    locator = vtkStaticCellLocator()
    locator.SetDataSet(surface)
    locator.BuildLocator()
    hits, cells = vtkPoints(), vtkIdList()
    heights = low[2] + (np.arange(nz) + 0.5) * size_mm
    inside: list[IntArray] = []
    for i in range(nx):
        for j in range(ny):
            # Retry a hair to one side when a ray grazes an edge and the crossings do not pair.
            for nudge in (1.1e-4, 3.7e-3, -5.3e-3):
                x = low[0] + (i + 0.5) * size_mm + nudge
                y = low[1] + (j + 0.5) * size_mm + nudge * 0.7
                locator.IntersectWithLine(
                    [x, y, low[2] - 1], [x, y, high[2] + 1], 1e-9, hits, cells
                )
                z = np.array([hits.GetPoint(k)[2] for k in range(hits.GetNumberOfPoints())])
                step = -np.sign([upward[cells.GetId(k)] for k in range(cells.GetNumberOfIds())])
                order = np.argsort(z)
                depth = np.concatenate([[0], np.cumsum(step[order])])
                if depth[-1] == 0:
                    k = np.flatnonzero(depth[np.searchsorted(z[order], heights)] > 0)
                    inside.append(np.column_stack([np.full(k.size, i), np.full(k.size, j), k]))
                    break
    found = np.concatenate(inside) if inside else np.empty((0, 3), dtype=np.int64)
    if not found.size:
        raise ValueError("no material found inside the surface")
    corners = np.array(
        [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]]
    )
    used, bricks = np.unique(
        (found[:, None, :] + corners).reshape(-1, 3), axis=0, return_inverse=True
    )
    points = np.asarray(low + used * size_mm, dtype=np.float64)
    return points, np.asarray(bricks, dtype=np.int64).reshape(-1, 8)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--size-mm", type=float, default=1.0)
    parser.add_argument("--youngs-mpa", type=float, default=YOUNGS_MPA)
    args = parser.parse_args(argv)
    record = json.loads((args.design / "geometry.json").read_text())
    axles = [(a["origin"][0] * 1000, a["origin"][2] * 1000) for a in record["axles"].values()]
    points, bricks = voxel_mesh(args.design / "cfd/body.stl", args.size_mm)
    cases = load_cases(points, axles)
    args.out.mkdir(parents=True, exist_ok=True)
    write_case(
        args.out / "body.inp", points, bricks, supports(points, axles), cases, args.youngs_mpa
    )
    subprocess.run(["ccx", "body"], cwd=args.out, check=True)  # noqa: S607
    found = read_dat(args.out / "body.dat")
    result = {
        "design": args.design.name,
        "provenance": "simulated",
        "youngs_mpa": args.youngs_mpa,
        "element_mm": args.size_mm,
        "nodes": len(points),
        "elements": len(bricks),
        "cases": [{"name": c.name, **r} for c, r in zip(cases, found, strict=True)],
    }
    (args.out / "stress.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
