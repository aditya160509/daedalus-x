"""Lap maths on made-up laps; nothing here goes to the network."""

from __future__ import annotations

import numpy as np
import pytest

from daedalus import f1data


def _lap(pace: float) -> dict[str, object]:
    """A flat-out circle of 3 km with one braking zone; `pace` scales every speed."""
    s = np.linspace(0, 3000, f1data.POINTS)
    speed = pace * (250 - 150 * np.exp(-(((s - 1500) / 120) ** 2)))
    t = np.concatenate([[0], np.cumsum(np.diff(s) / f1data._middle(speed / 3.6))])
    angle = 2 * np.pi * s / 3000
    radius = 3000 / (2 * np.pi)
    slowing = np.gradient(speed) < -0.5
    channels = {
        "speed": speed,
        "throttle": np.where(slowing, 0.0, 100.0),
        "brake": np.where(slowing, 100.0, 0.0),
        "gear": np.full_like(s, 7.0),
    }
    x, y = radius * np.cos(angle), radius * np.sin(angle)
    return f1data._finish(s, t, channels, x, y, 0 * s) | {"lap_time": float(t[-1])}


def test_the_gap_at_the_line_is_the_difference_in_lap_time() -> None:
    fast, slow = _lap(1.0), _lap(0.98)
    result = f1data.compare("nowhere", [fast, slow])
    expected = float(slow["lap_time"]) - float(fast["lap_time"])  # type: ignore[arg-type]
    assert result["delta"][1][-1] == pytest.approx(expected, abs=0.02)
    assert set(result["mini_sectors"]["owner"]) == {0}
    assert result["summary"][0]["braking_pct"] > 0


def test_cornering_g_follows_speed_squared_over_radius() -> None:
    lap = _lap(1.0)
    radius = 3000 / (2 * np.pi)
    assert np.median(np.abs(lap["lat_g"])) == pytest.approx(  # type: ignore[arg-type]
        (250 / 3.6) ** 2 / radius / 9.81, rel=0.03
    )


def test_tyre_wear_is_recovered_from_mixed_stints() -> None:
    dice = np.random.default_rng(0)
    drivers = []
    for number in range(10):
        change = 14 + 2 * number
        laps = []
        for lap in range(1, 56):
            soft = lap <= change
            age = lap if soft else lap - change
            time = 90 + 0.1 * number - 0.05 * lap + (0.09 * age if soft else 0.5 + 0.04 * age)
            tyre = {"compound": "SOFT" if soft else "HARD", "age": age}
            laps.append({"lap": lap, "time": time + dice.normal(0, 0.05), "tyre": tyre})
        drivers.append({"number": number, "laps": laps})
    fits = {f["compound"]: f["ms_per_lap"] for f in f1data.tyre_wear(drivers)["fits"]}
    assert fits["SOFT"] == pytest.approx(90, abs=5)
    assert fits["HARD"] == pytest.approx(40, abs=5)


def test_a_broken_driven_lap_is_refused() -> None:
    lap = {"s": [0, 1], "t": [0, 1], "lapTime": 90}
    with pytest.raises(ValueError, match="incomplete"):
        f1data.driven_trace(lap, _lap(1.0))
