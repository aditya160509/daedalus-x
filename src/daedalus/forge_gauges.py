"""The scrutineers' gauges, held against the CAD.

Each measure repeats what a judge does with a gauge block, a plug, a 5 mm ball or by looking along
an axis, on the car's tessellated solids. Engineering frame in millimetres: x from the nose, y
sideways, z up from the track. The wheel gauges are the blocks drawn under T7.9.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from numpy.typing import NDArray

from daedalus.forge import PLANE_OFFSET_MM
from daedalus.forge_features import AEROFOIL_RATIO, _chord_and_thickness, _section_loops

FloatArray = NDArray[np.float64]
Gauged = dict[str, tuple[float, tuple[str, ...]]]

GAUGE_WIDTH_MM = 30.0  # each T7.9 block reaches this far out from the inner edge of the contact
BEHIND_FRONT_SLOPE = 1 / math.tan(math.radians(60))
AHEAD_OF_REAR_SLOPE = 1.0  # 45 degrees
WING_HALF_SPAN_MM = 25.0
STATIONS = 51
RUNNING_GEAR = ("wheel", "axle", "bearing")


class Car:
    """Triangles of every part, by label, with the wheels found."""

    def __init__(
        self, parts: dict[str, FloatArray], groups: dict[str, str], axles: dict[str, float]
    ):
        self.parts = parts
        self.groups = groups
        self.axles = axles
        wheels = [name for name in parts if _is_wheel(name)]
        self.wheels = {
            end: [w for w in wheels if abs(_middle(parts[w])[0] - x) < 5]
            for end, x in axles.items()
        }

    def others(self) -> dict[str, FloatArray]:
        """Everything but the wheels and what they turn on."""
        return {
            name: tri
            for name, tri in self.parts.items()
            if not any(word in name.lower() for word in RUNNING_GEAR)
            and self.groups.get(name) not in ("cartridge", "internal")
        }

    def group(self, group: str) -> dict[str, FloatArray]:
        return {n: t for n, t in self.parts.items() if self.groups.get(n) == group}


def _is_wheel(name: str) -> bool:
    return name.lower().startswith("wheel")


def _middle(triangles: FloatArray) -> FloatArray:
    points = triangles.reshape(-1, 3)
    return (points.min(axis=0) + points.max(axis=0)) / 2


def clip(triangles: FloatArray, axis: int, low: float, high: float) -> FloatArray:
    """Corner points of the triangles' parts between two planes square to `axis`.

    A linear function has its extremes over a clipped triangle at these points, so a minimum or
    maximum taken over them is exact for the tessellation.
    """
    points = [triangles.reshape(-1, 3)]
    for plane in (low, high):
        if not math.isfinite(plane):
            continue
        for i, j in ((0, 1), (1, 2), (2, 0)):
            p, q = triangles[:, i], triangles[:, j]
            crosses = (p[:, axis] - plane) * (q[:, axis] - plane) < 0
            p, q = p[crosses], q[crosses]
            t = (plane - p[:, axis]) / (q[:, axis] - p[:, axis])
            points.append(p + t[:, None] * (q - p))
    out = np.concatenate(points)
    keep = (out[:, axis] >= low - 1e-9) & (out[:, axis] <= high + 1e-9)
    return np.asarray(out[keep], dtype=np.float64)


def _worst(
    candidates: list[tuple[float, str]], largest: bool
) -> tuple[float, tuple[str, ...]] | None:
    if not candidates:
        return None
    value, name = (max if largest else min)(candidates)
    return float(value), (name,)


# --- wheels -----------------------------------------------------------------------------------


def _wheel_edges(triangles: FloatArray) -> tuple[float, float, float, float, float]:
    """Front and rear edge, side (+1 or -1), and inner and outer face from the middle."""
    points = triangles.reshape(-1, 3)
    side = 1.0 if points[:, 1].mean() > 0 else -1.0
    across = points[:, 1] * side
    return points[:, 0].min(), points[:, 0].max(), side, across.min(), across.max()


def wheel_gauges(car: Car) -> Gauged:
    """T7.9 blocks, T7.10 and T7.11, each as the tightest wheel."""
    found: dict[str, list[tuple[float, str]]] = {
        "wheel_clear_front_front": [],
        "wheel_clear_front_rear": [],
        "wheel_clear_rear_front": [],
        "wheel_clear_rear_rear": [],
    }
    heights: list[tuple[float, str]] = []
    covered: list[str] = []
    others = car.others()
    for end, wheels in car.wheels.items():
        for wheel in wheels:
            front, rear, side, inner, outer = _wheel_edges(car.parts[wheel])
            axle = (front + rear) / 2
            for name, triangles in others.items():
                mirrored = triangles * np.array([1.0, side, 1.0])
                points = clip(mirrored, 1, inner, inner + GAUGE_WIDTH_MM)
                if len(points):
                    outward = points[:, 1] - inner
                    ahead = points[:, 0] < axle
                    slope = AHEAD_OF_REAR_SLOPE if end == "rear" else 0.0
                    if ahead.any():
                        gap = front - points[ahead, 0] - slope * outward[ahead]
                        found[f"wheel_clear_{end}_front"].append((float(gap.min()), name))
                        if end == "front":
                            heights.append((float(points[ahead, 2].max()), name))
                    if (~ahead).any():
                        slope = BEHIND_FRONT_SLOPE if end == "front" else 0.0
                        gap = points[~ahead, 0] - rear - slope * outward[~ahead]
                        found[f"wheel_clear_{end}_rear"].append((float(gap.min()), name))
                beside = clip(mirrored, 1, outer + 1e-6, math.inf)
                if len(beside):
                    radius = (rear - front) / 2
                    if (np.hypot(beside[:, 0] - axle, beside[:, 2] - radius) < radius).any():
                        covered.append(name)
    out: Gauged = {}
    for key, candidates in found.items():
        # Nothing at all beside the wheel means the gauge has the whole car's length to spare.
        worst = _worst(candidates, largest=False)
        if worst:
            out[key] = worst
    height = _worst(heights, largest=True)
    if height:
        out["front_wheel_obstruction"] = height
    if any(car.wheels.values()):
        out["wheel_visible_side"] = (0.0 if covered else 1.0, tuple(sorted(set(covered))))
        pairs = [len(w) for w in car.wheels.values()]
        out["wheel_count"] = (1.0 if pairs == [2, 2] else 0.0, ())
    return out


# --- wings ------------------------------------------------------------------------------------


def _aerofoils(triangles: FloatArray, half: float) -> list[tuple[float, FloatArray]]:
    """The wing's own outline at span stations: (y, segments of x and z)."""
    found = []
    for y in np.linspace(-half, half, STATIONS):
        best: tuple[float, FloatArray] | None = None
        for loop in _section_loops(triangles, float(y)):
            chord, thick = _chord_and_thickness(loop)
            if thick > 0 and chord / thick >= AEROFOIL_RATIO and (best is None or chord > best[0]):
                best = (chord, loop)
        if best is not None:
            found.append((float(y), best[1]))
    if not found:
        return []
    usual = float(np.median([np.ptp(loop[..., 0]) for _, loop in found]))
    return [(y, loop) for y, loop in found if 0.5 * usual < np.ptp(loop[..., 0]) < 1.5 * usual]


