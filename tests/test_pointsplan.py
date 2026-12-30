"""Points-aware picks and live what-if (items 101, 102, 158)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from daedalus import nominal, oracle, parametric, pointsplan, rivals
from daedalus.api import app


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("DAEDALUS_DATA", str(tmp_path))
    return TestClient(app)


def test_every_page_gets_the_same_time_for_the_same_drag_area(client: TestClient) -> None:
    body = client.get("/v1/race/nominal").json()
    assert body["provenance"] == "estimated" and body["assumptions"]
    assert client.post("/v1/race/simulate", json=body["race"]).json()["time_s"] == body["time_s"]
    best = client.get("/v1/oracle/state").json()["best"]
    same = client.post("/v1/race/simulate", json={**body["race"], "cda_m2": best["cda_m2"]})
    assert best["race_time_s"] == pytest.approx(same.json()["time_s"], abs=1e-4)


def test_interpolated_points_match_scoring_one_design_directly() -> None:
    x = oracle.candidates(12, seed=1)
    gp = oracle.GP(x, oracle.synthetic_cda(x))
    units = oracle.candidates(80, seed=2)
    units = units[oracle.study_feasible(units)]
    field = rivals.sample_field(seed=0)
    plan = pointsplan.plan(
        gp,
        units,
        [field],
        reaction_mean_s=0.25,
        reaction_sd_s=0.03,
        sigma_mm=0.05,
        density_kg_m3=200.0,
    )
    pick = plan.recommended
    rng = np.random.default_rng(5)
    n = 4000
    car = replace(nominal.CAR, mass_kg=pick.mass_kg)
    times = pointsplan.car_times(
        car, rng.normal(pick.cda_mean_m2, pick.cda_sd_m2, n), pointsplan.run_noise(n, rng)
    )
    direct, _ = pointsplan.score(times, np.maximum(rng.normal(0.25, 0.03, n), 0), field)
    assert pick.time_s["p50"] == pytest.approx(np.median(times), abs=0.004)
    assert pick.expected_points + pick.expected_penalty_points == pytest.approx(direct, abs=4)
    assert pick.expected_points >= plan.lowest_drag.expected_points
    assert plan.gain.points == pytest.approx(
        pick.expected_points - plan.lowest_drag.expected_points
    )


def test_posterior_draws_are_joint_and_match_the_marginals() -> None:
    x = oracle.candidates(10, seed=1)
    gp = oracle.GP(x, oracle.synthetic_cda(x))
    pair = np.array([[0.5, 0.5, 0.5, 0.5], [0.5, 0.5, 0.5, 0.5001]])
    draws = gp.sample(pair, 5000, np.random.default_rng(0))
    mean, sd = gp.predict(pair)
    np.testing.assert_allclose(draws.mean(axis=0), mean, atol=4 * sd.max() / 5000**0.5)
    assert np.corrcoef(draws.T)[0, 1] > 0.99


def test_chord_near_its_limit_costs_points_and_mass_needs_a_density() -> None:
    edge, middle = [0.5, 0.5, 0.5, 0.25], [0.5, 0.5, 0.5, 0.5]
    penalties = pointsplan.chord_penalties(np.array([edge, middle]), 0.05)
    assert penalties[0] == pytest.approx(0.5, abs=0.05) and penalties[1] == 0
    units = np.array([[0.5, 0.0, 0.0, 0.5], [0.5, 1.0, 1.0, 0.5]])
    assert np.ptp(pointsplan.candidate_mass(units, None)) == 0
    light, heavy = pointsplan.candidate_mass(units, 200.0)
    assert 0.05 <= light < nominal.RACE.mass_kg < heavy


def test_shaped_volume_matches_the_cad_kernel() -> None:
    units = np.array([[0.2, 0.1, 0.9, 0.3], [0.8, 0.9, 0.2, 0.7]])

    def shaped(unit: np.ndarray) -> float:
        car = parametric.assembly(tuple(unit), parametric.STUDY_DIMENSIONS)
        names = {"Nose Cone", "Main Body", "Rear Wing"}
        return sum(part.volume for part in car.children if part.label in names)

    difference = shaped(units[1]) - shaped(units[0])
    assert np.diff(parametric.shaped_volume_mm3(units))[0] == pytest.approx(difference, rel=1e-6)


def test_points_endpoint_reports_a_decision_and_its_honest_limits(client: TestClient) -> None:
    body = client.post("/v1/oracle/points", json={"candidates": 40}).json()
    assert body["provenance"] == "synthetic"
    assert any("Mass is held" in a for a in body["assumptions"])
    for name in ("fastest", "safest", "recommended", "lowest_drag"):
        pick = body[name]
        assert pick["points_p10"] <= pick["expected_points"] <= pick["points_p90"]
        assert set(pick["params"]) == {v.name for v in oracle.VARIABLES}
    decision = body["decision"]
    assert decision["low95"] <= decision["points"] <= decision["high95"]
    assert decision["picked_id"] in decision["summary"]
    weighed = client.post("/v1/oracle/points", json={"candidates": 40, "body_density_kg_m3": 200})
    assert weighed.json()["recommended"]["mass_kg"] != pytest.approx(nominal.RACE.mass_kg, abs=1e-6)


def test_decision_says_when_the_gain_could_be_zero() -> None:
    assert not pointsplan.Gain(False, 0.2, 0.3, -0.4, 0.8).distinguishable
    assert pointsplan.Gain(False, 2.0, 0.3, 1.4, 2.6).distinguishable


def test_what_if_moves_the_right_way_and_flags_bad_inputs(client: TestClient) -> None:
    same = client.post("/v1/race/what-if", json={}).json()
    assert same["delta_ms"] == 0 and same["delta_points"] == 0 and same["trust"]["ok"]
    spin = client.post("/v1/race/what-if", json={"rotating_mass_kg": 0.005}).json()
    assert spin["delta_ms"] > 0 and spin["delta_points"] < 0
    light = client.post("/v1/race/what-if", json={"mass_kg": 0.0781}).json()
    assert not light["trust"]["ok"] and light["rule_penalty_points"] == 20
    assert not client.post("/v1/race/what-if", json={"cda_m2": 0.02}).json()["trust"]["ok"]
    missing = client.post("/v1/race/what-if", json={"design": "nope"})
    assert missing.status_code == 404
