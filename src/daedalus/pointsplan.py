"""Choose a design by expected racing points instead of lowest drag (items 101, 102, 158).

The expensive parts, race time and points, depend on a design only through its drag area and mass
once the rest of the car is held at nominal. Both are computed on a short grid with the same
simulated runs at every grid point, then interpolated for every posterior draw of every candidate.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import cast

import numpy as np

from daedalus import forge, forge_probability, nominal, oracle, parametric, rivals
from daedalus.dynamics import CarParams
from daedalus.montecarlo import race_times
from daedalus.outcome import FieldModel, FloatArray, expected_racing_outcome
from daedalus.raceanalysis import LEGAL_MIN_MASS_KG

CDA_NODES, MASS_NODES = 9, 9
DT_S = 1e-3  # adds under 0.15 ms here, and keeps live sliders and 200 candidates fast
RUNS = 400  # simulated runs per drag area
SCORE_DRAWS = 4000
POSTERIOR_DRAWS = 2000
PENALTY_SAMPLES = 2000
TAIL = 0.10


@dataclass(frozen=True)
class RunNoise:
    """Run-to-run spread, one entry per simulated run."""

    thrust_scale: FloatArray
    crr: FloatArray
    mass_kg: FloatArray


def no_noise(n: int) -> RunNoise:
    return RunNoise(np.ones(n), np.zeros(n), np.zeros(n))


def run_noise(n: int, rng: np.random.Generator) -> RunNoise:
    spread = nominal.RUN_SPREAD
    return RunNoise(
        1 + rng.standard_normal(n) * spread["thrust_scale"],
        rng.standard_normal(n) * spread["crr"],
        rng.standard_normal(n) * spread["mass_kg"],
    )


def car_times(car: CarParams, cda: FloatArray, noise: RunNoise) -> FloatArray:
    if car.thrust is None:
        raise ValueError("race times need a thrust curve")
    return race_times(
        car.thrust,
        noise.thrust_scale,
        car.mass_kg + noise.mass_kg,
        cda,
        np.clip(car.crr + noise.crr, 0.0, None),
        car.rho_kg_m3,
        car.track_length_m,
        dt_s=DT_S,
        tether_n=car.tether_force_n,
        rotating_kg=car.rotating_mass_kg,
    )


def nominal_times(cda: FloatArray, noise: RunNoise) -> FloatArray:
    return car_times(nominal.CAR, cda, noise)


def score(
    times_s: FloatArray, reaction_s: FloatArray, field: FieldModel
) -> tuple[float, FloatArray]:
    """Expected points and the points distribution (index = points) for one set of runs."""
    times = np.where(np.isfinite(times_s), times_s, np.inf)
    result = expected_racing_outcome(
        car_time_s=times,
        total_time_s=times + reaction_s,
        field_model=field,
        draws=SCORE_DRAWS,
    )
    points, weight = zip(*result.total_points_distribution, strict=True)
    return result.expected_total_points, np.bincount(points, weights=weight, minlength=256)


@lru_cache(maxsize=1)
def _rear_chord_rule() -> dict[str, object]:
    rules = cast("list[dict[str, object]]", forge.load_rulebook(forge.RULEBOOK)["rules"])
    return next(r for r in rules if r["measure"] == "rear_wing_chord")


def chord_penalties(units: FloatArray, sigma_mm: float) -> FloatArray:
    """Expected points lost on the rear-wing chord rule, the only rule the variables move."""
    rule = _rear_chord_rule()
    column = [v.name for v in oracle.VARIABLES].index("rear_wing_chord")

    def lost(chord: float) -> float:
        check = forge.Check(
            rule_id=str(rule["id"]),
            name=str(rule["name"]),
            page=cast("int", rule["page"]),
            unit=str(rule["unit"]),
            value=chord,
            min=cast("float", rule["min"]),
            max=cast("float", rule["max"]),
            margin=None,
            state="at_risk",
            penalty=str(rule["penalty"]),
            parts=(),
            note="",
        )
        return forge_probability.manufacturing_risk(
            [check], sigma_mm=sigma_mm, samples=PENALTY_SAMPLES
        ).expected_points_lost

    return np.array([lost(float(c)) for c in oracle.to_physical(units)[:, column]])


def candidate_mass(units: FloatArray, density_kg_m3: float | None) -> FloatArray:
    """Nominal mass, shifted by each design's volume difference when the body density is known."""
    if density_kg_m3 is None:
        return np.full(len(units), nominal.RACE.mass_kg)
    centre = parametric.shaped_volume_mm3(np.full((1, oracle.DIM), 0.5))
    extra = (parametric.shaped_volume_mm3(units) - centre) * 1e-9 * density_kg_m3
    # Officials ballast an underweight car, so a lighter design gains nothing below the minimum.
    return np.maximum(nominal.RACE.mass_kg + extra, LEGAL_MIN_MASS_KG)


