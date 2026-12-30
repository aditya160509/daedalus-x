"""Black box separation: recovers known runs, covers the truth, and admits what it cannot know."""

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from daedalus import blackbox, nominal
from daedalus.api import app

CAR = nominal.CAR
TRUTH = blackbox.truth(CAR)


def run(
    vibration_g: float, range_g: float = 200.0, seed: int = 0, *, timed: bool = True
) -> dict[str, object]:
    recording, time = blackbox.simulated_run(
        CAR, vibration_g=vibration_g, sensor_range_g=range_g, seed=seed
    )
    setup = blackbox.Setup(CAR.mass_kg, range_g, run_time_s=time if timed else None)
    return blackbox.separate(recording, setup, synthetic=True)


def inside(result: dict[str, object], name: str) -> bool:
    interval = result[name]
    assert isinstance(interval, dict)
    return bool(interval["low95"] <= TRUTH[name] <= interval["high95"])


def test_quiet_run_recovers_every_force() -> None:
    result = run(0.05)
    for name, tolerance in (("thrust_peak_n", 0.03), ("thrust_impulse_n_s", 0.01)):
        assert result[name]["value"] == pytest.approx(TRUTH[name], rel=tolerance)  # type: ignore[index]
    assert result["cda_m2"]["value"] == pytest.approx(TRUTH["cda_m2"], rel=0.12)  # type: ignore[index]
    assert result["drag_useful"] and result["provenance"] == "synthetic"
    assert result["bias_g"]["value"] == pytest.approx(0.15, abs=0.02)  # type: ignore[index]


@pytest.fixture(scope="module")
def many() -> Iterator[list[dict[str, object]]]:
    yield [run(0.5, seed=seed) for seed in range(8)]


def test_intervals_cover_the_truth(many: list[dict[str, object]]) -> None:
    for name in TRUTH:
        assert sum(inside(result, name) for result in many) >= 7, name


def test_intervals_are_not_padded(many: list[dict[str, object]]) -> None:
    impulse = [r["thrust_impulse_n_s"] for r in many]
    assert all(i["high95"] - i["low95"] < 0.08 * i["value"] for i in impulse)  # type: ignore[index]


def test_clipped_peak_is_reported_and_still_covered() -> None:
    result = run(0.5, range_g=16.0)
    assert result["clipped_samples"] > 10  # type: ignore[operator]
    assert any("16 g limit" in w for w in result["warnings"])  # type: ignore[attr-defined]
    assert inside(result, "thrust_peak_n") and inside(result, "cda_m2")
    peak = result["thrust_peak_n"]
    assert peak["high95"] - peak["low95"] > 0.25 * TRUTH["thrust_peak_n"]  # type: ignore[index]


def test_heavy_vibration_admits_the_drag_number_is_useless() -> None:
    result = run(4.0)
    assert not result["drag_useful"]
    assert "too high for a useful drag number" in result["warnings"][0]  # type: ignore[index]
    assert result["vibration_needed_g"] < result["vibration_g"]  # type: ignore[operator]


def test_gas_that_leaves_with_the_thrust_is_corrected_for() -> None:
    """A run made without `dynamics`: losing 8 g raises acceleration, which is not extra thrust."""
    step, gas, cda = 1e-4, 0.008, 0.0016
    t = np.arange(0, 1.2, step)
    thrust = np.where(t < 0.4, 22 * np.minimum(t / 0.015, 1) * np.exp(-t / 0.055), 0.0)
    impulse = float(np.trapezoid(thrust, t))
    mass = 0.063 - gas * np.cumsum(thrust) * step / impulse
    accel, v = np.zeros(len(t)), 0.0
    for i in range(len(t)):
        accel[i] = max(thrust[i] - 0.602 * cda * v * v - 0.012, 0 if v <= 0 else -99) / mass[i]
        v += accel[i] * step
    clock = np.arange(0, 1.4, 1e-3)
    noise = 0.2 * np.random.default_rng(1).standard_normal(len(clock))
    made = np.interp(clock - 0.3, t, accel / 9.80665, left=0.0) + np.where(clock > 0.3, noise, 0)
    recorded = blackbox.recording(clock, made)
    told, untold = (
        blackbox.separate(
            recorded, blackbox.Setup(0.063, 200, gas_kg=g, track_length_m=50), synthetic=False
        )
        for g in (gas, 0.0)
    )
    assert told["thrust_impulse_n_s"]["value"] == pytest.approx(impulse, rel=0.02)
    assert told["cda_m2"]["low95"] < cda < told["cda_m2"]["high95"]
    assert untold["cda_m2"]["value"] > 1.05 * cda
    assert blackbox.NO_GAS_WARNING in untold["warnings"]
    assert blackbox.NO_GAS_WARNING not in told["warnings"]


def test_csv_units_and_faults() -> None:
    recording, _ = blackbox.simulated_run(CAR, vibration_g=0.1, sensor_range_g=200)
    rows = zip(recording.t_s * 1000, recording.accel_g * 9.80665, strict=True)
    text = "# logger v1\ntime_ms,accel_m_s2\n" + "\n".join(f"{t:.4f},{a:.5f}" for t, a in rows)
    read = blackbox.read_csv(text)
    assert np.allclose(read.accel_g, recording.accel_g, atol=1e-5)
    with pytest.raises(blackbox.RunRejectedError, match="header"):
        blackbox.read_csv("t,a\n0,1\n")
    with pytest.raises(blackbox.RunRejectedError, match="gap"):
        t = np.r_[np.arange(200), np.arange(260, 400)] / 1000
        blackbox.recording(t, np.zeros(len(t)))
    with pytest.raises(blackbox.RunRejectedError, match="no launch"):
        flat = blackbox.recording(np.arange(1000) / 1000, np.zeros(1000))
        blackbox.separate(flat, blackbox.Setup(0.055, 200), synthetic=False)


def test_api_simulates_and_imports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DAEDALUS_DATA", str(tmp_path))
    client = TestClient(app)
    made_up = client.post("/v1/blackbox/simulate", json={"vibration_g": 0.3}).json()
    assert made_up["provenance"] == "synthetic" and made_up["result_artifact_id"] is None
    assert not list(tmp_path.iterdir())  # made-up runs leave no evidence behind
    recording, _ = blackbox.simulated_run(CAR, vibration_g=0.3, sensor_range_g=200)
    rows = "\n".join(f"{t},{a}" for t, a in zip(recording.t_s, recording.accel_g, strict=True))
    setup = {"mass_kg": CAR.mass_kg, "sensor_range_g": 200}
    sent = {"csv": "time_s,accel_g\n" + rows, "setup": setup}
    reply = client.post("/v1/blackbox/separate", json=sent)
    assert reply.status_code == 200 and reply.json()["provenance"] == "estimated"
    assert client.post("/v1/blackbox/separate", json={**sent, "csv": "x"}).status_code == 422
