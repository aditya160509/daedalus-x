import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from daedalus import snapshots
from daedalus.api import app


def design(root: Path) -> None:
    folder = root / "designs" / "car_one"
    (folder / "cfd").mkdir(parents=True)
    (folder / "geometry.json").write_text(json.dumps({"length_m": 0.2}))
    (folder / "cfd" / "body.stl").write_text("solid x\nendsolid x\n")


def test_snapshot_is_listed_and_judges_tools_use_stored_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DAEDALUS_DATA", str(tmp_path))
    design(tmp_path)
    run = tmp_path / "runs" / "bad_run"
    run.mkdir(parents=True)
    (run / "daedalus_result.json").write_text(
        json.dumps({"acceptance": "rejected", "reasons": ["Cd not stable"]})
    )
    client = TestClient(app)
    client.post("/v1/lab/snapshots", json={"inputs": {"design": "car_one"}, "save": True})
    assert snapshots.listing(tmp_path)[0]["design"] == "car_one"
    wrong = client.post("/v1/lab/wrong", json={}).json()
    assert wrong["tables"][0]["rows"][0][:2] == ["CFD run bad_run", "Cd not stable"]
    challenger = client.post("/v1/lab/challenger", json={}).json()
    assert challenger["tables"][0]["rows"][0][1] == "OPEN"


def test_shape_sliders_refuse_an_illegal_chord(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DAEDALUS_DATA", str(tmp_path))
    client = TestClient(app)
    report = client.post("/v1/lab/shape", json={"inputs": {"rear_wing_chord": 28}}).json()
    assert report["build_unit"] is None
    assert report["provenance"] == "synthetic"


def test_status_is_all_no_on_an_empty_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DAEDALUS_DATA", str(tmp_path))
    status = TestClient(app).get("/v1/status").json()
    assert not any(part["ok"] for part in status.values())