@dataclass(frozen=True)
class Pick:
    index: int
    unit: tuple[float, ...]
    mass_kg: float
    cda_mean_m2: float
    cda_sd_m2: float
    time_s: dict[str, float]
    expected_points: float
    points_p10: float
    points_p90: float
    points_worst_tenth: float
    expected_penalty_points: float


@dataclass(frozen=True)
class Gain:
    """Points of the recommended design minus the lowest-drag design."""

    same_design: bool
    points: float
    sd: float
    low95: float
    high95: float

    @property
    def distinguishable(self) -> bool:
        return not self.same_design and (self.low95 > 0 or self.high95 < 0)


@dataclass(frozen=True)
class Plan:
    fastest: Pick
    safest: Pick
    recommended: Pick
    lowest_drag: Pick
    gain: Gain


def plan(
    gp: oracle.GP,
    units: FloatArray,
    fields: Sequence[FieldModel],
    *,
    reaction_mean_s: float,
    reaction_sd_s: float,
    sigma_mm: float,
    density_kg_m3: float | None = None,
    seed: int = 0,
) -> Plan:
    rng = np.random.default_rng(seed)
    count = len(units)
    # Joint draws keep neighbouring designs correlated, so differences are not overstated.
    cda = np.maximum(gp.sample(units, POSTERIOR_DRAWS, rng), 1e-5)
    nodes = np.linspace(cda.min(), cda.max(), CDA_NODES)
    mass = candidate_mass(units, density_kg_m3)
    mass_nodes = np.linspace(mass.min(), mass.max(), MASS_NODES) if np.ptp(mass) else mass[:1]
    noise = run_noise(RUNS, rng)
    repeated = RunNoise(*(np.tile(a, CDA_NODES) for a in vars(noise).values()))
    times = np.array(
        [
            car_times(replace(nominal.CAR, mass_kg=float(m)), np.repeat(nodes, RUNS), repeated)
            for m in mass_nodes
        ]
    ).reshape(-1, CDA_NODES, RUNS)
    if not np.all(np.isfinite(times)):
        raise ValueError("the nominal car does not finish at every sampled drag area")
    reaction = np.maximum(rng.normal(reaction_mean_s, reaction_sd_s, RUNS), 0.0)
    scored = [[[score(row, reaction, f) for f in fields] for row in block] for block in times]
    expected = np.array([[[s[0] for s in cell] for cell in block] for block in scored])
    distribution = np.array([[[s[1] for s in cell] for cell in block] for block in scored])

    def for_mass(table: FloatArray) -> FloatArray:
        """Tables indexed (mass, cda, ...) turned into one (cda, ...) table per candidate."""
        if len(mass_nodes) == 1:
            return np.broadcast_to(table[0], (count, *table.shape[1:]))
        place = (mass - mass_nodes[0]) / (mass_nodes[1] - mass_nodes[0])
        low = np.clip(place.astype(int), 0, MASS_NODES - 2)
        share = (place - low).reshape(-1, *[1] * (table.ndim - 1))
        return np.asarray(table[low] * (1 - share) + table[low + 1] * share)

    position = (cda - nodes[0]) / max(nodes[1] - nodes[0], 1e-15)
    left = np.clip(position.astype(int), 0, CDA_NODES - 2)
    frac = position - left
    field_of = (np.arange(POSTERIOR_DRAWS) % len(fields))[:, None]
    run_of = (np.arange(POSTERIOR_DRAWS) % RUNS)[:, None]
    columns = np.broadcast_to(np.arange(count), cda.shape)

    def at(table: FloatArray, last: np.ndarray) -> FloatArray:
        low, high = table[columns, left, last], table[columns, left + 1, last]
        return np.asarray(low + frac * (high - low))

    time_draws = at(for_mass(times), run_of)
    penalty = chord_penalties(units, sigma_mm)
    points = at(for_mass(expected), field_of) - penalty

    weights = np.zeros((count, CDA_NODES, len(fields)))
    rows = np.broadcast_to(field_of, cda.shape)
    np.add.at(weights, (columns, left, rows), 1 - frac)
    np.add.at(weights, (columns, left + 1, rows), frac)
    pmf = np.einsum("cnk,cnkp->cp", weights / POSTERIOR_DRAWS, for_mass(distribution))
    cumulative = np.cumsum(pmf, axis=1)
    in_tail = np.diff(np.minimum(cumulative, TAIL), axis=1, prepend=0.0)
    worst = in_tail @ np.arange(pmf.shape[1]) / TAIL - penalty

    mean_cda = cda.mean(axis=0)
    mean_points = points.mean(axis=0)

    def pick(i: int) -> Pick:
        p10, p50, p90 = np.quantile(time_draws[:, i], (0.1, 0.5, 0.9))
        return Pick(
            index=i,
            unit=tuple(units[i].tolist()),
            mass_kg=float(mass[i]),
            cda_mean_m2=float(mean_cda[i]),
            cda_sd_m2=float(cda[:, i].std()),
            time_s={"p10": float(p10), "p50": float(p50), "p90": float(p90)},
            expected_points=float(mean_points[i]),
            points_p10=float(np.searchsorted(cumulative[i], 0.1) - penalty[i]),
            points_p90=float(np.searchsorted(cumulative[i], 0.9) - penalty[i]),
            points_worst_tenth=float(worst[i]),
            expected_penalty_points=float(penalty[i]),
        )

    lowest, chosen = int(np.argmin(mean_cda)), int(np.argmax(mean_points))
    difference = points[:, chosen] - points[:, lowest]
    low, high = np.quantile(difference, (0.025, 0.975))
    return Plan(
        fastest=pick(int(np.argmin(time_draws.mean(axis=0)))),
        safest=pick(int(np.argmax(worst))),
        recommended=pick(chosen),
        lowest_drag=pick(lowest),
        gain=Gain(
            chosen == lowest,
            float(difference.mean()),
            float(difference.std()),
            float(low),
            float(high),
        ),
    )


