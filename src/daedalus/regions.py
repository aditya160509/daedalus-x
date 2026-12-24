"""Where a car's surface may move: official parts, chamber, cutter reach and rule limits.

Shared by the points map (greyed areas, item 173) and the design factory (frozen areas, item 175).
Works from `display.glb`, the only file that still knows which CAD part each surface belongs to.
Rules quoted here come from rulebooks/stem-racing-india-nf-2025-26.yaml.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, cast

import numpy as np
from numpy.typing import NDArray

if TYPE_CHECKING:
    import trimesh

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]

# Index = code stored per vertex. Order is part of the points-map file format.
REASONS = (
    "free",
    "official part",  # halo and helmet: T4.4.1, T4.5
    "fixed part",  # tether guides, ballast, wheels, axles
    "cartridge chamber",  # T5.1, T5.3, T5.5
    "cutter cannot reach",
    "rule limit",  # T3.7, T8.6.3, T9.5.3: no room left in the direction that helps
)
FREE, OFFICIAL, FIXED, CHAMBER, CUTTER, RULE = range(len(REASONS))

CHAMBER_WALL_M = 3.5e-3  # T5.5
CHAMBER_RADIUS_M = (8.9e-3, 9.4e-3)  # T5.1 with tessellation tolerance
CLEARANCE_M = 1.5e-3  # T3.7
WING_THICKNESS_M = (2.0e-3, 6.0e-3)  # T8.6.3, T9.5.3
CUTTER_RADIUS_M = 3.0e-3  # assumed 6 mm ball-nose cutter
CUTTER_DIRECTIONS = np.array(
    [[0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float
)  # assumed setups
SAMPLE_M = 4e-4  # spacing of the surface samples that stand in for each part


@dataclass(frozen=True)
class Chamber:
    """The cartridge bore: a cylinder along x that opens at the rear."""

    z_m: float
    radius_m: float
    x_start_m: float

    def wall(self, points: FloatArray) -> FloatArray:
        """Distance from each point to the bore surface; negative inside the bore."""
        radial = np.hypot(points[:, 1], points[:, 2] - self.z_m) - self.radius_m
        ahead = self.x_start_m - points[:, 0]
        return np.asarray(np.where(ahead > 0, np.hypot(np.maximum(radial, 0), ahead), radial))


def load_parts(design: Path) -> dict[str, trimesh.Trimesh]:
    """Every CAD part by label, in metres, in the engineering frame."""
    import trimesh

    scene = trimesh.load(design / "display.glb")
    if not isinstance(scene, trimesh.Scene):
        raise ValueError(f"{design.name}: display.glb holds no named parts")
    parts: dict[str, trimesh.Trimesh] = {}
    for name, mesh in scene.geometry.items():
        if isinstance(mesh, trimesh.Trimesh):
            mesh.merge_vertices(merge_tex=True, merge_norm=True)
            parts[str(name).partition("/")[2] or str(name)] = mesh
    return parts


def main_body(parts: dict[str, trimesh.Trimesh]) -> trimesh.Trimesh:
    """The machined block: the largest part whose label says body or chassis."""
    bodies = [m for label, m in parts.items() if re.search(r"body|chassis", label, re.IGNORECASE)]
    if not bodies:
        raise ValueError("no part is labelled as the main body")
    return max(bodies, key=lambda m: float(m.area))


def find_chamber(body: trimesh.Trimesh) -> Chamber:
    """Fit the bore from faces whose normals meet on one x-parallel line in the symmetry plane."""
    normal, centre = np.asarray(body.face_normals), np.asarray(body.triangles_center)
    side = np.abs(normal[:, 0]) < 0.02
    axis = centre[side] + np.mean(CHAMBER_RADIUS_M) * normal[side]
    on_axis = np.abs(axis[:, 1]) < 3e-4
    if np.count_nonzero(on_axis) < 20:
        raise ValueError("no cartridge chamber found in the main body")
    z = float(np.median(axis[on_axis, 2]))
    corner = np.asarray(body.triangles) - [0, 0, z]
    radius = np.hypot(corner[:, :, 1], corner[:, :, 2])
    on_wall = np.all((radius > CHAMBER_RADIUS_M[0]) & (radius < CHAMBER_RADIUS_M[1]), axis=1)
    middle = (centre - [0, 0, z]) * [0, 1, 1]
    middle /= np.maximum(np.linalg.norm(middle, axis=1), 1e-9)[:, None]
    bore = np.flatnonzero(side & on_wall & (np.sum(middle * normal, axis=1) < -0.99))
    if len(bore) < 20:
        raise ValueError("no cartridge chamber found in the main body")
    # Follow the wall forward from the rear opening; other small arcs may share its radius.
    span = corner[bore][:, :, 0]
    start = float(span.max())
    for i in np.argsort(-span.max(axis=1)):
        if span[i].max() < start - 1e-3:
            break
        start = min(start, float(span[i].min()))
    return Chamber(z, float(np.median(radius[bore])), start)


def _samples(mesh: trimesh.Trimesh) -> FloatArray:
    import trimesh

    count = max(200, int(mesh.area / SAMPLE_M**2))
    points = trimesh.sample.sample_surface(mesh, count, seed=0)[0]
    return np.vstack([np.asarray(points), np.asarray(mesh.vertices)])


def part_of(parts: dict[str, trimesh.Trimesh], points: FloatArray) -> tuple[list[str], np.ndarray]:
    """Nearest part of every point: (labels, index into labels)."""
    from scipy.spatial import cKDTree

    labels = list(parts)
    distance = np.array([cKDTree(_samples(parts[name])).query(points)[0] for name in labels])
    return labels, np.argmin(distance, axis=0)


def _fixed_code(label: str) -> int:
    if re.search(r"halo|helmet", label, re.IGNORECASE):
        return OFFICIAL
    if re.search(r"tether|ballast|wheel|axle|bearing|bush|cartridge", label, re.IGNORECASE):
        return FIXED
    return FREE


def cutter_reaches(body: trimesh.Trimesh, points: FloatArray, normals: FloatArray) -> BoolArray:
    """True where a ball-nose cutter can touch the point from one of the machine's setups.

    shortcut: only the ball and its centre line are checked, not the holder; add the holder when the
    team's real tool and fixture are known.
    """
    from scipy.spatial import cKDTree

    centre = points + (CUTTER_RADIUS_M + 5e-5) * normals
    fits = cKDTree(_samples(body)).query(centre)[0] > 0.93 * CUTTER_RADIUS_M
    reached = np.zeros(len(points), bool)
    for direction in CUTTER_DIRECTIONS:
        todo = np.flatnonzero(fits & ~reached)
        if len(todo):
            blocked = body.ray.intersects_any(centre[todo], np.tile(direction, (len(todo), 1)))
            reached[todo[~blocked]] = True
    return reached


def thickness(mesh: trimesh.Trimesh, points: FloatArray, normals: FloatArray) -> FloatArray:
    """Material behind each surface point along its inward normal; infinite if it cannot be told.

    Points come from the CFD mesh, up to a cell away from the CAD surface, so the ray starts outside
    and the gap between its first two crossings is the thickness.
    """
    hits, rays, _ = mesh.ray.intersects_location(points + 5e-4 * normals, -normals)
    depth = np.sum((points[rays] - np.asarray(hits)) * normals[rays], axis=1)
    order = np.lexsort((depth, rays))
    rays, depth = rays[order], depth[order]
    first = np.flatnonzero(np.diff(rays, prepend=-1))
    first = first[first + 1 < len(rays)]
    first = first[rays[first + 1] == rays[first]]
    out = np.full(len(points), np.inf)
    out[rays[first]] = depth[first + 1] - depth[first]
    return out


def mask(
    design: Path, points: FloatArray, normals: FloatArray, outward: BoolArray, step_m: float
) -> NDArray[np.uint8]:
    """Reason code per surface point for moving it `step_m` out (`outward`) or in."""
    parts = load_parts(design)
    body = main_body(parts)
    labels, nearest = part_of(parts, points)
    codes = np.array([_fixed_code(label) for label in labels], np.uint8)[nearest]

    on_body = codes == FREE
    on_body &= np.array([parts[label] is body for label in labels])[nearest]
    wall = find_chamber(body).wall(points)
    # Points of the bore itself, and points where the wall is already at its minimum.
    codes[on_body & ((wall < 5e-4) | ((wall < CHAMBER_WALL_M + step_m) & ~outward))] = CHAMBER
    machined = np.flatnonzero(on_body & (codes == FREE))
    codes[machined[~cutter_reaches(body, points[machined], normals[machined])]] = CUTTER

    low = (points[:, 2] < CLEARANCE_M + step_m) & (normals[:, 2] < 0) & outward
    codes[(codes == FREE) & low] = RULE
    for i, label in enumerate(labels):
        if not re.search(r"wing", label, re.IGNORECASE):
            continue
        here = np.flatnonzero((nearest == i) & (codes == FREE))
        if not len(here):
            continue
        depth = thickness(cast("trimesh.Trimesh", parts[label]), points[here], normals[here])
        # A wing section is as thick as its thickest point; thin edges are allowed. Upper and lower
        # faces measure it, one millimetre of span at a time.
        flat = np.isfinite(depth) & (np.abs(normals[here, 2]) > 0.5)
        station = np.round(points[here, 1] * 1000).astype(int)
        station -= station.min()
        section = np.zeros(station.max() + 1)
        np.maximum.at(section, station[flat], depth[flat])
        at_thickest = flat & (depth > section[station] - step_m)
        thinnest, thickest = WING_THICKNESS_M
        too_thin = ~outward[here] & (section[station] < thinnest + step_m)
        # The nose cone shares the front wing's part and is thicker than any wing.
        too_thick = outward[here] & (depth > thickest - step_m) & (depth <= thickest)
        codes[here[at_thickest & (too_thin | too_thick)]] = RULE
    return codes
