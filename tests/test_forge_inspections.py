import json

from fastapi.testclient import TestClient

from daedalus import contracts as c
from daedalus.api import app
from daedalus.store import EvidenceStore


def test_physical_inspection_round_trip(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("DAEDALUS_DATA", str(tmp_path))
    folder = tmp_path / "designs" / "inspection_test"
    folder.mkdir(parents=True)
    (folder / "geometry.json").write_text(
        json.dumps(
            {
                "length_m": 0.2,
                "width_m": 0.075,
                "height_m": 0.04,
                "parts": [
                    {
                        "group": "body",
                        "label": "body",
                        "bbox_min_m": [0, -0.0375, 0],
                        "bbox_max_m": [0.2, 0.0375, 0.04],
                    }
                ],
            }
        )
    )
    store = EvidenceStore(tmp_path)
    try:
        project = store.add(c.Project(team="Test", competition_class="Professional"))
        store.add(
            c.Design(
                design_id=folder.name,
                project_id=project.project_id,
                cad_source="step",
                parameters=(),
                provenance=c.Provenance.ESTIMATED,
                geometry_hash="sha256:" + "0" * 64,
            )
        )
    finally:
        store.close()
    params = {"design": folder.name}
    with TestClient(app) as client:
        build = client.post(
            "/v1/forge/physical-builds", params=params, json={"batch": "A-01", "route": "CNC"}
        )
        assert build.status_code == 201, build.text
        rule = next(
            r
            for r in client.get("/v1/forge/checks", params=params).json()["checks"]
            if r["unit"] == "mm"
        )
        route = "/v1/forge/inspections"
        record = client.post(
            route,
            params=params,
            json={
                "build_id": build.json()["build_id"],
                "rule_id": rule["rule_id"],
                "physical_part": "wheel LF",
                "operator": "Team member",
                "instrument": "Caliper 0.01 mm",
                "unit": "mm",
                "readings": [23.71, 23.72],
                "verdict": "manual_review",
            },
        )
        assert record.status_code == 201, record.text
        saved = client.get(route, params=params).json()[0]
        assert saved["raw_readings"][0]["value"] == 23.71
        assert saved["physical_part"] == "wheel LF"
    assert saved["rule_clause"] == rule["rule_id"]