@dataclass(frozen=True)
class Setup:
    """One car and driver for the live what-if sliders."""

    mass_kg: float = nominal.RACE.mass_kg
    cda_m2: float = nominal.RACE.cda_m2
    crr: float = nominal.RACE.crr
    tether_force_n: float = nominal.RACE.tether_force_n
    rotating_mass_kg: float = nominal.RACE.rotating_mass_kg
    manufacturing_sigma_mm: float = nominal.MANUFACTURING_SIGMA_MM
    reaction_mean_s: float = nominal.REACTION_MEAN_S


@dataclass(frozen=True)
class SetupScore:
    time_s: float | None  # None when the car does not finish
    racing_points: float
    rule_penalty_points: float

    @property
    def expected_points(self) -> float:
        return self.racing_points - self.rule_penalty_points


@lru_cache(maxsize=2)
def _what_if_fields(rivals_count: int) -> tuple[FieldModel, ...]:
    return tuple(rivals.sample_field(rivals_count, seed) for seed in range(2))


def _mass_penalty(mass_kg: float) -> float:
    margin_g = (mass_kg - LEGAL_MIN_MASS_KG) * 1000
    return 0.0 if margin_g >= -1e-9 else forge.penalty_points("10 pts/g PP", margin_g) or 0.0


@lru_cache(maxsize=32)
def score_setup(
    setup: Setup, rivals_count: int = rivals.DEFAULT_RIVALS, checks: tuple[forge.Check, ...] = ()
) -> SetupScore:
    """Time and points for one setup; the fixed seed gives every setup the same simulated runs."""
    rng = np.random.default_rng(0)
    noise = run_noise(RUNS, rng)
    # Entry 0 carries no noise: it is the headline time.
    noise.thrust_scale[0], noise.crr[0], noise.mass_kg[0] = 1.0, 0.0, 0.0
    car = replace(
        nominal.CAR,
        mass_kg=setup.mass_kg,
        crr=setup.crr,
        tether_force_n=setup.tether_force_n,
        rotating_mass_kg=setup.rotating_mass_kg,
    )
    times = car_times(car, np.full(RUNS, setup.cda_m2), noise)
    reaction = np.maximum(rng.normal(setup.reaction_mean_s, nominal.REACTION_SD_S, RUNS), 0.0)
    points = [score(times, reaction, field)[0] for field in _what_if_fields(rivals_count)]
    penalty = _mass_penalty(setup.mass_kg)
    if checks:
        penalty += forge_probability.manufacturing_risk(
            list(checks), sigma_mm=setup.manufacturing_sigma_mm, samples=PENALTY_SAMPLES
        ).expected_points_lost
    return SetupScore(
        float(times[0]) if np.isfinite(times[0]) else None, float(np.mean(points)), penalty
    )


def distrust(setup: Setup, time_s: float | None, observed_cda_m2: Sequence[float]) -> list[str]:
    """Why a what-if answer should not be trusted; empty when the inputs are in range."""
    known = [nominal.RACE.cda_m2, *observed_cda_m2]
    low, high = 0.5 * min(known), 1.5 * max(known)
    checks = (
        (
            setup.mass_kg < LEGAL_MIN_MASS_KG,
            "Mass is below the legal minimum: 50 g plus a full cartridge of about 30 g.",
        ),
        (
            setup.mass_kg > 0.1,
            "Mass is above 100 g, far heavier than a race car.",
        ),
        (
            not low <= setup.cda_m2 <= high,
            f"Drag area is outside {low * 1e4:.1f} to {high * 1e4:.1f} cm², half the smallest to "
            "1.5 times the largest value in use.",
        ),
        (setup.crr > 0.1, "Rolling resistance above 0.1 is not a free-rolling wheel."),
        (setup.tether_force_n > 0.5, "Tether drag above 0.5 N is a jammed guide, not a race run."),
        (
            setup.rotating_mass_kg > 0.25 * setup.mass_kg,
            "Rotating mass is more than a quarter of the car's mass.",
        ),
        (setup.reaction_mean_s < 0.1, "A reaction under 0.1 s is faster than people can react."),
        (time_s is None, "The car stops before the finish line."),
    )
    return [reason for broken, reason in checks if broken]
