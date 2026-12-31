"""Points map (item 173): race points gained by moving each point of the car's surface.

Chain: adjoint dCd per wall movement -> dCdA -> race time (`dynamics` through `pointsplan`) ->
expected points (`pointsplan.score_setup`). One value answers one question: what happens if a smooth
bump with this vertex at its centre, moving 1 cm2 of surface on each side of the car by 0.1 mm along
the outward normal, is added? Positive means pulling the surface out gains points; negative means
pushing it in gains the same amount.

Files, written by `export`. Unpacked into `data/designs/<design>/pointsmap/` they are served at
`/v1/pointsmap/{design}` and `/v1/pointsmap/{design}/bin`:

- `map.json`: `version`, `design`, `provenance`, `check` (null until the patches were re-solved),
  `arrays`, `reasons`, `scale`, `patches`, `baseline`, `adjoint`, `assumptions`.
  `arrays.<name>` is `{offset, length, type}`: byte offset into `map.bin`, element count, and
  `f32`, `u32` or `u8`. All little-endian, every array starts on a 4-byte boundary.
- `map.bin` arrays, for the whole car (half model mirrored about y = 0), metres, x downstream, z up:
  - `positions` f32, 3 per vertex; `indices` u32, 3 per triangle, wound so normals point out;
  - `points` f32, 1 per vertex: signed race points per 0.1 mm of outward movement;
  - `mask` u8, 1 per vertex: index into `reasons`; 0 is free, anything else is greyed;
  - `group` u8, 1 per vertex: index into `groups`.
- `scale.cd_per_point` and `scale.ms_per_point` turn `points` into dCd and milliseconds.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from daedalus import nominal, pointsplan, regions

FloatArray = NDArray[np.float64]

VERSION = 1
STEP_M = 1e-4
PATCH_AREA_M2 = 1e-4
# The bump (1 - r^2/R^2)^2 has volume height * pi R^2 / 3, which defines R for a 1 cm2 patch.
RADIUS_M = math.sqrt(3 * PATCH_AREA_M2 / math.pi)
CHECK_AMPLITUDE_M = 5e-4
CHECK_PATCHES = 3
SLOPE_STEP = 0.05
SIZE_RATIO = (0.5, 2.0)  # a re-solve must agree with the map within a factor of two

ASSUMPTIONS = (
    "First-order prediction: it holds for small changes, one at a time; gains do not add up.",
    "Steady adjoint of an averaged RANS solution, first-order upwind adjoint convection.",
    "Race time and points use the nominal car, an assumed thrust curve and an assumed field.",
    "Cutter reach assumes a 6 mm ball-nose cutter and setups from both sides, above and below.",
    "Not checked, so a person must: virtual cargo (T4.2), logo and number areas, wing chord, span.",
    "Mass is held constant: the mass change of a bump is ignored.",
)


def kernel_sum(
    centres: FloatArray,
    normals: FloatArray,
    faces: FloatArray,
    face_normals: FloatArray,
    weight: FloatArray,
    radius: float = RADIUS_M,
) -> FloatArray:
    """For each centre: sum of weight x bump height x (bump direction . face normal).

    Only faces on the same side of the part count, so a thin wing is not moved through itself. The
    mirrored bump on the other side of y = 0 is included, scaled so the peak stays one.
    """
    from scipy.spatial import cKDTree

    tree = cKDTree(faces)
    flip = np.array([1.0, -1.0, 1.0])
    out = np.zeros(len(centres))
    overlap = np.maximum(1 - (2 * centres[:, 1]) ** 2 / radius**2, 0) ** 2
    for start in range(0, len(centres), 1000):
        chunk = slice(start, start + 1000)
        for sign in (np.ones(3), flip):
            c, n = centres[chunk] * sign, normals[chunk] * sign
            near = tree.query_ball_point(c, radius)
            sizes = np.array([len(item) for item in near])
            if not sizes.sum():
                continue
            face = np.concatenate([np.asarray(item, int) for item in near])
            row = np.repeat(np.arange(len(c)), sizes)
            r2 = np.sum((faces[face] - c[row]) ** 2, axis=1) / radius**2
            along = np.sum(face_normals[face] * n[row], axis=1)
            value = np.where(along > 0, (1 - np.minimum(r2, 1)) ** 2 * along * weight[face], 0.0)
            out[chunk] += np.bincount(row, weights=value, minlength=len(c))
    return np.asarray(out / (1 + overlap))


def race_slopes(cda_m2: float) -> tuple[float, float]:
    """(milliseconds, expected points) per m2 of drag area for the nominal car at this drag area."""
    low, high = (
        pointsplan.score_setup(pointsplan.Setup(cda_m2=cda_m2 * (1 + s)))
        for s in (-SLOPE_STEP, SLOPE_STEP)
    )
    if low.time_s is None or high.time_s is None:
        raise ValueError("the nominal car does not finish at this drag area")
    span = 2 * SLOPE_STEP * cda_m2
    return (
        (high.time_s - low.time_s) * 1000 / span,
        (high.expected_points - low.expected_points) / span,
    )


def pick_patches(
    vertices: FloatArray,
    points: FloatArray,
    allowed: NDArray[np.bool_],
    group: NDArray[np.uint8],
) -> list[int]:
    """The strongest allowed vertex of each part, then the strongest left, never overlapping."""
    chosen: list[int] = []

    def best(candidates: NDArray[np.bool_]) -> None:
        clear = candidates.copy()
        for i in chosen:
            clear &= np.linalg.norm(vertices - vertices[i], axis=1) > 2 * RADIUS_M
        if clear.any():
            chosen.append(int(np.argmax(np.where(clear, np.abs(points), -1.0))))

    for g in np.unique(group):
        if len(chosen) < CHECK_PATCHES:
            best(allowed & (group == g))
    while len(chosen) < CHECK_PATCHES:
        before = len(chosen)
        best(allowed)
        if len(chosen) == before:
            break
    return chosen


def export(case: Path, design: Path, out: Path, primal_time: int) -> Path:
    """Turn a finished adjoint case into the points map, before its patches are checked."""
    from daedalus.adjoint import bump, sensitivity_field, wall_patches
    from daedalus.viz.binary import _Buffer, _triangles, mirror_triangles

    manifest = json.loads((case / "daedalus_manifest.json").read_text())
    result = json.loads((case / "daedalus_result.json").read_text())
    adjoint = json.loads((case / "adjoint.json").read_text())
    area = float(manifest["reference"]["Aref_full_m2"])
    cd = float(result["cd_mean"])
    field = sensitivity_field(case)

    vertices: list[FloatArray] = []
    triangles: list[NDArray[np.int64]] = []
    normals: list[FloatArray] = []
    group: list[NDArray[np.uint8]] = []
    centres: list[FloatArray] = []
    face_normals: list[FloatArray] = []
    weight: list[FloatArray] = []
    offset = 0
    groups: list[str] = []
    for index, (name, patch) in enumerate(wall_patches(case, (field,)).items()):
        faces = patch.compute_cell_sizes().compute_normals(
            cell_normals=True,
            point_normals=False,
            consistent_normals=False,
            auto_orient_normals=False,
        )
        # OpenFOAM's boundary normals leave the air, so they point into the car.
        out_of_car = -np.asarray(faces.cell_data["Normals"], float)
        centres.append(np.asarray(faces.cell_centers().points, float))
        face_normals.append(out_of_car)
        # The solver differentiates along its own normal, which points into the car.
        weight.append(
            -np.asarray(faces.cell_data[field], float) * np.asarray(faces.cell_data["Area"], float)
        )
        pts, tris, _ = _triangles(patch)
        tris = tris[:, ::-1]
        cross = np.cross(pts[tris[:, 1]] - pts[tris[:, 0]], pts[tris[:, 2]] - pts[tris[:, 0]])
        normal = np.zeros_like(pts)
        for corner in range(3):
            np.add.at(normal, tris[:, corner], cross)
        vertices.append(pts)
        triangles.append(tris + offset)
        normals.append(normal / np.maximum(np.linalg.norm(normal, axis=1), 1e-30)[:, None])
        group.append(np.full(len(pts), index, np.uint8))
        groups.append(name)
        offset += len(pts)
    v, t, n, g = (
        np.vstack(vertices),
        np.vstack(triangles),
        np.vstack(normals),
        np.concatenate(group),
    )
    c, fn, w = np.vstack(centres), np.vstack(face_normals), np.concatenate(weight)
    if not np.all(np.isfinite(w)):
        raise ValueError("the adjoint sensitivity is not finite: the adjoint solve diverged")

    cd_per_m = kernel_sum(v, n, c, fn, w)
    ms_per_cda, points_per_cda = race_slopes(cd * area)
    points = cd_per_m * STEP_M * area * points_per_cda
    codes = regions.mask(design, v, n, points > 0, STEP_M)

    from scipy.spatial import cKDTree

    wheels = [m for label, m in regions.load_parts(design).items() if "wheel" in label.lower()]
    allowed = codes == regions.FREE
    if wheels:
        wheel_points = np.vstack([regions._samples(m) for m in wheels])
        allowed = allowed & (cKDTree(wheel_points).query(v)[0] > RADIUS_M)
    allowed &= v[:, 2] > float(manifest["config"]["ground_offset_m"]) + 1e-3
    patches = []
    for i in pick_patches(v, points, allowed, g):
        # The re-solve moves everything inside the bump, so predict exactly that movement.
        move = bump(c, v[i], n[i], RADIUS_M, float(manifest["config"]["ground_offset_m"]))
        patches.append(
            {
                "group": groups[g[i]],
                "centre_m": v[i].tolist(),
                "normal": n[i].tolist(),
                "radius_m": RADIUS_M,
                "points": float(points[i]),
                "predicted_cd_per_m": float(np.sum(w * np.sum(move * fn, axis=1))),
            }
        )

    full_v, full_t = mirror_triangles(v, t)
    buffer = _Buffer()
    arrays = {
        "positions": buffer.add(full_v.astype(np.float32).ravel()),
        "indices": buffer.add(full_t.astype(np.uint32).ravel()),
        "points": buffer.add(np.tile(points, 2).astype(np.float32)),
        "mask": buffer.add(np.tile(codes, 2)),
        "group": buffer.add(np.tile(g, 2)),
    }
    free = np.abs(points[codes == regions.FREE])
    meta = {
        "version": VERSION,
        "design": design.name,
        "provenance": "simulated",
        "check": None,
        "arrays": arrays,
        "groups": groups,
        "reasons": list(regions.REASONS),
        "scale": {
            "step_mm": STEP_M * 1000,
            "patch_area_cm2": PATCH_AREA_M2 * 1e4,
            "cd_per_point": 1 / (area * points_per_cda),
            "ms_per_point": ms_per_cda / points_per_cda,
            "range": float(np.percentile(free, 99)) if free.size else 0.0,
            "free_share": float(np.mean(codes == regions.FREE)),
        },
        "patches": patches,
        "primal_time": primal_time,
        "baseline": {
            "cd": cd,
            "cd_ci95": result["cd_ci95"],
            "cda_m2": cd * area,
            "speed_m_s": manifest["config"]["speed_m_s"],
            "cells": result["cells"],
            "acceptance": result["acceptance"],
            "race_time_s": pointsplan.score_setup(pointsplan.Setup(cda_m2=cd * area)).time_s,
        },
        "adjoint": adjoint,
        "assumptions": [*manifest["assumptions"], *ASSUMPTIONS, nominal.ASSUMPTIONS[-1]],
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "map.bin").write_bytes(b"".join(buffer.chunks))
    (out / "map.json").write_text(json.dumps(meta, indent=2, allow_nan=False))
    return out


def verdict(patches: list[dict[str, Any]], checks: list[dict[str, Any]]) -> dict[str, Any]:
    """The go-or-stop test: does re-solving each moved patch agree with the map?

    PASS needs every patch to change drag in the predicted direction, by between half and twice the
    predicted amount, and by more than the solver's own scatter. Anything else is a FAIL.
    """
    rows: list[dict[str, Any]] = []
    for patch in patches:
        solved = {
            math.copysign(1, c["bump"]["amplitude_m"]): c
            for c in checks
            if np.allclose(c["bump"]["centre_m"], patch["centre_m"], atol=1e-9)
        }
        row: dict[str, Any] = {
            "group": patch["group"],
            "centre_m": patch["centre_m"],
            "predicted_cd_per_mm": patch["predicted_cd_per_m"] / 1000,
            "measured_cd_per_mm": None,
            "scatter_cd_per_mm": None,
            "ratio": None,
        }
        rows.append(row)
        if set(solved) != {1.0, -1.0}:
            row["result"] = "not solved"
            continue
        out, into = solved[1.0], solved[-1.0]
        span = (out["bump"]["amplitude_m"] - into["bump"]["amplitude_m"]) * 1000
        measured = (out["cd"] - into["cd"]) / span
        scatter = math.hypot(*((c["cd_ci95"][1] - c["cd_ci95"][0]) / 2 for c in (out, into))) / span
        ratio = measured / row["predicted_cd_per_mm"] if row["predicted_cd_per_mm"] else math.inf
        row |= {"measured_cd_per_mm": measured, "scatter_cd_per_mm": scatter, "ratio": ratio}
        if not (out["mesh_ok"] and into["mesh_ok"]):
            row["result"] = "moved mesh failed its checks"
        elif abs(measured) <= scatter:
            row["result"] = "change too small to measure"
        elif ratio < 0:
            row["result"] = "wrong direction"
        elif not SIZE_RATIO[0] <= ratio <= SIZE_RATIO[1]:
            row["result"] = "right direction, wrong size"
        else:
            row["result"] = "agrees"
    passed = len(rows) >= CHECK_PATCHES and all(r["result"] == "agrees" for r in rows)
    return {"state": "pass" if passed else "fail", "patches": rows}


def markdown(meta: dict[str, Any]) -> str:
    """The map's numbers as a GitHub job summary."""
    scale, base, adjoint = meta["scale"], meta["baseline"], meta["adjoint"]

    def show(x: float | None) -> str:
        return "-" if x is None else f"{x:+.5f}"

    drops = ", ".join(f"{k} {v:.0f}x" for k, v in adjoint["residual_drop"].items())
    lines = [
        f"Cd {base['cd']:.4f} on {base['cells']} cells. Adjoint residuals fell: {drops}.",
        f"Strongest free area: {scale['range']:.3f} points per 0.1 mm over 1 cm2 "
        f"({scale['free_share']:.0%} of vertices are free to move).",
        "",
    ]
    if meta["check"] is None:
        lines += [
            "| Patch | Centre (mm) | Points per 0.1 mm | Predicted dCd per mm |",
            "|---|---|---|---|",
        ]
        lines += [
            f"| {p['group']} | {', '.join(f'{x * 1000:.1f}' for x in p['centre_m'])} "
            f"| {p['points']:+.3f} | {p['predicted_cd_per_m'] / 1000:+.5f} |"
            for p in meta["patches"]
        ]
        lines += ["", "Not checked yet: the patches still have to be moved and solved again."]
    else:
        lines += [
            f"**Go-or-stop test: {meta['check']['state'].upper()}**",
            "",
            "| Patch | Map dCd per mm | Re-solved | Scatter | Ratio | Result |",
            "|---|---|---|---|---|---|",
        ]
        lines += [
            f"| {r['group']} | {show(r['predicted_cd_per_mm'])} | {show(r['measured_cd_per_mm'])} "
            f"| {show(r['scatter_cd_per_mm'])} "
            f"| {'-' if r['ratio'] is None else format(r['ratio'], '.2f')} | {r['result']} |"
            for r in meta["check"]["patches"]
        ]
    return "\n".join([*lines, "", "Simulated. Not physical validation."]) + "\n"
