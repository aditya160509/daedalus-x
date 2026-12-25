"""One 20 m run of our car, taken apart the way an F1 team takes apart a lap.

Up to four versions of the car are run through the same M2 model as every other race prediction and
laid over the same metres of track: speed, gap, forces and energy, then what each metre, each part
and each gram is worth in milliseconds, and how sure we can be that one version beats another.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from typing import Any

import numpy as np
from numpy.typing import NDArray

from daedalus.dynamics import G0, CarParams, ModelLevel, ThrustCurve, simulate
from daedalus.montecarlo import race_times

FloatArray = NDArray[np.float64]
POINTS = 401
MINI_SECTORS = 10
VALUE_BINS = 20
PROBE_N = 0.01  # about the weight of a 1 g mass: small enough to stay linear
STEP_S = 5e-4  # a tenth of a millisecond from the exact solver, and the same for every version
MAX_TIME_S = 6.0
PAIRED_RUNS = 2000


class RunError(ValueError):
    """The car does not reach the finish with these inputs."""


@dataclass(frozen=True)
class Version:
    name: str
    car: CarParams

    @property
    def thrust(self) -> ThrustCurve:
        if self.car.thrust is None:
            raise RunError(f"{self.name} has no thrust curve")
        return self.car.thrust

    @property
    def cda(self) -> float:
        return self.car.cda(0.0)


@dataclass(frozen=True)
class Uncertainty:
    """One standard deviation of what we do not know or cannot hold still."""

    thrust: float = 0.05
    cda: float = 0.05
    crr: float = 0.2
    mass_g: float = 0.1
    canister: float = 0.02  # shot to shot, different for every run


def analyse(
    versions: list[Version],
    parts: dict[str, float] | None = None,
    spread: Uncertainty | None = None,
) -> dict[str, Any]:
    """`parts` is each part's share of the drag, from CFD; it prices parts of the first version."""
    if not 1 <= len(versions) <= 4:
        raise ValueError("compare one to four versions")
    length = versions[0].car.track_length_m
    if any(v.car.track_length_m != length for v in versions):
        raise ValueError("every version must run the same track")
    s = np.linspace(0, length, POINTS)
    runs = [_trace(v, s) for v in versions]
    base = versions[0]
    edges = np.linspace(0, POINTS - 1, MINI_SECTORS + 1).round().astype(int)
    splits = np.array([np.diff(run["t"][edges]) for run in runs])
    return {
        "provenance": "predicted",
        "s": s.round(3).tolist(),
        "runs": [
            {
                "name": v.name,
                "time_s": float(run["t"][-1]),
                **{k: _tidy(run[k]) for k in run},
                "gap_ms": _tidy(1000 * (run["t"] - runs[0]["t"])),
                "phases": _phases(v, run, s),
                "energy": _energy(run),
                "traps": [
                    {"at_m": m, "km_h": round(float(np.interp(m, s, run["speed"])), 1)}
                    for m in np.linspace(0, length, 5)[1:].round(2).tolist()
                ],
            }
            for v, run in zip(versions, runs, strict=True)
        ],
        "mini_sectors": {
            "edges": edges.tolist(),
            "owner": splits.argmin(axis=0).tolist(),
            "ms": (1000 * splits).round(2).tolist(),
        },
        "force_value": force_value(base),
        "exchange": exchange(base),
        "parts": _part_costs(base, parts or {}),
        "trade_off": trade_off(versions),
        "duel": [
            _duel(base, other, spread or Uncertainty(), seed=i)
            for i, other in enumerate(versions[1:])
        ],
    }


def _tidy(values: FloatArray) -> list[float]:
    return [float(f"{v:.5g}") for v in values]


def _trace(version: Version, s: FloatArray) -> dict[str, FloatArray]:
    """Every channel of one run at even steps of distance."""
    result = simulate(version.car, ModelLevel.M2)
    if not result.finished:
        raise RunError(f"{version.name} does not reach the finish")
    x, keep = np.unique(result.x, return_index=True)  # standing still at the start repeats x
    t = np.interp(s, x, result.t[keep])
    v = np.interp(t, result.t, result.v)
    thrust, drag, rolling, tether = (
        np.interp(t, result.t, result.force_terms[k])
        for k in ("thrust_n", "drag_n", "rolling_n", "tether_n")
    )
    net = thrust - drag - rolling - tether
    # Energy is integrated on the solver's own fine steps, then read at the same metres.
    work = {
        name: np.interp(s, x, _cumulative(result.force_terms[f"{name}_n"], result.x)[keep])
        for name in ("thrust", "drag", "rolling", "tether")
    }
    return {
        "t": t,
        "speed": v * 3.6,
        "accel_g": net / (version.car.mass_kg + version.car.rotating_mass_kg) / G0,
        "thrust": thrust,
        "drag": drag,
        "rolling": rolling + tether,
        "power": thrust * v,
        "e_gas": work["thrust"],
        "e_drag": work["drag"],
        "e_rolling": work["rolling"] + work["tether"],
        "e_car": 0.5 * version.car.mass_kg * v**2,
        "e_wheels": 0.5 * version.car.rotating_mass_kg * v**2,
    }


