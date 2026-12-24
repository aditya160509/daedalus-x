"""Design factory: fixed things stay fixed, reports stay honest, nothing is accepted."""

import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import trimesh
from fastapi.testclient import TestClient

from daedalus import factory, geometry, regions, reshape
from daedalus.api import app


@pytest.fixture(scope="module")
def car() -> reshape.Car:
    """A chamber and one fixed ball are all the displacement field needs."""
    ball = trimesh.creation.icosphere(radius=0.004)
    ball.apply_translation([0.1, 0, 0.03])
    points = np.asarray(ball.vertices)
    chamber = regions.Chamber(z_m=0.031, radius_m=0.0091, x_start_m=0.145)
    limits = reshape.Limits(0.0038, 1.0, {})
    return reshape.Car(Path("x"), {"ball": ball}, {}, np.abs(points), points, chamber, limits)


FULL = tuple(1.0 for _ in reshape.KNOBS)


def test_the_unchanged_car_does_not_move(car: reshape.Car) -> None:
    points = np.random.default_rng(0).uniform([0, -0.03, 0], [0.2, 0.03, 0.05], (500, 3))
    assert np.allclose(car.displacement(points, reshape.UNCHANGED), 0, atol=1e-15)


def test_fixed_surfaces_stay_still_and_both_sides_match(car: reshape.Car) -> None:
    assert np.all(car.displacement(np.asarray(car.parts["ball"].vertices), FULL) == 0)
    wall = np.array([[0.17, 0.0091 + 0.003, 0.031]])  # inside the protected 3.5 mm wall
    assert np.all(car.displacement(wall, FULL) == 0)
    points = np.random.default_rng(1).uniform([0, 0.001, 0], [0.2, 0.03, 0.05], (500, 3))
    left, right = (car.displacement(points * [1, s, 1], FULL) for s in (1, -1))
    assert np.allclose(left, right * [1, -1, 1]) and np.abs(left).max() > 1e-3


def test_deformation_is_smooth_enough_not_to_fold(car: reshape.Car) -> None:
    points = np.random.default_rng(2).uniform([0, -0.03, 0.003], [0.2, 0.03, 0.05], (2000, 3))
    for unit in (FULL, tuple(0.0 for _ in reshape.KNOBS)):
        assert reshape.smallest_stretch(car, points, unit) > 0


def test_cargo_share() -> None:
    block = trimesh.creation.box(extents=(0.1, 0.058, 0.02))
    assert reshape.cargo_share(block, [], (-0.05, 0.05)) == 1
    narrow = trimesh.creation.box(extents=(0.1, 0.03, 0.02))
    assert reshape.cargo_share(narrow, [], (-0.05, 0.05)) < 0.85


def test_frontal_area_of_a_fine_mesh_matches_a_coarse_one() -> None:
    box = trimesh.creation.box(extents=(0.1, 0.03, 0.02))
    fine = box.subdivide_to_size(0.0015)
    assert geometry.frontal_area(fine) == pytest.approx(6e-4, rel=0.02)


def batch() -> dict[str, Any]:
    names = (*factory.CONTROLS, "v01", "v02", "v03", "v04", "v05")
    return {
        "baseline": "car",
        "prefix": "car_f1",
        "variants": [
            {
                "design": f"car_f1_{name}",
                "unit": list(reshape.UNCHANGED),
                "problems": ["T3.7 too low"] if name == "v05" else [],
            }
            for name in names
        ],
    }


def solve(root: Path, name: str, cd: float, **result: Any) -> None:
    case = root / "runs" / f"car_f1_{name}"
    case.mkdir(parents=True)
    config = {"speed_m_s": 20.0, "base_cell_m": 0.02}
    reference = {"U_m_s": 20.0, "Aref_full_m2": 0.002}
    manifest = {"config": config, "reference": reference}
    (case / "daedalus_manifest.json").write_text(json.dumps(manifest))
    state = {"succeeded": True, "mesh_ok": True, "acceptance": "pending_review", "cells": 9}
    (case / "daedalus_result.json").write_text(json.dumps({**state, "cd_mean": cd, **result}))


