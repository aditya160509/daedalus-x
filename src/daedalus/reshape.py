"""Free-form deformation of a real car's surfaces (item 175), with legality checks before a solve.

One smooth displacement field moves every surface at once, so parts that touch stay touching. It
fades to nothing at everything the rules or the hardware fix: the official halo and helmet, tether
guides, ballast, axle carriers and the cartridge chamber with its 3.5 mm wall. Wheels are never
moved. The knobs below are tuned to the layout of Garuda (`garuda_nf26_v2`): metres, x downstream
from the nose, z up from the track.

A reshaped car is a mesh, not CAD: a design that wins must be redrawn before it can be machined.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import numpy as np
from numpy.typing import NDArray

from daedalus import forge, regions
from daedalus.oracle import Variable

if TYPE_CHECKING:
    import trimesh

FloatArray = NDArray[np.float64]

VERSION = "garuda-ffd-v1"
KNOBS: tuple[Variable, ...] = (
    Variable("nose_height", "mm", -2.0, 3.0),
    Variable("front_wing_angle", "deg", -4.0, 4.0),
    Variable("side_width", "mm", 0.0, 3.0),
    Variable("cover_height", "mm", -3.0, 2.0),
    Variable("floor_height", "mm", -1.0, 1.0),
    Variable("rear_wing_angle", "deg", -4.0, 4.0),
)
LOW = np.array([k.low for k in KNOBS])
HIGH = np.array([k.high for k in KNOBS])
UNCHANGED = tuple(((0 - LOW) / (HIGH - LOW)).tolist())  # the original car on the unit cube

HOLD_M = 6e-4  # nothing moves this close to a fixed surface
BLEND_M = 8e-3  # distance over which movement then grows to its full size
MIN_STRETCH = 0.3  # smallest local volume change; at zero the shape folds over itself
MAX_EDGE_M = 2e-3  # flat CAD facets are split to this so they can bend
WING_CLEARANCE_M = 5e-3  # T8.7, T9.6
CARGO_MM = (60, 55, 10, 10)  # T4.2: length, wide end, narrow end, height
FROZEN = re.compile(r"halo|helmet|tether|ballast|axle|cartridge", re.IGNORECASE)


def to_physical(unit: FloatArray) -> FloatArray:
    return np.asarray(LOW + np.asarray(unit) * (HIGH - LOW))


def _is_wheel(label: str) -> bool:
    return bool(re.search(r"wheel|bearing", label, re.IGNORECASE))


def _step(value: FloatArray) -> FloatArray:
    """Smooth 0 to 1 as `value` goes from 0 to 1."""
    v = np.clip(value, 0, 1)
    return np.asarray(v * v * (3 - 2 * v))


def _window(x: FloatArray, start: float, full: float, until: float, end: float) -> FloatArray:
    return np.asarray(_step((x - start) / (full - start)) * _step((end - x) / (end - until)))


@dataclass(frozen=True)
class Limits:
    """What the original car measures where no rule check exists; a new shape may not do worse."""

    chamber_wall_m: float
    cargo_share: float
    wheel_gap_m: dict[str, float]


@dataclass(frozen=True)
class Car:
    """The baseline car, loaded once and reshaped many times."""

    design: Path
    parts: dict[str, trimesh.Trimesh]
    geometry: dict[str, Any]
    frozen: FloatArray  # sampled fixed surfaces, folded onto y >= 0
    wheels: FloatArray  # sampled wheel surfaces
    chamber: regions.Chamber
    original: Limits

    @classmethod
    def load(cls, design: Path) -> Car:
        parts = regions.load_parts(design)
        body = regions.main_body(parts)
        chamber = regions.find_chamber(body)
        surface = regions._samples(body)
        fixed = [regions._samples(m) for label, m in parts.items() if FROZEN.search(label)]
        fixed.append(surface[chamber.wall(surface) < 5e-4])
        points = np.vstack(fixed)
        wheels = np.vstack([regions._samples(m) for k, m in parts.items() if _is_wheel(k)])
        geometry = json.loads((design / "geometry.json").read_text())
        folded = points * [1, 0, 1] + np.abs(points) * [0, 1, 0]
        original = _limits(parts, geometry, wheels, chamber)
        return cls(design, parts, geometry, folded, wheels, chamber, original)

    def displacement(self, points: FloatArray, unit: tuple[float, ...]) -> FloatArray:
        """Movement of every point, metres; zero on fixed surfaces and mirror-symmetric in y."""
        from scipy.spatial import cKDTree

        nose, front, side, cover, floor, rear = to_physical(np.array(unit)).tolist()
        x, y, z = (points * 1000).T
        width = np.abs(y)
        ahead = _step((40 - x) / 30)
        up = nose * ahead
        up = up - np.tan(np.radians(front)) * (x - 16) * _step((width - 8) / 6) * _step(
            (40 - x) / 8
        )
        up = up - np.tan(np.radians(rear)) * (x - 196.5) * _step((z - 44.5) / 4) * (x > 180)
        up = up + cover * _window(x, 110, 124, 140, 160) * _step((z - 20) / 18)
        up = up + floor * _window(x, 62, 80, 130, 152) * (1 - _step((z - 4) / 12))
        out = side * _window(x, 64, 84, 130, 152) * np.sign(y) * _step(width / 24)
        folded = points * [1, 0, 1] + np.abs(points) * [0, 1, 0]
        gap = cKDTree(self.frozen).query(folded)[0]
        gap = np.minimum(gap, self.chamber.wall(points) - regions.CHAMBER_WALL_M)
        free = _step((gap - HOLD_M) / BLEND_M)
        return np.column_stack([np.zeros(len(x)), out * free, up * free]) / 1000


def _bend(car: Car, mesh: trimesh.Trimesh, unit: tuple[float, ...]) -> trimesh.Trimesh:
    """Split long facets without opening cracks, then move the vertices."""
    import pyvista as pv
    import trimesh

    source = pv.make_tri_mesh(np.asarray(mesh.vertices, float), np.asarray(mesh.faces))
    fine = source.subdivide_adaptive(max_edge_len=MAX_EDGE_M, max_n_passes=12)
    points = np.asarray(fine.points, float)
    faces = np.asarray(fine.faces).reshape(-1, 4)[:, 1:]
    return trimesh.Trimesh(points + car.displacement(points, unit), faces, process=False)


def smallest_stretch(car: Car, points: FloatArray, unit: tuple[float, ...]) -> float:
    """Smallest local volume ratio of the deformation; at or below zero, space folds over."""
    step = 5e-5
    gradient = np.stack(
        [
            (car.displacement(points + d, unit) - car.displacement(points - d, unit)) / (2 * step)
            for d in step * np.eye(3)
        ],
        axis=2,
    )
    return float(np.linalg.det(np.eye(3) + gradient).min())


def cargo_share(
    body: trimesh.Trimesh, ballast: list[trimesh.Trimesh], axles: tuple[float, float]
) -> float:
    """Largest share of the virtual cargo (T4.2) that lies inside the body, over every position.

    On a 1 mm grid, between the wheel centre lines; the cargo may overlap the ballast. The original
    car does not reach 1 because its ballast container is hollow, so shapes are compared with it.
    """
    import pyvista as pv

    x = np.arange(np.ceil(axles[0] * 1000) + 0.5, np.floor(axles[1] * 1000))
    y = np.arange(0.5, CARGO_MM[1] / 2)
    z = np.arange(np.ceil(body.bounds[0, 2] * 1000) + 0.5, body.bounds[1, 2] * 1000)
    grid = np.stack(np.meshgrid(x, y, z, indexing="ij"), axis=-1).reshape(-1, 3) / 1000
    cloud = pv.PolyData(grid)
    filled = np.zeros(len(grid), bool)
    for mesh in (body, *ballast):
        shell = pv.make_tri_mesh(np.asarray(mesh.vertices, float), np.asarray(mesh.faces))
        inside = cloud.select_interior_points(shell, check_surface=False)
        filled |= np.asarray(inside.point_data["selected_points"], bool)
    solid = filled.reshape(len(x), len(y), len(z))
    length, wide, narrow, height = CARGO_MM
    along = (np.arange(length) + 0.5) / length
    half = (wide + (narrow - wide) * along) / 2
    outline = y[None, :] < half[:, None]  # (length, y)
    best = 0.0
    for shape in (outline, outline[::-1]):
        for start in range(len(x) - length + 1):
            layer = np.sum(solid[start : start + length] & shape[:, :, None], axis=(0, 1))
            whole = np.convolve(layer, np.ones(height), "valid").max()
            best = max(best, float(whole) / (shape.sum() * height))
    return best


def _limits(
    parts: dict[str, trimesh.Trimesh],
    geometry: dict[str, Any],
    wheels: FloatArray,
    chamber: regions.Chamber,
) -> Limits:
    from scipy.spatial import cKDTree

    body = regions.main_body(parts)
    axles = geometry["axles"]
    centre, normal = np.asarray(body.triangles_center), np.asarray(body.face_normals)
    radial = (centre - [0, 0, chamber.z_m]) * [0, 1, 1]
    radial /= np.maximum(np.linalg.norm(radial, axis=1), 1e-9)[:, None]
    outside = (np.sum(radial * normal, axis=1) > 0.5) & (centre[:, 0] > chamber.x_start_m)
    tree = cKDTree(wheels)
    return Limits(
        chamber_wall_m=float(chamber.wall(centre[outside]).min()),
        cargo_share=cargo_share(
            body,
            [m for label, m in parts.items() if "ballast" in label.lower()],
            (axles["wheels_front"]["origin"][0], axles["wheels_rear"]["origin"][0]),
        ),
        wheel_gap_m={
            label: float(tree.query(np.asarray(m.vertices))[0].min())
            for label, m in parts.items()
            if not (_is_wheel(label) or FROZEN.search(label))
        },
    )


def _geometry(car: Car, moved: dict[str, trimesh.Trimesh]) -> dict[str, Any]:
    """The baseline's geometry report, re-measured on the reshaped parts."""
    from daedalus.forge_features import wing_sections
    from daedalus.geometry import frontal_area

    report = copy.deepcopy(car.geometry)
    seen: dict[str, int] = {}
    for part in report["parts"]:
        label = part["label"]
        copies = seen.get(label, 0)
        seen[label] = copies + 1
        mesh = moved.get(f"{label}#{copies + 1}" if copies else label)
        if mesh is None:
            continue
        original = car.parts[f"{label}#{copies + 1}" if copies else label]
        part["bbox_min_m"], part["bbox_max_m"] = mesh.bounds.tolist()
        part["volume_m3"] += float(mesh.volume - original.volume)
        if part["group"] in ("front_wing", "rear_wing"):
            # The display mesh is coarser than the one the car was measured on, so only the change
            # between the two shapes is trusted, not the reading itself.
            measured = report["forge_features"].setdefault(label, {})
            old = wing_sections(np.asarray(original.vertices), np.asarray(original.faces))
            for name, value in wing_sections(
                np.asarray(mesh.vertices), np.asarray(mesh.faces)
            ).items():
                if name.endswith("_mm") and name in measured and name in old:
                    value = measured[name] + value - old[name]  # type: ignore[operator]
                measured[name] = value
    corners = np.array([[p["bbox_min_m"], p["bbox_max_m"]] for p in report["parts"]])
    size = corners[:, 1].max(axis=0) - corners[:, 0].min(axis=0)
    report["length_m"], report["width_m"], report["height_m"] = size.tolist()
    import trimesh

    whole = trimesh.util.concatenate([moved.get(k, m) for k, m in car.parts.items()])
    report["frontal_area_m2"] = frontal_area(cast("trimesh.Trimesh", whole))
    return report


