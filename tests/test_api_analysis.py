"""Analysis endpoints. The router is mounted on its own app so the test needs no CAD stack."""

from __future__ import annotations

import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient

from daedalus.api import analysis

app = FastAPI()
app.include_router(analysis.router)
client = TestClient(app)

THRUST = {"t_s": [0.0, 0.02, 0.1, 0.4, 0.6], "force_n": [0.0, 4.0, 3.0, 1.5, 0.0]}  # synthetic


def test_test_plan_endpoint_flags_unidentified_parameters() -> None:
    r = client.post(
        "/v1/analysis/test-plan",
        json={
            "thrust": THRUST,
            "cda_m2": 4e-4,
            "crr": 0.01,
            "candidates": [{"track_m": 20, "mass_kg": 0.05}, {"track_m": 10, "mass_kg": 0.05}],
            "budget": 3,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body["steps"]) == 3
    assert "cda" in body["poorly_identified"]


def test_beam_endpoint_matches_the_cantilever_formula() -> None:
    r = client.post(
        "/v1/analysis/beam",
        json={
            "length_m": 0.03,
            "section": {"kind": "circle", "outer_m": 0.003},
            "material": "aluminium_6061_t6",
            "supports": {"0": "fixed"},
            "point_loads_n": {"0.03": 1.0},
        },
    )
    assert r.status_code == 200
    ei = 68.9e9 * np.pi * 0.003**4 / 64
    assert r.json()["max_deflection_mm"] == pytest_approx(1.0 * 0.03**3 / (3 * ei) * 1000)
    assert (
        client.get("/v1/analysis/beam/materials").json()["materials"]["abs"]["source"]
        == "estimated"
    )


def test_beam_endpoint_errors() -> None:
    base = {
        "length_m": 0.03,
        "section": {"kind": "circle", "outer_m": 0.003},
        "supports": {"0": "pinned"},
    }
    assert (
        client.post("/v1/analysis/beam", json={**base, "material": "unobtainium"}).status_code
        == 404
    )
    r = client.post(
        "/v1/analysis/beam", json={**base, "material": "abs", "point_loads_n": {"0.03": 1}}
    )
    assert r.status_code == 422  # a single pin is a mechanism
    r = client.post(
        "/v1/analysis/beam", json={**base, "material": "abs", "section": {"kind": "rectangle"}}
    )
    assert r.status_code == 422


def test_racing_points_endpoint() -> None:
    rng = np.random.default_rng(1)
    r = client.post(
        "/v1/analysis/racing-points",
        json={
            "car_time_s": rng.normal(1.18, 0.01, 500).tolist(),
            "reaction_mean_s": 0.25,
            "reaction_sd_s": 0.03,
            "other_best_total_s": rng.normal(1.5, 0.06, 30).tolist(),
            "other_best_car_s": rng.normal(1.25, 0.06, 30).tolist(),
            "round_opponents_s": [
                rng.normal(m, 0.02, 300).tolist() for m in (1.6, 1.55, 1.5, 1.45)
            ],
            "field_source": "synthetic",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["field_source"] == "synthetic"
    assert body["expected_total_points"] > 0


def pytest_approx(value: float) -> object:
    import pytest

    return pytest.approx(value, rel=1e-6)


def test_race_breakdown_endpoint() -> None:
    r = client.post(
        "/v1/analysis/race-breakdown",
        json={
            "mass_kg": 0.055,
            "track_length_m": 20,
            "thrust": THRUST,
            "cda_m2": 4e-4,
            "crr": 0.01,
            "reaction_s": 0.2,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["budget_ms"]["reaction_ms"] == 200.0
    assert body["tornado"][0]["input"] == "thrust"
    assert body["exchange_rates"]["ms_per_gram"] > 0


def test_test_plan_endpoint_accepts_coast_downs() -> None:
    r = client.post(
        "/v1/analysis/test-plan",
        json={
            "thrust": THRUST,
            "cda_m2": 4e-4,
            "crr": 0.01,
            "candidates": [{"track_m": 20, "mass_kg": 0.05}],
            "coast_downs": [
                {"speed_mps": 10, "distance_m": 8, "mass_kg": 0.05},
                {"speed_mps": 2, "distance_m": 1, "mass_kg": 0.05},
            ],
            "sigma_s": 0.001,
            "budget": 8,
        },
    )
    assert r.status_code == 200
    assert r.json()["poorly_identified"] == []
    assert any(step["kind"] == "coast_down" for step in r.json()["steps"])


def test_design_comparison_checks_surfaces_and_uses_paired_race_samples(
    tmp_path, monkeypatch
) -> None:
    import json

    monkeypatch.setenv("DAEDALUS_DATA", str(tmp_path))
    geometry = {"length_m": 0.2, "width_m": 0.07, "height_m": 0.04}
    candidates = {}
    for name, cd in (("a", 0.2), ("b", 0.5)):
        design = tmp_path / "designs" / name
        source = design / "cfd" / "body.stl"
        source.parent.mkdir(parents=True)
        source.write_text(f"geometry {name}")
        (design / "geometry.json").write_text(
            json.dumps(
                {
                    **geometry,
                    "parts": [
                        {
                            "group": "body",
                            "label": "body",
                            "bbox_min_m": [0, -0.035, 0],
                            "bbox_max_m": [0.2, 0.035, 0.04],
                        }
                    ],
                }
            )
        )
        case = tmp_path / "runs" / name
        surface = case / "constant" / "triSurface" / "body.stl"
        surface.parent.mkdir(parents=True)
        surface.write_bytes(source.read_bytes())
        (case / "daedalus_result.json").write_text(
            json.dumps({"acceptance": "accepted", "succeeded": True, "cd": cd})
        )
        (case / "daedalus_manifest.json").write_text(
            json.dumps(
                {
                    "template": "test",
                    "config": {"speed_m_s": 20},
                    "car": geometry,
                    "reference": {"Aref_full_m2": 0.002, "U_m_s": 20},
                }
            )
        )
        candidates[name] = {"design": name, "run": name, "mass_kg": 0.05}
    payload = {**candidates, "track_length_m": 20, "thrust": THRUST, "crr": 0.01}
    route = "/v1/analysis/design-comparison"
    result = client.post(route, json=payload)
    assert result.status_code == 200, result.text
    assert result.json()["winner"] == "A"
    assert result.json()["delta_ms"][0] > 0
    (tmp_path / "runs/b/constant/triSurface/body.stl").write_text("wrong design")
    assert client.post(route, json=payload).status_code == 422


def test_racing_points_accepts_the_published_field_instead_of_samples() -> None:
    field = client.get("/v1/analysis/field").json()
    assert field["teams"] == 91 and field["source_url"].startswith("https://offthetrack.net/")
    base = {
        "car_time_s": np.random.default_rng(1).normal(1.05, 0.02, 200).tolist(),
        "reaction_mean_s": 0.2,
        "reaction_sd_s": 0.02,
    }
    r = client.post("/v1/analysis/racing-points", json={**base, "field": "world_finals_2026"})
    assert r.status_code == 200, r.text
    assert r.json()["field_source"] == "estimated"
    assert any("stronger field" in a for a in r.json()["assumptions"])
    assert client.post("/v1/analysis/racing-points", json=base).status_code == 422
    both = {**base, "field": "world_finals_2026", "other_best_total_s": [1.2]}
    assert client.post("/v1/analysis/racing-points", json=both).status_code == 422
