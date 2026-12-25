"""The run analysis against answers known another way."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from daedalus import nominal, runanalysis
from daedalus.dynamics import CarParams, ThrustCurve, simulate
from daedalus.runanalysis import Version

CAR = nominal.CAR
BASE = Version("now", CAR)
LIGHT = Version("lighter", replace(CAR, mass_kg=CAR.mass_kg - 0.002))


@pytest.fixture(scope="module")
def result() -> dict[str, object]:
    return runanalysis.analyse([BASE, LIGHT], {"wheels": 0.7, "body": 0.3})


def test_time_matches_the_race_model(result: dict[str, object]) -> None:
    assert result["runs"][0]["time_s"] == pytest.approx(simulate(CAR).time_s, abs=1e-6)


def test_energy_balances(result: dict[str, object]) -> None:
    e = result["runs"][0]["energy"]
    assert e["drag"] + e["rolling"] + e["wheels"] + e["speed"] == pytest.approx(e["gas"], rel=2e-3)


def test_force_value_adds_up_to_the_same_force_saved_all_along(result: dict[str, object]) -> None:
    value = result["force_value"]
    length = CAR.track_length_m / len(value["ms_per_metre"])
    everywhere = sum(value["ms_per_metre"]) * length
    # The same 0.01 N taken off rolling resistance for the whole run
    less = replace(CAR, crr=CAR.crr - value["force_n"] / (CAR.mass_kg * 9.80665))
    direct = 1000 * (simulate(CAR).time_s - simulate(less).time_s)
    assert everywhere == pytest.approx(direct, rel=0.02)


def test_a_saving_early_is_worth_more_than_a_late_one(result: dict[str, object]) -> None:
    value = result["force_value"]["ms_per_metre"]
    assert value[2] > 3 * value[-2] > 0


def test_mini_sectors_sum_to_the_gap(result: dict[str, object]) -> None:
    ms = np.array(result["mini_sectors"]["ms"])
    assert (ms[1] - ms[0]).sum() == pytest.approx(result["runs"][1]["gap_ms"][-1], abs=0.1)


def test_a_lighter_car_is_surely_faster_but_does_not_win_every_race(
    result: dict[str, object],
) -> None:
    duel = result["duel"][0]
    assert duel["faster_pct"] == 100
    assert 50 < duel["wins_pct"] < 100
    assert duel["runs_to_prove"] > 1


def test_the_part_with_more_drag_costs_more_time(
    result: dict[str, object],
) -> None:
    parts = {p["part"]: p["ms"] for p in result["parts"]}
    assert parts["wheels"] > parts["body"] > 0


def test_a_car_that_stops_is_refused() -> None:
    weak = ThrustCurve(np.array([0.0, 0.1]), np.array([1.0, 0.0]))
    stuck = Version("stuck", CarParams(mass_kg=0.2, track_length_m=20, thrust=weak, crr=0.2))
    with pytest.raises(runanalysis.RunError, match="stuck"):
        runanalysis.analyse([stuck])
