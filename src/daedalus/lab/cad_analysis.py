"""Measurements that need the CAD solids: wall thickness, machinability, chamber and wing chords.

Items 107, 108 and 114. Runs in the helper process (the CAD kernel is large). Everything is in
the engineering frame in millimetres: x from the nose, y sideways, z up.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
SAMPLES = 8000
OPPOSING = -0.5  # two surfaces form a wall only when they roughly face away from each other
SKIN_MM = 1e-3
MACHINE_DIRECTIONS = {
    "left": (0, 1, 0),
    "right": (0, -1, 0),
    "top": (0, 0, 1),
    "bottom": (0, 0, -1),
}


def _first_hits(
    mesh: trimesh.Trimesh, starts: FloatArray, directions: FloatArray, reach: float = 400.0
) -> tuple[FloatArray, NDArray[np.int64]]:
    """Distance and face of the first surface along each ray (inf and -1 when nothing is hit)."""
    import pyvista as pv
    from vtkmodules.vtkCommonCore import vtkIdList, vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator

    locator = vtkStaticCellLocator()
    locator.SetDataSet(pv.make_tri_mesh(mesh.vertices, mesh.faces))
    locator.BuildLocator()
    distance = np.full(len(starts), np.inf)
    face = np.full(len(starts), -1, dtype=np.int64)
    hits, cells = vtkPoints(), vtkIdList()
    for i, (start, direction) in enumerate(zip(starts, directions, strict=True)):
        end = start + reach * direction
        # All crossings, nearest first.
        locator.IntersectWithLine(start.tolist(), end.tolist(), 1e-6, hits, cells)
        if cells.GetNumberOfIds():
            distance[i] = np.linalg.norm(np.asarray(hits.GetPoint(0)) - start)
            face[i] = cells.GetId(0)
    return distance, face


def wall_thickness(
    mesh: trimesh.Trimesh, points: FloatArray, faces: NDArray[np.int64]
) -> FloatArray:
    """Material depth behind each surface point; inf where the far side is not a facing wall."""
    normals = mesh.face_normals[faces]
    distance, hit = _first_hits(mesh, points - SKIN_MM * normals, -normals)
    facing = np.einsum("ij,ij->i", mesh.face_normals[hit], normals) < OPPOSING
    return np.where((hit >= 0) & facing, distance + SKIN_MM, np.inf)


def unreachable(
    mesh: trimesh.Trimesh, points: FloatArray, faces: NDArray[np.int64], names: tuple[str, ...]
) -> NDArray[np.bool_]:
    """Points no straight tool can touch from any of the named directions."""
    normals = mesh.face_normals[faces]
    reached = np.zeros(len(points), dtype=bool)
    for name in names:
        d = np.asarray(MACHINE_DIRECTIONS[name], dtype=np.float64)
        visible = np.flatnonzero(~reached & (normals @ d > -0.02))
        distance, _ = _first_hits(
            mesh, points[visible] + SKIN_MM * normals[visible], np.tile(d, (len(visible), 1))
        )
        reached[visible[np.isinf(distance)]] = True
    return ~reached


def _to_frame(mesh: trimesh.Trimesh, transform: dict[str, Any]) -> trimesh.Trimesh:
    rotation = np.asarray(transform["rotation"], dtype=np.float64)
    shift = np.asarray(transform["translation_m"], dtype=np.float64) * 1000
    mesh.vertices = mesh.vertices @ rotation.T + shift
    return mesh


def _where(points: FloatArray, values: FloatArray, count: int = 8) -> list[list[float]]:
    """The worst places, at least 5 mm apart, as [x, y, z, value]."""
    out: list[list[float]] = []
    for i in np.argsort(values):
        if not np.isfinite(values[i]) or len(out) == count:
            break
        if all(np.linalg.norm(points[i] - np.array(o[:3])) > 5 for o in out):
            out.append([*points[i].round(1).tolist(), round(float(values[i]), 2)])
    return out


def _chamber(solid: Any, transform: dict[str, Any]) -> dict[str, float] | None:
    from build123d import GeomType

    rotation = np.asarray(transform["rotation"], dtype=np.float64)
    shift = np.asarray(transform["translation_m"], dtype=np.float64) * 1000
    found = []
    for face in solid.faces().filter_by(GeomType.CYLINDER):
        axis = rotation @ np.asarray(tuple(face.axis_of_rotation.direction), dtype=np.float64)
        if 8.0 < face.radius < 10.5 and abs(axis[0]) > 0.9:
            box = face.bounding_box()
            corners = np.array([tuple(box.min), tuple(box.max)]) @ rotation.T + shift
            origin = rotation @ np.asarray(tuple(face.axis_of_rotation.position)) + shift
            found.append((face.radius, axis, corners, origin))
    if not found:
        return None
    start = min(float(c[:, 0].min()) for _, _, c, _ in found)
    end = max(float(c[:, 0].max()) for _, _, c, _ in found)
    radius, axis, _, origin = found[0]
    return {
        "diameter_mm": 2 * float(radius),
        "depth_mm": end - start,
        "angle_deg": math.degrees(math.asin(min(1.0, abs(float(axis[2]))))),
        "start_x_mm": start,
        "end_x_mm": end,
        "axis_y_mm": float(origin[1]),
        "axis_z_mm": float(origin[2]),
    }


def _chords(mesh: trimesh.Trimesh, stations: int = 12) -> list[float]:
    """Stream-wise extent of spanwise slices, away from the centre supports and the tips."""
    half = float(mesh.bounds[1][1])
    chords = []
    for y in np.linspace(0.35, 0.92, stations) * half:
        cut = mesh.section(plane_origin=(0, float(y), 0), plane_normal=(0, 1, 0))
        if cut is not None:
            chords.append(float(np.ptp(cut.vertices[:, 0])))
    return chords


def analyse(step: Path, geometry: Path, cutter_mm: float) -> dict[str, Any]:
    from build123d import import_step

    from daedalus.geometry import _labelled_solids, _tessellate

    record = json.loads(geometry.read_text())
    transform = record["transform"]
    groups = {p["label"]: p["group"] for p in record["parts"]}
    solids = _labelled_solids(import_step(step))
    bodies = [s for label, s in solids if groups.get(label) == "body"]
    if not bodies:
        raise ValueError("this design has no body part")
    body = max(bodies, key=lambda s: s.volume)
    mesh = _to_frame(_tessellate(body, 0.05), transform)
    points, faces = trimesh.sample.sample_surface(mesh, SAMPLES, seed=0)
    points, faces = np.asarray(points), np.asarray(faces)
    thickness = wall_thickness(mesh, points, faces)
    normals = mesh.face_normals[faces]

    chamber = _chamber(body, transform)
    # The chamber is drilled, not milled: leave its inside out of the machining check.
    milled = np.ones(len(points), dtype=bool)
    chamber_wall = None
    if chamber:
        radial = np.hypot(points[:, 1] - chamber["axis_y_mm"], points[:, 2] - chamber["axis_z_mm"])
        inside = (radial < chamber["diameter_mm"] / 2 + 0.1) & (
            points[:, 0] >= chamber["start_x_mm"] - 0.1
        )
        milled = ~inside
        bore = inside & (np.abs(normals[:, 0]) < 0.3) & np.isfinite(thickness)
        chamber_wall = float(thickness[bore].min()) if bore.any() else None

    sides = unreachable(mesh, points[milled], faces[milled], ("left", "right"))
    all_four = unreachable(mesh, points[milled], faces[milled], tuple(MACHINE_DIRECTIONS))
    gap, hit = _first_hits(mesh, points + SKIN_MM * normals, normals)
    facing = np.einsum("ij,ij->i", mesh.face_normals[hit], normals) < OPPOSING
    narrow = milled & (hit >= 0) & facing & (gap < cutter_mm)

    wings = {}
    for group in ("front_wing", "rear_wing"):
        parts = [s for label, s in solids if groups.get(label) == group]
        chords = [c for s in parts for c in _chords(_to_frame(_tessellate(s, 0.05), transform))]
        if chords:
            wings[group] = [min(chords), max(chords)]
    halo = [p for p in record["parts"] if "halo" in p["label"].lower()]
    finite = thickness[np.isfinite(thickness)]
    return {
        "thinnest_mm": float(finite.min()) if finite.size else None,
        "typical_thin_mm": float(np.percentile(finite, 2)) if finite.size else None,
        "below_3_5_percent": float(100 * np.mean(thickness < 3.5)),
        "thin_places": _where(points, np.where(thickness < 3.5, thickness, np.inf)),
        "chamber": chamber,
        "chamber_wall_mm": chamber_wall,
        "unreachable_two_sides_percent": float(100 * np.mean(sides)),
        "unreachable_four_sides_percent": float(100 * np.mean(all_four)),
        "unreachable_places": points[milled][all_four][:: max(1, int(all_four.sum()) // 8)][:8]
        .round(1)
        .tolist(),
        "narrow_percent": float(100 * np.mean(narrow)),
        "narrow_places": _where(points, np.where(narrow, gap, np.inf)),
        "wing_chords_mm": wings,
        "halo_bottom_mm": float(min(p["bbox_min_m"][2] for p in halo) * 1000) if halo else None,
    }
