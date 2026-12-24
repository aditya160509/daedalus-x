"""Points map: the adjoint case, the chain from drag to points, and the go-or-stop verdict."""

import json
import math
import struct
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import trimesh
from fastapi.testclient import TestClient
from foamlib import FoamFile

from daedalus import adjoint, cfd, pointsmap, regions
from daedalus.api import app


@pytest.fixture
def case(tmp_path: Path) -> Path:
    design = tmp_path / "design"
    (design / "cfd").mkdir(parents=True)
    for name in ("body", "wheels_front"):
        trimesh.creation.box(extents=(0.2, 0.06, 0.04)).export(design / "cfd" / f"{name}.stl")
    (design / "geometry.json").write_text(
        json.dumps({"length_m": 0.2, "width_m": 0.06, "height_m": 0.04, "frontal_area_m2": 0.0024})
    )
    adjoint.write_primal(tmp_path / "case", design, cfd.CaseConfig())
    return tmp_path / "case"


def test_adjoint_case_is_consistent(case: Path) -> None:
    assert "nutUSpalding" not in (case / "0/nut").read_text()
    manifest = json.loads((case / "daedalus_manifest.json").read_text())
    assert any("nutk" in a for a in manifest["assumptions"])
    for name, text in adjoint.write_adjoint(case).items():
        (case / "0" / name).write_text(text)
        FoamFile(case / "0" / name).as_dict()
    control: Any = FoamFile(case / "system/controlDict").as_dict()
    assert control["application"] == "adjointOptimisationFoam" and "functions" not in control
    setup: Any = FoamFile(case / "system/optimisationDict").as_dict()
    variables = setup["optimisation"]["designVariables"]
    assert variables["patches"] == ["body"]  # wheels are never reshaped
    assert variables["includeSurfaceArea"]  # else the solver divides by area twice
    solver = setup["adjointManagers"]["adjManager1"]["adjointSolvers"]["adjS1"]
    drag = solver["objectives"]["objectiveNames"]["drag"]
    assert drag["patches"] == ["body", "wheels_front"] and drag["Aref"] == pytest.approx(0.0012)


def test_bump_is_symmetric_and_leaves_the_ground_alone() -> None:
    points = np.array([[0, 0.002, 0.02], [0, -0.002, 0.02], [0, 0, 0.02], [0, 0.002, 0.0015]])
    move = adjoint.bump(points, points[0], np.array([0, 1.0, 0]), 0.01, 0.0015)
    assert np.allclose(move[0], move[1] * [1, -1, 1]) and move[2, 1] == pytest.approx(0)
    assert np.all(move[3] == 0)


def test_moving_a_binary_points_file(tmp_path: Path) -> None:
    file = tmp_path / "points"
    raw = np.arange(6.0).reshape(2, 3)
    header = b'arch "LSB;label=32;scalar=64";\n\n2\n('
    file.write_bytes(header + raw.astype("<f8").tobytes() + b")\n")
    adjoint.move_points(file, np.ones((2, 3)))
    assert np.array_equal(adjoint.move_points(file), raw + 1)
    assert file.read_bytes().endswith(b")\n")


def test_uniform_sensitivity_gives_the_patch_area() -> None:
    """On a flat wall with sensitivity 1, a bump's effect is its volume per height: 1 cm2."""
    side = np.arange(-0.03, 0.03, 0.0005)
    x, z = np.meshgrid(side, side + 0.05)
    faces = np.column_stack([x.ravel(), np.full(x.size, 0.02), z.ravel()])
    up = np.tile([0, 1.0, 0], (len(faces), 1))
    weight = np.full(len(faces), 0.0005**2)
    centre = np.array([[0, 0.02, 0.05]])
    total = pointsmap.kernel_sum(centre, up[:1], faces, up, weight)
    assert total[0] == pytest.approx(pointsmap.PATCH_AREA_M2, rel=0.01)
    # The back of a thin plate is not moved.
    assert pointsmap.kernel_sum(centre, -up[:1], faces, up, weight)[0] == 0


def test_less_drag_is_faster_and_scores_more() -> None:
    ms, points = pointsmap.race_slopes(0.0015)
    assert ms > 0 > points
    assert ms * 0.0015 * 0.01 == pytest.approx(1.5, abs=0.3)  # about 1.5 ms per 1 % of drag


def patch(predicted: float = -2.0) -> dict[str, Any]:
    return {"group": "body", "centre_m": [0, 0, 0.0], "predicted_cd_per_m": predicted}


def solved(cd: float, amplitude: float, half: float = 1e-5) -> dict[str, Any]:
    return {
        "bump": {"centre_m": [0, 0, 0.0], "amplitude_m": amplitude},
        "cd": cd,
        "cd_ci95": [cd - half, cd + half],
        "mesh_ok": True,
    }


@pytest.mark.parametrize(
    ("change", "half", "result"),
    [
        (-0.001, 1e-5, "agrees"),
        (0.001, 1e-5, "wrong direction"),
        (-0.01, 1e-5, "right direction, wrong size"),
        (-0.001, 1e-2, "change too small to measure"),
    ],
)
def test_verdict_judges_each_patch(change: float, half: float, result: str) -> None:
    checks = [solved(0.7 + change, 5e-4, half), solved(0.7 - change, -5e-4, half)]
    out = pointsmap.verdict([patch()] * 3, checks)
    assert out["patches"][0]["result"] == result
    assert out["state"] == ("pass" if result == "agrees" else "fail")


def test_an_unsolved_patch_fails() -> None:
    out = pointsmap.verdict([patch()] * 3, [solved(0.7, 5e-4)])
    assert out["state"] == "fail" and out["patches"][0]["result"] == "not solved"


def test_regions_find_the_chamber_and_what_the_cutter_reaches() -> None:
    block = trimesh.creation.box(extents=(0.1, 0.05, 0.04))
    # A tube stands in for the bored block: the bore faces are what matters.
    tube = trimesh.creation.annulus(r_min=0.0091, r_max=0.02, height=0.05, sections=128)
    tube.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0]))
    tube.apply_translation([0.1, 0, 0.03])
    chamber = regions.find_chamber(tube)
    assert (chamber.z_m, chamber.radius_m) == pytest.approx((0.03, 0.0091), abs=1e-4)
    assert chamber.x_start_m == pytest.approx(0.075, abs=1e-6)
    assert chamber.wall(np.array([[0.1, 0.02, 0.03]]))[0] == pytest.approx(0.0109, abs=1e-4)
    points = np.array([[0, 0.025, 0], [0.05, 0, 0]])
    normals = np.array([[0, 1.0, 0], [1.0, 0, 0]])
    assert regions.cutter_reaches(block, points, normals).all()
    assert regions.thickness(block, points, normals) == pytest.approx([0.05, 0.1])


def test_api_serves_the_map(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DAEDALUS_DATA", str(tmp_path))
    folder = tmp_path / "designs/car/pointsmap"
    folder.mkdir(parents=True)
    client = TestClient(app)
    assert client.get("/v1/pointsmap/car").status_code == 404
    (folder / "map.bin").write_bytes(struct.pack("<f", 1.5))
    (folder / "map.json").write_text(json.dumps({"version": pointsmap.VERSION}))
    assert client.get("/v1/pointsmap/car").json()["version"] == pointsmap.VERSION
    assert struct.unpack("<f", client.get("/v1/pointsmap/car/bin").content) == (1.5,)
    (folder / "map.json").write_text(json.dumps({"version": 0}))
    assert client.get("/v1/pointsmap/car").status_code == 409