def _hits(triangles: FloatArray, starts: FloatArray, direction: FloatArray) -> NDArray[np.bool_]:
    """Whether a straight line of sight from each start meets any triangle (Moller-Trumbore)."""
    a, ab, ac = (
        triangles[:, 0],
        triangles[:, 1] - triangles[:, 0],
        triangles[:, 2] - triangles[:, 0],
    )
    p = np.cross(direction, ac)
    det = np.einsum("ij,ij->i", ab, p)
    usable = np.abs(det) > 1e-12
    a, ab, ac, p, det = a[usable], ab[usable], ac[usable], p[usable], det[usable]
    blocked = np.zeros(len(starts), dtype=bool)
    for i, start in enumerate(starts):
        s = start - a
        u = np.einsum("ij,ij->i", s, p) / det
        q = np.cross(s, ab)
        v = q @ direction / det
        t = np.einsum("ij,ij->i", ac, q) / det
        blocked[i] = bool(((u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-3)).any())
    return blocked


def _nearest(points: FloatArray, triangles: FloatArray) -> float:
    """Smallest distance from any of the points to the triangles."""
    import trimesh

    mesh = trimesh.Trimesh(triangles.reshape(-1, 3), np.arange(3 * len(triangles)).reshape(-1, 3))
    return float(trimesh.proximity.closest_point(mesh, points)[1].min())


