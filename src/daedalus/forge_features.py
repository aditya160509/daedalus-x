"""CAD-derived FORGE features. Samples are estimates, never proof of compliance.

Cylinder faces distinguish rolling width from chamfers. Halo measurement requires an
explicitly named notch: unrelated circular fillets must not be chosen by proximity to a limit.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from numpy.typing import NDArray
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cylinder


def analytic_features(
    solids: list[tuple[str, Any]], rotation: NDArray[np.float64], translation_m: NDArray[np.float64]
) -> dict[str, dict[str, object]]:
    """Extract per-part features in the engineering frame, millimetres."""
    out: dict[str, dict[str, object]] = {}
    for label, solid in solids:
        values: dict[str, object] = {}
        if "wheel" in label.lower():
            cylinders = []
            for face in solid.faces():
                surface = BRepAdaptor_Surface(face.wrapped, True)
                if surface.GetType() != GeomAbs_Cylinder:
                    continue
                cylinder = surface.Cylinder()
                axis = rotation @ np.asarray(cylinder.Axis().Direction().Coord())
                if abs(axis[1]) < 0.9999:
                    continue
                vertices = np.array([tuple(v.center()) for v in face.vertices()])
                if len(vertices) < 2:
                    continue
                ys = (vertices @ rotation.T)[:, 1]
                cylinders.append((float(cylinder.Radius()), float(np.ptp(ys))))
            if cylinders:
                radius = max(r for r, _ in cylinders)
                # Disjoint outer bands do not prove a continuous contact width. Conservative:
                # take the widest individual constant-radius band, never sum across grooves.
                width = max(w for r, w in cylinders if abs(r - radius) < 1e-5)
                values.update(rolling_diameter_mm=radius * 2, rolling_width_mm=width)
        if "halo" in label.lower() and "notch" in label.lower():
            centres = set()
            for edge in solid.edges():
                curve = BRepAdaptor_Curve(edge.wrapped)
                if curve.GetType() != GeomAbs_Circle:
                    continue
                sweep = curve.LastParameter() - curve.FirstParameter()
                if sweep >= 2 * math.pi - 1e-5:
                    continue
                circle = curve.Circle()
                centre = rotation @ np.array(circle.Location().Coord()) + translation_m * 1000
                centres.add(tuple(round(float(v), 5) for v in centre))
            if len(centres) == 1:
                values["notch_height_mm"] = next(iter(centres))[2]
        if values:
            out[label] = values
    return out


AEROFOIL_RATIO = 4.0  # a wing section is at least this much longer than it is thick
WING_MESH_MM = 0.005  # chordal error of the wing mesh; the rule margins are hundredths of a mm


def _section_loops(triangles: NDArray[np.float64], y: float) -> list[NDArray[np.float64]]:
    """Separate outlines where the plane at span station `y` cuts the part: (x, z) segments."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    side = triangles[:, :, 1] > y
    crossed = triangles[side.any(axis=1) & ~side.all(axis=1)]
    if not len(crossed):
        return []
    ends = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        p, q = crossed[:, i], crossed[:, j]
        hit = (p[:, 1] > y) != (q[:, 1] > y)
        t = np.where(hit, (y - p[:, 1]) / np.where(hit, q[:, 1] - p[:, 1], 1.0), 0.0)
        ends.append((hit, (p + t[:, None] * (q - p))[:, [0, 2]]))
    hits = np.stack([h for h, _ in ends], axis=1)
    points = np.stack([p for _, p in ends], axis=1)
    segments = points[hits].reshape(-1, 2, 2)  # every crossed triangle is cut on two edges
    flat, index = np.unique(np.round(segments.reshape(-1, 2), 5), axis=0, return_inverse=True)
    index = index.reshape(-1, 2)
    graph = coo_matrix((np.ones(len(index)), (index[:, 0], index[:, 1])), shape=(len(flat),) * 2)
    _, label = connected_components(graph, directed=False)
    return [flat[index[label[index[:, 0]] == k]] for k in range(label.max() + 1)]