def _rule_problems(before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """Rules the new shape breaks. A rule the original already misses may not get worse."""
    book = forge.load_rulebook(forge.RULEBOOK)
    old = {c.rule_id: c for c in forge.run_checks(book, before)}
    problems = []
    for check in forge.run_checks(book, after):
        limit = old[check.rule_id].margin
        if check.margin is None or limit is None:
            continue
        if check.margin < min(0.0, limit - 0.05):
            problems.append(f"{check.rule_id} {check.name}: {check.value} {check.unit}")
    return problems


def _shape_problems(car: Car, moved: dict[str, trimesh.Trimesh]) -> list[str]:
    was, now = car.original, _limits(car.parts | moved, car.geometry, car.wheels, car.chamber)
    problems = []
    if now.chamber_wall_m < min(regions.CHAMBER_WALL_M, was.chamber_wall_m) - 5e-5:
        problems.append(f"T5.5 chamber wall is {now.chamber_wall_m * 1000:.2f} mm")
    if now.cargo_share < was.cargo_share - 0.003:
        problems.append(
            f"T4.2 virtual cargo: {now.cargo_share:.1%} inside, original {was.cargo_share:.1%}"
        )
    for label, gap in now.wheel_gap_m.items():
        clear = WING_CLEARANCE_M if "wing" in label.lower() else 1e-3
        if gap < min(clear, was.wheel_gap_m[label]) - 2e-4:
            problems.append(f"{label} is {gap * 1000:.1f} mm from a wheel")
    return problems


def reshape(car: Car, unit: tuple[float, ...], out: Path) -> list[str]:
    """Write a reshaped design folder and return why it is illegal; an empty list means legal.

    The folder has the same files as an imported design, without a STEP source.
    """
    import trimesh

    if len(unit) != len(KNOBS) or not all(0 <= u <= 1 for u in unit):
        raise ValueError(f"need {len(KNOBS)} knob values between 0 and 1")
    if out.exists():
        raise FileExistsError(f"{out} already exists; designs are never overwritten")
    moved: dict[str, trimesh.Trimesh] = {}
    problems = []
    for label in car.original.wheel_gap_m:
        moved[label] = _bend(car, car.parts[label], unit)
        stretch = smallest_stretch(car, regions._samples(car.parts[label])[::7], unit)
        if stretch < MIN_STRETCH:
            problems.append(f"{label} is bent too sharply (local volume x{stretch:.2f})")
    after = _geometry(car, moved)
    problems += _rule_problems(car.geometry, after) + _shape_problems(car, moved)

    (out / "cfd").mkdir(parents=True)
    for source in sorted((car.design / "cfd").glob("*.stl")):
        if source.stem.startswith("wheels"):
            shutil.copyfile(source, out / "cfd" / source.name)
            continue
        surface = trimesh.load_mesh(source, file_type="stl")
        _bend(car, surface, unit).export(out / "cfd" / source.name, file_type="stl_ascii")
    scene = trimesh.load(car.design / "display.glb")
    if isinstance(scene, trimesh.Scene):
        for name in list(scene.geometry):
            label = str(name).partition("/")[2]
            if label in moved:
                colours = scene.geometry[name].visual
                mesh = moved[label].copy()
                mesh.visual = trimesh.visual.TextureVisuals(
                    material=getattr(colours, "material", None)
                )
                scene.geometry[name] = mesh
        (out / "display.glb").write_bytes(scene.export(file_type="glb"))
    after["warnings"] = [
        *after.get("warnings", []),
        f"reshaped from {car.design.name} by {VERSION}; redraw it in CAD before machining",
    ]
    (out / "geometry.json").write_text(json.dumps(after, indent=2))
    values = to_physical(np.array(unit)).tolist()
    (out / "factory.json").write_text(
        json.dumps(
            {
                "version": VERSION,
                "baseline": car.design.name,
                "unit": list(unit),
                "knobs": {k.name: v for k, v in zip(KNOBS, values, strict=True)},
                "problems": problems,
                "provenance": "estimated",
            },
            indent=2,
        )
    )
    return problems