def wing_gauges(car: Car) -> Gauged:
    """The 5 mm ball, the line of sight, height limits and the rear wing's bow."""
    out: Gauged = {}
    others = car.others()
    plane_a = car.axles.get("front", math.inf) - PLANE_OFFSET_MM
    for group in ("front_wing", "rear_wing"):
        wings = car.group(group)
        if not wings:
            continue
        labels = tuple(wings)
        triangles = np.concatenate(list(wings.values()))
        half = float(np.abs(triangles[..., 1]).max()) - 0.5
        sections = _aerofoils(triangles, half)
        if not sections:
            continue
        surface = np.array([[x, y, z] for y, loop in sections for x, z in loop.reshape(-1, 2)])
        rest = [t for name, t in others.items() if name not in wings]
        rest += [car.parts[w] for pair in car.wheels.values() for w in pair]
        gaps = [float(surface[:, 2].min())]
        if rest:
            reach = np.concatenate(rest)
            gaps.append(_nearest(surface[:: max(1, len(surface) // 1500)], reach))
        out[f"{group}_clearance"] = (min(gaps), labels)
        noses = np.array(
            [
                [p[0] - 1e-3, y, p[1]]
                for y, loop in sections
                if group == "front_wing" or abs(y) <= WING_HALF_SPAN_MM
                for p in [loop.reshape(-1, 2)[loop.reshape(-1, 2)[:, 0].argmin()]]
            ]
        )
        ahead = np.concatenate(list(others.values()))
        blocked = _hits(ahead, noses, np.array([-1.0, 0.0, 0.0]))
        out[f"{group}_visible"] = (0.0 if blocked.any() else 1.0, labels)
        if group == "rear_wing":
            tops = [loop[..., 1].max() for y, loop in sections if abs(y) <= WING_HALF_SPAN_MM]
            out["rear_wing_deviation"] = (float(np.ptp(tops)), labels)
        else:
            exposed = clip(triangles, 0, -math.inf, plane_a)
            middle = exposed[np.abs(exposed[:, 1]) <= 15]
            wide = exposed[np.abs(exposed[:, 1]) > 15]
            if len(middle):
                out["nose_location"] = (float(middle[:, 2].max()), labels)
            if len(wide):
                out["front_wing_height"] = (float(wide[:, 2].max()), labels)
    return out


# --- body, chamber and tether guides ----------------------------------------------------------


def body_gauges(car: Car) -> Gauged:
    out: Gauged = {}
    guides = {n: t for n, t in car.parts.items() if "tether" in n.lower() and "guide" in n.lower()}
    if len(guides) == 2 and {"front", "rear"} <= car.axles.keys():
        front, rear = sorted(guides, key=lambda n: _middle(guides[n])[0])
        ahead = car.axles["front"] - guides[front].reshape(-1, 3)[:, 0].min()
        behind = guides[rear].reshape(-1, 3)[:, 0].max() - car.axles["rear"]
        wrong_side = (
            _middle(guides[front])[0] > car.axles["front"]
            or _middle(guides[rear])[0] < car.axles["rear"]
        )
        # On the wrong side of its axle a guide is out whatever the distance.
        reach = math.inf if wrong_side else max(ahead, behind)
        out["tether_guide_location"] = (float(min(reach, 999.0)), (front, rear))
    halo = [n for n in car.parts if "halo" in n.lower()]
    if len(halo) == 1:
        triangles = car.parts[halo[0]]
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        up = normals[:, 2] > 0.5 * np.linalg.norm(normals, axis=1)
        starts = triangles[up].mean(axis=1)
        cover = [t for n, t in car.others().items() if n != halo[0] and "helmet" not in n.lower()]
        if len(starts) and cover:
            starts = starts[:: max(1, len(starts) // 400)]
            blocked = _hits(np.concatenate(cover), starts, np.array([0.0, 0.0, 1.0]))
            out["halo_visible_top"] = (0.0 if blocked.any() else 1.0, (halo[0],))
    return out


def solid_gauges(
    solids: list[tuple[str, Any]], groups: dict[str, str], frame: dict[str, Any]
) -> Gauged:
    """What needs the CAD's own cylinders: the cartridge chamber and the tether holes."""
    from build123d import GeomType

    from daedalus.lab.cad_analysis import SAMPLES, _chamber, _to_frame, wall_thickness

    out: Gauged = {}
    bodies = [(n, s) for n, s in solids if groups.get(n) == "body"]
    if bodies:
        name, body = max(bodies, key=lambda pair: pair[1].volume)
        chamber = _chamber(body, frame)
        out["body_single_piece"] = (1.0 if len(body.solids()) == 1 else 0.0, (name,))
        if chamber:
            for measure, key in (
                ("diameter", "diameter_mm"),
                ("depth", "depth_mm"),
                ("angle", "angle_deg"),
            ):
                out[f"chamber_{measure}"] = (chamber[key], (name,))
            wall = _chamber_wall(body, frame, chamber, SAMPLES, _to_frame, wall_thickness)
            if wall is not None:
                out["chamber_wall"] = (wall, (name,))
    rotation = np.asarray(frame["rotation"], dtype=np.float64)
    holes = []
    for name, solid in solids:
        if not ("tether" in name.lower() and "guide" in name.lower()):
            continue
        along = [
            2 * float(face.radius)
            for face in solid.faces().filter_by(GeomType.CYLINDER)
            if abs((rotation @ np.asarray(tuple(face.axis_of_rotation.direction)))[0]) > 0.99
            and face.is_circular_concave
        ]
        if along:
            holes.append((min(along), name))
    if len(holes) == 2:
        # Report the hole nearest to a limit.
        value, name = min(holes, key=lambda h: min(h[0] - 3.5, 6.0 - h[0]))
        out["tether_guide_internal"] = (value, (name,))
    return out


def _chamber_wall(
    body: Any,
    frame: dict[str, Any],
    chamber: dict[str, float],
    samples: int,
    to_frame: Any,
    wall: Any,
) -> float | None:
    """Thinnest material round the bore, by looking straight out from points on it."""
    import trimesh

    from daedalus.geometry import _tessellate

    mesh = to_frame(_tessellate(body, 0.05), frame)
    points, faces = trimesh.sample.sample_surface(mesh, samples, seed=0)
    points, faces = np.asarray(points), np.asarray(faces)
    radial = np.hypot(points[:, 1] - chamber["axis_y_mm"], points[:, 2] - chamber["axis_z_mm"])
    bore = (
        (radial < chamber["diameter_mm"] / 2 + 0.1)
        & (points[:, 0] >= chamber["start_x_mm"] - 0.1)
        & (np.abs(mesh.face_normals[faces][:, 0]) < 0.3)
    )
    if not bore.any():
        return None
    thickness = wall(mesh, points[bore], faces[bore])
    solid = thickness[np.isfinite(thickness)]
    return float(solid.min()) if solid.size else None


def gauge(car: Car) -> Gauged:
    """Every gauge that works on the outside shape."""
    return {**wheel_gauges(car), **wing_gauges(car), **body_gauges(car)}


def measure_car(
    solids: list[tuple[str, Any]], geometry: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    """All gauges on one design, ready to store beside its other features."""
    from daedalus.geometry import _tessellate

    frame = geometry["transform"]
    rotation = np.asarray(frame["rotation"], dtype=np.float64)
    shift = np.asarray(frame["translation_m"], dtype=np.float64) * 1000
    parts = {}
    for name, solid in solids:
        mesh = _tessellate(solid, 0.02)
        parts[name] = (mesh.vertices @ rotation.T + shift)[mesh.faces]
    groups = {str(p["label"]): str(p["group"]) for p in geometry["parts"]}
    axles = {
        name.removeprefix("wheels_"): float(axle["origin"][0]) * 1000
        for name, axle in (geometry.get("axles") or {}).items()
    }
    found = {**gauge(Car(parts, groups, axles)), **solid_gauges(solids, groups, frame)}
    return {name: {"value": value, "parts": list(names)} for name, (value, names) in found.items()}