def _chord_and_thickness(outline: NDArray[np.float64]) -> tuple[float, float]:
    """Stream-wise chord, and the thickest gap between the surfaces square to the chord line."""
    points = outline.reshape(-1, 2)
    front, back = points[points[:, 0].argmin()], points[points[:, 0].argmax()]
    chord = float(back[0] - front[0])
    if chord <= 0:
        return 0.0, 0.0
    along = (back - front) / np.linalg.norm(back - front)
    s = (outline - front) @ along
    n = (outline - front) @ np.array([-along[1], along[0]])
    thickest = 0.0
    for at in np.linspace(s.min(), s.max(), 81)[1:-1]:
        cut = (s[:, 0] > at) != (s[:, 1] > at)
        s0, s1, n0, n1 = s[cut, 0], s[cut, 1], n[cut, 0], n[cut, 1]
        if len(s0) >= 2:
            thickest = max(thickest, float(np.ptp(n0 + (at - s0) / (s1 - s0) * (n1 - n0))))
    return chord, thickest


def wing_sections(vertices: NDArray[np.float64], faces: NDArray[np.int64]) -> dict[str, object]:
    """Chord and thickness of the aerofoil itself at 41 span stations, metres in, mm out.

    Each station is cut into separate outlines and the longest slender one is the wing, so a nose
    cone, support or end plate in the same CAD part no longer counts as wing. Stations where the
    wing has merged into another shape are left out and reported in `sampled_stations`.
    """
    triangles = vertices[faces] * 1000
    lower, upper = float(vertices[:, 1].min()) * 1000, float(vertices[:, 1].max()) * 1000
    found: list[tuple[float, float]] = []
    stations = np.linspace(lower, upper, 43)[1:-1]
    for y in stations:
        outlines = [_chord_and_thickness(loop) for loop in _section_loops(triangles, float(y))]
        slender = [(c, t) for c, t in outlines if t > 0 and c / t >= AEROFOIL_RATIO]
        if slender:
            found.append(max(slender))
    if not found:
        return {}
    sections = np.array(found)
    usual = np.median(sections, axis=0)
    # Both much longer and much thicker than the usual section: the wing has met the nose cone.
    # Shorter than half: only a support or the rounded tip was left at that station.
    merged = np.all(sections > 1.5 * usual, axis=1)
    wing = sections[~merged & (sections[:, 0] > 0.5 * usual[0])]
    return {
        "chord_min_mm": float(wing[:, 0].min()),
        "chord_max_mm": float(wing[:, 0].max()),
        "thickness_min_mm": float(wing[:, 1].min()),
        "thickness_max_mm": float(wing[:, 1].max()),
        "sampled_stations": len(wing),
        "stations": len(stations),
        "method": "aerofoil outlines at span stations; stations inside the nose are left out",
    }


def measure_design(design_dir: Any, source: Any) -> dict[str, dict[str, object]]:
    """Re-measure an existing immutable revision into a hash-bound derived sidecar."""
    import hashlib
    import json

    from build123d import import_step

    from daedalus.geometry import _labelled_solids, _tessellate, classify

    geometry_bytes = (design_dir / "geometry.json").read_bytes()
    geometry = json.loads(geometry_bytes)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    if source_hash != geometry["source_sha256"].removeprefix("sha256:"):
        raise ValueError("STEP source hash differs from this geometry revision")
    frame = geometry["transform"]
    rotation = np.asarray(frame["rotation"], dtype=np.float64)
    shift = np.asarray(frame["translation_m"], dtype=np.float64)
    if frame["source_units"] != "mm" or frame["scale_to_m"] != 0.001:
        raise ValueError("FORGE features require the recorded millimetre source frame")
    solids = _labelled_solids(import_step(source))
    features = analytic_features(solids, rotation, shift)
    for label, solid in solids:
        if classify(label) in ("front_wing", "rear_wing"):
            mesh = _tessellate(solid, WING_MESH_MM)
            vertices = (mesh.vertices @ rotation.T) * 0.001 + shift
            features.setdefault(label, {}).update(wing_sections(vertices, mesh.faces))
    from daedalus.forge_gauges import measure_car

    payload = {
        "version": 1,
        "geometry_sha256": hashlib.sha256(geometry_bytes).hexdigest(),
        "source_sha256": geometry["source_sha256"],
        "features": features,
        "gauges": measure_car(solids, geometry),
    }
    import tempfile
    from pathlib import Path

    # Unique temporary file + atomic replacement; readers never see half-written JSON.
    with tempfile.NamedTemporaryFile(mode="w", dir=design_dir, delete=False) as handle:
        temporary = Path(handle.name)
        json.dump(payload, handle)
    temporary.replace(design_dir / "forge-features.json")
    return features