def _cumulative(force: FloatArray, x: FloatArray) -> FloatArray:
    return np.concatenate([[0], np.cumsum(np.diff(x) * (force[1:] + force[:-1]) / 2)])


def _energy(run: dict[str, FloatArray]) -> dict[str, float]:
    """Where the gas's work has gone by the finish, in joules."""
    return {
        "gas": round(float(run["e_gas"][-1]), 3),
        "drag": round(float(run["e_drag"][-1]), 3),
        "rolling": round(float(run["e_rolling"][-1]), 3),
        "wheels": round(float(run["e_wheels"][-1]), 3),
        "speed": round(float(run["e_car"][-1]), 3),
    }


def _phases(version: Version, run: dict[str, FloatArray], s: FloatArray) -> list[dict[str, Any]]:
    """The run in up to three parts: speeding up, the gas fading, and coasting to the line."""
    peak = int(np.argmax(run["speed"]))
    burn = int(np.searchsorted(run["t"], version.thrust.burn_end_s))
    marks = sorted({0, peak, min(max(burn, peak), len(s) - 1), len(s) - 1})
    names = ["Speeding up", "Gas fading", "Coasting"][: len(marks) - 1]
    if len(marks) == 3 and burn >= len(s) - 1:
        names = ["Speeding up", "Gas fading"]
    elif len(marks) == 3:
        names = ["Speeding up", "Coasting"]
    return [
        {
            "name": name,
            "from_m": round(float(s[a]), 2),
            "to_m": round(float(s[b]), 2),
            "ms": round(1000 * float(run["t"][b] - run["t"][a]), 1),
            "km_h_change": round(float(run["speed"][b] - run["speed"][a]), 1),
            "drag_mean_n": round(float(run["drag"][a : b + 1].mean()), 3),
        }
        for name, (a, b) in zip(names, pairwise(marks), strict=True)
    ]


# --- what things are worth -----------------------------------------------------------------------


def _finish_times(version: Version, extra: FloatArray, edges: FloatArray) -> FloatArray:
    """Finish time with a small extra force on each stretch of track, one stretch per run.

    Midpoint steps on a common clock; only differences between the runs are used, so the shared
    error of the step cancels.
    """
    car, thrust = version.car, version.thrust
    inertia = car.mass_kg + car.rotating_mass_kg
    k = 0.5 * car.rho_kg_m3 * version.cda
    hold = car.crr * car.mass_kg * G0 + car.tether_force_n
    n = len(extra)
    x, v, done = np.zeros(n), np.zeros(n), np.full(n, np.nan)
    bins = np.arange(n)

    def accel(t: float, x: FloatArray, v: FloatArray) -> FloatArray:
        here = np.searchsorted(edges, x, side="right") - 1
        push = np.where(here == bins, extra, 0.0)
        a = (thrust(t) - k * v * v - hold + push) / inertia
        return np.where((v <= 0) & (a < 0), 0.0, a)

    t = 0.0
    while t < MAX_TIME_S and np.isnan(done).any():
        half_v = v + 0.5 * STEP_S * accel(t, x, v)
        half_x = x + 0.5 * STEP_S * v
        ahead = x + STEP_S * half_v
        crossed = np.isnan(done) & (ahead >= car.track_length_m)
        done[crossed] = (
            t + STEP_S * ((car.track_length_m - x) / np.maximum(ahead - x, 1e-12))[crossed]
        )
        v = v + STEP_S * accel(t + 0.5 * STEP_S, half_x, half_v)
        x = ahead
        t += STEP_S
    if np.isnan(done).any():
        raise RunError(f"{version.name} does not reach the finish")
    return done


def force_value(version: Version) -> dict[str, Any]:
    """Milliseconds won by 0.01 N less resistance on one stretch of track and nowhere else.

    This is the run's influence line: it says where on the track a saving pays the most.
    """
    length = version.car.track_length_m
    edges = np.linspace(0, length, VALUE_BINS + 1)
    extra = np.append(np.full(VALUE_BINS, PROBE_N), 0.0)
    done = _finish_times(version, extra, edges)
    width = length / VALUE_BINS
    return {
        "middle_m": ((edges[1:] + edges[:-1]) / 2).round(3).tolist(),
        "ms_per_metre": (1000 * (done[-1] - done[:-1]) / width).round(4).tolist(),
        "force_n": PROBE_N,
    }