def test_report_ranks_only_what_beats_the_mesh_scatter(tmp_path: Path) -> None:
    solve(tmp_path, "original", 0.700)
    solve(tmp_path, "original_remeshed", 0.714)  # 2 % scatter, so under 4 % is a tie
    solve(tmp_path, "v01", 0.690)
    solve(tmp_path, "v02", 0.600)
    solve(tmp_path, "v03", 0.800)
    solve(tmp_path, "v04", 0.500, acceptance="rejected", reasons=["Cd not stable"])
    result = factory.report(batch(), tmp_path / "runs")
    verdicts = {r["name"]: r["verdict"] for r in result["variants"]}
    assert verdicts == {
        "v01": "too close to call",
        "v02": "less drag",
        "v03": "more drag",
        "v04": "failed the solver checks",
        "v05": "illegal, not solved",
    }
    assert result["variants"][0]["name"] == "v02" and result["variants"][0]["saves_ms"] > 0
    assert result["ready"] == 4 and result["go"]
    assert result["mesh_noise"] == pytest.approx(0.0198, abs=1e-3)
    assert "nothing here is accepted" in factory.markdown(result)


def test_without_both_controls_nothing_is_compared(tmp_path: Path) -> None:
    solve(tmp_path, "original", 0.7)
    solve(tmp_path, "v01", 0.5)
    result = factory.report(batch(), tmp_path / "runs")
    assert result["variants"][0]["verdict"] == "no baseline to compare with"
    assert not result["go"]
    factory.markdown(result)


def test_only_accepted_runs_teach_the_next_batch(tmp_path: Path) -> None:
    rng = np.random.default_rng(3)
    for i in range(len(reshape.KNOBS) + 1):
        unit = rng.random(len(reshape.KNOBS)).tolist()
        name = f"v{i:02d}"
        accepted = {"acceptance": "accepted"}
        solve(tmp_path, name, 0.6 + 0.1 * unit[0], **(accepted if i else {}))
        surfaces = tmp_path / "runs" / f"car_f1_{name}" / "constant/triSurface"
        design = tmp_path / "designs" / f"car_f1_{name}"
        for folder in (surfaces, design / "cfd"):
            folder.mkdir(parents=True)
            (folder / "body.stl").write_text(name)
        info = {"baseline": "car", "version": reshape.VERSION, "unit": unit}
        (design / "factory.json").write_text(json.dumps(info))
    waiting = factory.plan(tmp_path, "car", 3)
    assert waiting.source == "spread" and waiting.accepted_runs == len(reshape.KNOBS)
    first = tmp_path / "runs/car_f1_v00/daedalus_result.json"
    first.write_text(first.read_text().replace("pending_review", "accepted"))
    learned = factory.plan(tmp_path, "car", 3)
    assert learned.source == "oracle" and learned.accepted_runs == len(reshape.KNOBS) + 1
    assert len(set(learned.units)) == 3
    # A run whose surfaces differ from its design proves nothing about that design.
    (tmp_path / "designs/car_f1_v01/cfd/body.stl").write_text("changed")
    assert factory.plan(tmp_path, "car", 3).source == "spread"


def test_install_and_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root, download = tmp_path / "data", tmp_path / "download"
    monkeypatch.setenv("DAEDALUS_DATA", str(root))
    client = TestClient(app)
    assert client.get("/v1/factory/report").status_code == 404
    solve(download, "original", 0.7)
    solve(download, "original_remeshed", 0.7)
    solve(download, "v01", 0.6)
    morning = download / "factory-report"
    morning.mkdir()
    (morning / "morning.json").write_text(json.dumps(factory.report(batch(), download / "runs")))
    assert "runs/car_f1_v01" in factory.install(download, root)
    assert factory.install(download, root) == []  # nothing is ever overwritten
    result = root / "runs/car_f1_v01/daedalus_result.json"
    result.write_text(result.read_text().replace("pending_review", "accepted"))
    rows = {r["name"]: r for r in client.get("/v1/factory/report").json()["variants"]}
    assert rows["v01"]["acceptance"] == "accepted"
    (root / "designs/car").mkdir(parents=True)
    plan = client.get("/v1/factory/plan", params={"baseline": "car", "count": 2}).json()
    assert plan["source"] == "spread" and "factory.yml" in plan["command"]
    shutil.rmtree(root)