def _times(version: Version, **changes: FloatArray) -> FloatArray:
    n = len(next(iter(changes.values())))
    car = version.car
    times = race_times(
        version.thrust,
        changes.get("thrust", np.ones(n)),
        changes.get("mass", np.full(n, car.mass_kg)),
        changes.get("cda", np.full(n, version.cda)),
        changes.get("crr", np.full(n, car.crr)),
        car.rho_kg_m3,
        car.track_length_m,
        ModelLevel.M2,
        STEP_S,
        tether_n=car.tether_force_n,
        rotating_kg=car.rotating_mass_kg,
    )
    return np.asarray(times, dtype=np.float64)


def exchange(version: Version) -> list[dict[str, Any]]:
    """What one sensible workshop step in each input is worth, biggest first."""
    car = version.car
    steps = (
        ("1 g less mass", "mass", car.mass_kg - 0.001),
        ("1 cm² less drag area", "cda", max(version.cda - 1e-4, 0)),
        ("10 % less rolling resistance", "crr", 0.9 * car.crr),
        ("1 % more thrust", "thrust", 1.01),
    )
    now = {"mass": car.mass_kg, "cda": version.cda, "crr": car.crr, "thrust": 1.0}
    rows = []
    for label, name, value in steps:
        t = _times(version, **{name: np.array([now[name], value])})
        rows.append({"step": label, "ms": round(1000 * float(t[0] - t[1]), 2)})
    return sorted(rows, key=lambda r: -float(str(r["ms"])))


def _part_costs(version: Version, parts: dict[str, float]) -> list[dict[str, Any]]:
    """Race time each part's drag costs: the run again with that share of the drag gone."""
    if not parts:
        return []
    names = list(parts)
    share = np.array([parts[n] for n in names])
    t = _times(version, cda=version.cda * np.append(1 - share, 1.0))
    rows = [
        {"part": n, "share_pct": round(100 * float(f), 1), "ms": round(1000 * float(t[-1] - x), 1)}
        for n, f, x in zip(names, share, t, strict=False)
    ]
    return sorted(rows, key=lambda r: -float(str(r["ms"])))


def trade_off(versions: list[Version]) -> dict[str, Any]:
    """Race time over mass and drag area, wide enough to hold every version."""
    base = versions[0]
    masses = np.array([v.car.mass_kg for v in versions])
    areas = np.array([v.cda for v in versions])
    mass = np.linspace(min(0.048, masses.min() - 0.002), max(0.070, masses.max() + 0.002), 25)
    cda = np.linspace(min(0.0006, areas.min() * 0.8), max(0.0026, areas.max() * 1.2), 25)
    grid_m, grid_a = np.meshgrid(mass, cda)
    t = _times(base, mass=grid_m.ravel(), cda=grid_a.ravel())
    return {
        "mass_g": (1000 * mass).round(2).tolist(),
        "cda_cm2": (1e4 * cda).round(2).tolist(),
        "ms": [None if not np.isfinite(v) else round(1000 * float(v), 1) for v in t],
        "versions": [
            {"name": v.name, "mass_g": 1000 * v.car.mass_kg, "cda_cm2": 1e4 * v.cda}
            for v in versions
        ],
    }


def _duel(a: Version, b: Version, u: Uncertainty, seed: int) -> dict[str, Any]:
    """How often b beats a, race by race.

    What neither car can escape (thrust level, how wrong our drag and friction are) moves both
    together; only the canister and the weighing differ between them. That is why a small gain can
    be near certain on paper and still take many races to see.
    """
    dice = np.random.default_rng(seed)
    n = PAIRED_RUNS
    thrust, cda, crr = (1 + sd * dice.standard_normal(n) for sd in (u.thrust, u.cda, u.crr))

    def race(version: Version, luck: float) -> FloatArray:
        return _times(
            version,
            thrust=np.maximum(thrust * (1 + luck * dice.standard_normal(n)), 0.05),
            cda=np.maximum(version.cda * cda, 0),
            crr=np.maximum(version.car.crr * crr, 0),
            mass=np.maximum(version.car.mass_kg + u.mass_g / 1000 * dice.standard_normal(n), 1e-3),
        )

    one_race = 1000 * (race(a, u.canister) - race(b, u.canister))
    better = 1000 * (race(a, 0) - race(b, 0))
    ok = np.isfinite(one_race) & np.isfinite(better)
    one_race, better = one_race[ok], better[ok]
    counts, edges = np.histogram(one_race, bins=40)
    noise = float(one_race.std())
    gain = float(better.mean())
    # Runs per car for a two-sided 95 % test with 80 % power
    needed = None if abs(gain) < 0.05 else int(np.ceil((2.8 * noise / gain) ** 2))
    return {
        "name": b.name,
        "faster_pct": round(100 * float(np.mean(better > 0)), 1),
        "wins_pct": round(100 * float(np.mean(one_race > 0)), 1),
        "gain_ms": round(gain, 2),
        "noise_ms": round(noise, 1),
        "runs_to_prove": max(needed, 2) if needed is not None else None,
        "histogram": {"edges_ms": edges.round(2).tolist(), "counts": counts.tolist()},
    }
