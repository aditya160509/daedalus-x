"""Race tools that need no physical car: items 142, 105, 106, 149, 151 and 141."""

from __future__ import annotations

import csv
import math
from dataclasses import replace
from functools import lru_cache
from itertools import combinations

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import norm, t

from daedalus import nominal, pointsplan, rivals
from daedalus.dynamics import G0, CarParams
from daedalus.lab import core
from daedalus.lab.core import Field, Report, Tool, Values, fmt, num, stat, table
from daedalus.montecarlo import race_times
from daedalus.outcome import (
    FieldModel,
    FloatArray,
    RacingOutcome,
    choose_cars,
    expected_racing_outcome,
)
from daedalus.paths import REPO_ROOT
from daedalus.raceanalysis import LEGAL_MIN_MASS_KG

SEASONS = ("india-nf-2025-26",)
LAUNCHES = ("manual", "automatic")
SAMPLES = 4000
MIN_REACTION_MS = 100.0  # a faster "reaction" is a guess, not a reaction
ESTIMATE = "Thrust is an estimate tuned on seven real cars, not a test of our own cartridge."

CAR_FIELDS = (
    Field("mass_g", "Launch mass", default=80, unit="g", min=20, max=300),
    Field("cda_cm2", "Drag area", default=15.4, unit="cm²", min=0, max=500),
    Field("crr", "Rolling resistance", default=0.025, min=0, max=0.5),
)
REACTION_FIELDS = (
    Field("reaction_ms", "Mean reaction", default=250, unit="ms", min=100, max=1000),
    Field("reaction_sd_ms", "Reaction spread", default=30, unit="ms", min=0, max=300),
)
RIVALS = Field("rivals", "Other teams", default=rivals.DEFAULT_RIVALS, min=16, max=200)


def one_time(car: CarParams, thrust_scale: float = 1.0) -> float:
    """Finish time of one car with no run-to-run noise; NaN when it stops short."""
    noise = pointsplan.RunNoise(np.full(1, thrust_scale), np.zeros(1), np.zeros(1))
    return float(pointsplan.car_times(car, np.full(1, car.cda(0.0)), noise)[0])


def car_of(values: Values) -> CarParams:
    return replace(
        nominal.CAR,
        mass_kg=num(values, "mass_g") / 1000,
        cda_m2=num(values, "cda_cm2") / 1e4,
        crr=num(values, "crr"),
    )


def season_outcome(
    times_s: FloatArray, reaction_s: FloatArray, launch: str, count: int
) -> RacingOutcome:
    """India NF racing points; automatic launch removes reaction from every car's total."""
    times = np.where(np.isfinite(times_s), times_s, np.inf)
    field = rivals.sample_field(count, 0)
    total = times + reaction_s
    if launch == "automatic":
        cars = np.sort(field.other_best_car_s)
        field = FieldModel(cars, cars, tuple(cars[: 2 ** (4 - r)] for r in range(4)), "estimated")
        total = times
    return expected_racing_outcome(car_time_s=times, total_time_s=total, field_model=field)


def reaction_samples(mean_ms: float, sd_ms: float, n: int, seed: int = 1) -> FloatArray:
    draws = np.random.default_rng(seed).normal(mean_ms, sd_ms, n)
    return np.asarray(np.maximum(draws, 0.0) / 1000, dtype=np.float64)


def points_engine(values: Values) -> Report:
    car = car_of(values)
    noise = pointsplan.run_noise(SAMPLES, np.random.default_rng(0))
    times = pointsplan.car_times(car, np.full(SAMPLES, car.cda(0.0)), noise)
    reaction = reaction_samples(num(values, "reaction_ms"), num(values, "reaction_sd_ms"), SAMPLES)
    results = {
        launch: season_outcome(times, reaction, launch, int(num(values, "rivals")))
        for launch in LAUNCHES
    }
    chosen = results[core.text(values, "launch")]
    proof = (
        f"{core.text(values, 'season')} formulas C9.5, C9.6 and C9.6.1; {SAMPLES} simulated runs "
        "against a field sampled from World Finals 2026 times. Estimated."
    )
    return core.report(
        "predicted",
        stats=[
            stat("Expected points", fmt(chosen.expected_total_points, 1), "pts", proof),
            stat("Time", fmt(float(np.nanmedian(times))), "s", ESTIMATE),
            stat("Fastest-car chance", fmt(100 * chosen.fastest_car_probability, 1), "%", proof),
        ],
        tables=[
            table(
                "Manual against automatic launch",
                ["Part", "Manual", "Automatic"],
                [
                    [name, *(fmt(float(getattr(results[k], key)), 1) for k in LAUNCHES)]
                    for name, key in (
                        ("Reaction / time races", "reaction_points_mean"),
                        ("Knockout", "knockout_points_mean"),
                        ("Fastest car", "expected_bonus_points"),
                        ("Total", "expected_total_points"),
                    )
                ],
            )
        ],
        notes=[
            "The rulebook disagrees with itself: C9.1 says automatic launch, C9.4 and C9.7.2 "
            "describe manual launch. Ask the organisers which applies.",
            "With automatic launch, driver reaction is left out of every team's total time.",
            rivals.CAVEAT,
        ],
    )


def _car_samples(
    values: Values, car: str, runs: dict[str, list[float]], rng: np.random.Generator
) -> tuple[FloatArray, float, float, int]:
    measured = runs.get(car, [])
    if len(measured) >= 3:
        mean, sd = float(np.mean(measured)), float(np.std(measured, ddof=1))
    else:
        mean, sd = num(values, f"{car.lower()}_s"), num(values, f"{car.lower()}_sd_ms") / 1000
    draws = np.maximum(rng.normal(mean, sd, SAMPLES), 0.1)
    return draws, mean, sd, len(measured)


def car_advisor(values: Values) -> Report:
    rng = np.random.default_rng(0)
    runs = core.groups(core.rows(values, "runs"), "car", "time_s")
    if set(runs) - {"A", "B"}:
        raise ValueError("car must be A or B")
    a, a_mean, a_sd, a_n = _car_samples(values, "A", runs, rng)
    b, b_mean, b_sd, b_n = _car_samples(values, "B", runs, rng)
    attempts = core.column(core.rows(values, "reactions"), "reaction_ms")
    valid = [ms for ms in attempts if ms >= MIN_REACTION_MS]
    mean_ms = float(np.mean(valid)) if len(valid) >= 3 else num(values, "reaction_ms")
    sd_ms = float(np.std(valid, ddof=1)) if len(valid) >= 3 else num(values, "reaction_sd_ms")
    reaction = reaction_samples(mean_ms, sd_ms, SAMPLES)
    field = rivals.sample_field(int(num(values, "rivals")), 0)
    pick = choose_cars(a + reaction, b + reaction, field.round_opponents_s)

    best = a if pick.best_single_car == "A" else b
    base = season_outcome(best, reaction, "manual", int(num(values, "rivals")))
    quicker = season_outcome(
        best, np.maximum(reaction - 0.01, 0), "manual", int(num(values, "rivals"))
    )
    steady = season_outcome(
        best,
        reaction_samples(mean_ms, sd_ms / 2, SAMPLES),
        "manual",
        int(num(values, "rivals")),
    )
    early = len(attempts) - len(valid)
    advice = [
        "10 ms faster reaction is worth "
        f"{quicker.expected_total_points - base.expected_total_points:+.1f} points.",
        "Halving the reaction spread is worth "
        f"{steady.expected_total_points - base.expected_total_points:+.1f} points.",
    ]
    if early:
        advice.append(
            f"{early} of {len(attempts)} attempts were under {MIN_REACTION_MS:.0f} ms: that is "
            "guessing. React to the lights."
        )
    proof = "Normal spread fitted to each car's runs, or your entered mean and spread."
    return core.report(
        "predicted",
        stats=[
            stat("Race car", pick.best_single_car, proof="Higher expected knockout points."),
            stat("Knockout points", fmt(pick.expected_points, 1), "pts", proof),
            stat(
                "Gain from switching cars",
                fmt(pick.gain_points, 2),
                "pts",
                "Choosing per round against always racing the better car (C9.7.2b).",
            ),
        ],
        tables=[
            table(
                "Cars",
                ["Car", "Mean", "Spread", "Measured runs"],
                [
                    ["A", f"{a_mean:.3f} s", f"{a_sd * 1000:.0f} ms", str(a_n)],
                    ["B", f"{b_mean:.3f} s", f"{b_sd * 1000:.0f} ms", str(b_n)],
                ],
            ),
            table(
                "Round by round",
                ["Round", "Car", "Win chance"],
                [
                    [str(i + 1), car, f"{100 * p:.0f}%"]
                    for i, (car, p) in enumerate(
                        zip(pick.choices, pick.round_win_probabilities, strict=True)
                    )
                ],
            ),
        ],
        notes=[*advice, "A car with fewer than 3 runs uses the entered mean and spread."],
    )


def faster(values: Values) -> Report:
    """Chance that a timing gain is real, and how many runs would settle it."""
    runs = core.groups(core.rows(values, "runs"), "car", "time_s")
    if runs:
        if set(runs) != {"A", "B"} or min(len(v) for v in runs.values()) < 3:
            raise ValueError("enter at least 3 runs for each of car A and car B")
        a, b = np.array(runs["A"]), np.array(runs["B"])
        gain = float(a.mean() - b.mean())  # positive: B is faster
        va, vb = a.var(ddof=1) / a.size, b.var(ddof=1) / b.size
        se = math.sqrt(va + vb)
        df = (va + vb) ** 2 / (va**2 / (a.size - 1) + vb**2 / (b.size - 1)) if se else 1.0
        spread = math.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
        done = min(a.size, b.size)
    else:
        gain = num(values, "gain_ms") / 1000
        spread = num(values, "spread_ms") / 1000
        done = int(num(values, "runs_each"))
        se = spread * math.sqrt(2 / done)
        df = 2.0 * done - 2
    if se <= 0 or spread <= 0:
        raise ValueError("the runs have no spread, so the chance cannot be estimated")
    real = float(t.cdf(abs(gain) / se, df))
    # 80% chance of passing a two-sided 5% test.
    need = (
        math.ceil(2 * ((norm.ppf(0.975) + norm.ppf(0.8)) * spread / abs(gain)) ** 2)
        if abs(gain) > 1e-6
        else None
    )
    counts = np.arange(3, min(max(need or 100, 30) * 2, 1000) + 1)
    curve = 100 * norm.cdf(abs(gain) / (spread * np.sqrt(2 / counts)))
    name = "B" if gain > 0 else "A"
    source = "entered runs" if runs else "entered summary"
    return core.report(
        "measured" if runs else "estimated",
        stats=[
            stat(
                f"Chance car {name} is really faster",
                fmt(100 * real, 0),
                "%",
                f"Welch t on the {source}, no prior preference. Run order and lane must be mixed.",
                "ok" if real >= 0.95 else "risk",
            ),
            stat("Gap", fmt(abs(gain) * 1000, 1), "ms"),
            stat("Spread per run", fmt(spread * 1000, 1), "ms"),
            stat(
                "Runs per car needed",
                "more than 1000" if need is None or need > 1000 else str(need),
                proof="For an 80% chance of passing a 5% test if the gap is as large as it looks.",
                tone="ok" if need is not None and done >= need else "risk",
            ),
        ],
        charts=[
            core.chart(
                "Chance the faster car also times faster",
                "Runs per car",
                "%",
                core.series("chance", counts.tolist(), curve.tolist()),
            )
        ],
        notes=[] if runs else ["Paste real runs to replace the entered summary."],
    )


MATERIALS = {
    "PA12 nylon": (1010.0, 45e6),
    "Acetal": (1410.0, 65e6),
    "Aluminium 6061": (2700.0, 240e6),
}
HUB_WIDTH_M = 0.006
WEB_CONTACT_M = 0.002  # assumed patch of web carrying the point load
FRONT_WIDTH_M, REAR_WIDTH_M = 0.0133, 0.0173  # Garuda's contact widths; rules need 13 and 17 mm
BEARING_DIAMETER_REF_M = 0.0283


def wheel_mass_inertia(
    diameter_m: float,
    width_m: float,
    rim_m: float,
    web_m: float,
    bore_m: float,
    hub_m: float,
    density: float,
) -> tuple[float, float]:
    """Mass and spin inertia of a rim, web and hub wheel."""
    outer, inner = diameter_m / 2, diameter_m / 2 - rim_m
    rh, rb = hub_m / 2, bore_m / 2
    if not rb < rh < inner:
        raise ValueError("need bore < hub < inside of the rim")
    rings = ((outer, inner, width_m), (inner, rh, web_m), (rh, rb, HUB_WIDTH_M))
    mass = sum(density * math.pi * (a * a - b * b) * w for a, b, w in rings)
    inertia = sum(density * math.pi / 2 * (a**4 - b**4) * w for a, b, w in rings)
    return mass, inertia


def thinnest_rim(load_n: float, diameter_m: float, width_m: float, allowed_pa: float) -> float:
    """Rim ring squeezed across a diameter (M = FR/pi), ignoring the web: conservative."""
    return math.sqrt(6 * load_n * diameter_m / 2 / (math.pi * width_m * allowed_pa))


def wheels(values: Values) -> Report:
    density, strength = MATERIALS[core.text(values, "material")]
    load, safety = num(values, "load_n"), num(values, "safety")
    thinnest = num(values, "min_wall_mm") / 1000
    bore, hub = num(values, "bore_mm") / 1000, num(values, "hub_mm") / 1000
    base_car = car_of(values)

    def fit(
        diameter: float, rim: float | None, web: float | None
    ) -> tuple[float, float, list[str]]:
        total_mass = total_rot = 0.0
        sizes = []
        for width in (FRONT_WIDTH_M, REAR_WIDTH_M):
            t_rim = rim or max(thinnest, thinnest_rim(load, diameter, width, strength / safety))
            t_web = web or max(thinnest, safety * load / (strength * WEB_CONTACT_M))
            mass, inertia = wheel_mass_inertia(diameter, width, t_rim, t_web, bore, hub, density)
            total_mass += 2 * mass
            total_rot += 2 * inertia / (diameter / 2) ** 2
            sizes.append(f"{t_rim * 1000:.2f} / {t_web * 1000:.2f}")
        return total_mass, total_rot, sizes

    now_d = num(values, "now_diameter_mm") / 1000
    now = fit(now_d, num(values, "now_rim_mm") / 1000, num(values, "now_web_mm") / 1000)

    def race(diameter: float, mass: float, rot: float) -> tuple[float, pointsplan.SetupScore]:
        total = max(base_car.mass_kg - now[0] + mass, LEGAL_MIN_MASS_KG)
        # Bearing drag acts through the wheel radius, so a bigger wheel rolls a little easier.
        crr = base_car.crr * BEARING_DIAMETER_REF_M / diameter
        car = replace(base_car, mass_kg=total, rotating_mass_kg=rot, crr=crr)
        setup = pointsplan.Setup(
            mass_kg=total, cda_m2=base_car.cda(0.0), crr=crr, rotating_mass_kg=rot
        )
        return one_time(car), pointsplan.score_setup(setup)

    base_time, base_score = race(now_d, now[0], now[1])
    options = []
    for diameter in np.arange(28.0, 32.01, 0.5) / 1000:
        mass, rot, sizes = fit(float(diameter), None, None)
        time_s, score = race(float(diameter), mass, rot)
        options.append((time_s, float(diameter), mass, rot, sizes, score))
    best = min(options, key=lambda o: o[0])
    proof = (
        "Ring-bending strength check, then the race model. Estimated: confirm with a load test "
        "before racing."
    )
    return core.report(
        "predicted",
        stats=[
            stat("Best diameter", fmt(best[1] * 1000, 1), "mm", proof),
            stat("Time gained", fmt((base_time - best[0]) * 1000, 2), "ms", proof),
            stat(
                "Points gained",
                fmt(best[5].expected_points - base_score.expected_points, 2),
                "pts",
                proof,
            ),
            stat("Four wheels", fmt(best[2] * 1000, 2), "g", f"Now {now[0] * 1000:.2f} g."),
        ],
        tables=[
            table(
                "Lightest safe wheel at each diameter (rim / web, mm)",
                ["Diameter mm", "Front", "Rear", "Mass g", "Rotating g", "Time s"],
                [
                    [
                        f"{d * 1000:.1f}",
                        sizes[0],
                        sizes[1],
                        f"{m * 1000:.2f}",
                        f"{r * 1000:.2f}",
                        fmt(time_s, 4),
                    ]
                    for time_s, d, m, r, sizes, _ in options
                ],
            )
        ],
        notes=[
            f"Contact widths are held at {FRONT_WIDTH_M * 1000:.1f} and "
            f"{REAR_WIDTH_M * 1000:.1f} mm (rules need 13 and 17).",
            "Start values match Garuda's CAD wheels in nylon, about 8 g for four. Weigh yours.",
            "Mass saved below the 50 g minimum gives nothing, because officials add ballast.",
            "Stiffness, roundness and bearing fit are not checked.",
        ],
    )


def launch_stability(values: Values) -> Report:
    car = car_of(values)
    thrust = nominal.CAR.thrust
    if thrust is None:
        raise ValueError("no thrust curve")
    front = num(values, "front_axle_mm") / 1000
    rear = num(values, "rear_axle_mm") / 1000
    x_com, h_com = num(values, "com_x_mm") / 1000, num(values, "com_height_mm") / 1000
    h_thrust = num(values, "thrust_height_mm") / 1000
    base = rear - front
    if not front < x_com < rear or base <= 0:
        raise ValueError("the centre of mass must sit between the axles")
    mass = car.mass_kg
    weight = mass * G0
    time = np.arange(0.0, thrust.burn_end_s, 1e-4)
    force = np.array([thrust(float(s)) for s in time])
    n_front = (weight * (rear - x_com) + force * (h_thrust - h_com)) / base
    n_rear = weight - n_front

    # Pitch about the axle that stays down until the overhanging nose or tail meets the track.
    clearance = num(values, "clearance_mm") / 1000
    nose_over, tail_over = front, num(values, "length_mm") / 1000 - rear
    # `dips` is the overhang that drops: the tail when the nose rises, and the reverse.
    lifts: dict[str, float] = {}
    airborne: dict[str, float] = {}
    for name, load, arm, dips in (
        ("nose", n_front, rear - x_com, tail_over),
        ("tail", n_rear, x_com - front, nose_over),
    ):
        inertia = mass * ((num(values, "length_mm") / 1000) ** 2 / 12 + arm**2 + h_com**2)
        stop = math.atan2(clearance, max(dips, 1e-3))
        angle = rate = peak = 0.0
        for value in load:
            rate += -float(value) * base / inertia * 1e-4
            angle += rate * 1e-4
            if angle <= 0 or angle >= stop:
                angle, rate = min(max(angle, 0.0), stop), 0.0
            peak = max(peak, angle)
        lifts[name] = math.degrees(peak)
        airborne[name] = float(np.count_nonzero(load < 0) * 0.1)  # ms

    # Off-centre or angled thrust turns the car; the two tether guides push back and rub.
    yaw = math.radians(num(values, "thrust_angle_deg"))
    guide_front = num(values, "guide_front_mm") / 1000
    guide_rear = num(values, "guide_rear_mm") / 1000
    if guide_rear <= guide_front:
        raise ValueError("the rear tether guide must be behind the front one")
    nozzle = num(values, "nozzle_x_mm") / 1000
    moment = num(values, "thrust_offset_mm") / 1000 + math.sin(yaw) * (nozzle - x_com)
    side = math.sin(yaw)
    r_rear = (-moment + side * (guide_front - x_com)) / (guide_rear - guide_front)
    r_front = -side - r_rear
    rub = num(values, "guide_friction") * (abs(r_front) + abs(r_rear))
    clean, dirty = one_time(car), one_time(car, 1 - min(rub, 0.9))
    proof = "Rigid car on a flat track with the assumed thrust curve. Estimated."
    wheel_up = airborne["nose"] > 0 or airborne["tail"] > 0
    return core.report(
        "predicted",
        stats=[
            stat(
                "Front wheels off the track",
                fmt(airborne["nose"], 0),
                "ms",
                proof,
                "risk" if wheel_up else "ok",
            ),
            stat("Rear wheels off the track", fmt(airborne["tail"], 0), "ms", proof),
            stat("Nose-up angle", fmt(lifts["nose"], 2), "deg", proof),
            stat("Nose-dive angle", fmt(lifts["tail"], 2), "deg", proof),
            stat("Side force on guides", fmt(100 * (abs(r_front) + abs(r_rear)), 1), "% thrust"),
            stat("Time lost to tether rub", fmt((dirty - clean) * 1000, 2), "ms", proof),
        ],
        charts=[
            core.chart(
                "Wheel load while thrusting (below zero means the wheels lift)",
                "Time s",
                "N",
                core.series("front axle", time[::20].tolist(), n_front[::20].tolist()),
                core.series("rear axle", time[::20].tolist(), n_rear[::20].tolist()),
            )
        ],
        notes=[
            "An angle stops growing when the overhang touches the track (ground clearance).",
            f"To keep both axles down, thrust height should be within "
            f"{1000 * weight * min(rear - x_com, x_com - front) / max(force.max(), 1e-9):.1f} mm "
            "of the centre of mass height.",
        ],
    )


PISIM = REPO_ROOT / "benchmarks" / "pisim"
PISIM_CARTRIDGE_KG, PISIM_GAS_KG, PISIM_RHO, PISIM_TRACK_M = 0.029589, 0.008039, 1.22, 20.0


def _table_rows(name: str) -> list[dict[str, str]]:
    with (PISIM / name).open(newline="") as handle:
        return list(csv.DictReader(handle))


@lru_cache(maxsize=1)
def pisim_benchmark() -> dict[str, dict[str, float]]:
    """Leave one car out: fit our thrust scale on six PiSim cars, predict the seventh."""
    thrust = nominal.CAR.thrust
    if thrust is None:
        raise ValueError("no thrust curve")
    times: dict[str, list[float]] = {}
    for row in _table_rows("runs.csv"):
        times.setdefault(row["car"], []).append(float(row["time_ms"]) / 1000)
    # The paper's reference: drop the fastest and slowest run of each car.
    measured = {car: float(np.mean(sorted(v)[1:-1])) for car, v in times.items()}
    inputs = {r["car"]: r for r in _table_rows("cars.csv")}

    def ours(car: str, scale: float) -> float:
        row = inputs[car]
        radius = float(row["wheel_diameter_mm"]) / 2000
        inertia = float(row["wheel_inertia_g_cm2_per_wheel"]) * 1e-7
        out = race_times(
            thrust,
            np.full(1, scale),
            np.full(1, float(row["mass_without_cartridge_g"]) / 1000 + PISIM_CARTRIDGE_KG),
            np.full(1, 2 * float(row["cfd_drag_at_20_m_s_N"]) / (PISIM_RHO * 20**2)),
            np.full(1, float(row["incline_percent"]) / 100),
            PISIM_RHO,
            PISIM_TRACK_M,
            dt_s=1e-3,
            rotating_kg=4 * inertia / radius**2,
            gas_kg=PISIM_GAS_KG,
        )
        return float(out[0])

    out: dict[str, dict[str, float]] = {}
    for car in measured:
        others = [c for c in measured if c != car]

        def error(scale: float, others: list[str] = others) -> float:
            total = sum((np.nan_to_num(ours(c, scale), nan=9.0) - measured[c]) ** 2 for c in others)
            return float(total)

        scale = float(minimize_scalar(error, bounds=(0.3, 4.0), method="bounded").x)
        out[car] = {
            "measured": measured[car],
            "ours": ours(car, scale),
            "guess": float(np.mean([measured[c] for c in others])),
            "scale": scale,
        }
    for row in _table_rows("pred.csv"):
        out[row["car"]]["pisim"] = float(row["prediction_s"])
    return out


def benchmark(_: Values) -> Report:
    result = pisim_benchmark()
    measured = np.array([r["measured"] for r in result.values()])

    def score(key: str) -> tuple[float, int]:
        predicted = np.array([r[key] for r in result.values()])
        pairs = sum(
            (predicted[i] - predicted[j]) * (measured[i] - measured[j]) > 0
            for i, j in combinations(range(len(measured)), 2)
        )
        return float(np.mean(np.abs(predicted - measured)) * 1000), int(pairs)

    total = math.comb(len(measured), 2)
    proof = "PiSim public data (Ermis Tatsis, Zenodo 24063810, CC BY 4.0). Measured times."
    rows = [
        ["Our race model, thrust scale fitted on the other six", *score("ours")],
        ["PiSim (its own published predictions)", *score("pisim")],
        # A guess from the other cars' average cannot say which car is faster.
        ["Guess the average of the other six", score("guess")[0], "—"],
    ]
    return core.report(
        "predicted",
        stats=[
            stat("Our mean error", fmt(score("ours")[0], 1), "ms", proof),
            stat("PiSim mean error", fmt(score("pisim")[0], 1), "ms", proof),
            stat("Pairs ranked right", f"{score('ours')[1]} of {total}", proof=proof),
        ],
        tables=[
            table(
                "Who predicts best",
                ["Method", "Mean error ms", f"Pairs right of {total}"],
                [[str(n), f"{e:.1f}", str(p)] for n, e, p in rows],
            ),
            table(
                "Car by car",
                ["Car", "Measured s", "Ours s", "PiSim s"],
                [
                    [car, fmt(r["measured"]), fmt(r["ours"]), fmt(r["pisim"])]
                    for car, r in sorted(result.items())
                ],
            ),
        ],
        notes=[
            "The test is not equal: PiSim predicts thrust from CO2 physics with nothing fitted to "
            "these times; we borrow an assumed thrust curve and fit its size on six of the cars.",
            "The data holds no thrust curve. Ours is the estimate used across the app.",
            "Averaging the other six cars is the bar any simulator has to beat.",
        ],
    )


RUNS_CSV = Field(
    "runs",
    "Run times",
    "csv",
    columns=("car$", "time_s"),
    help="car,time_s with car A or B, one run per line",
)

TOOLS = (
    Tool(
        "points",
        "Race strategy",
        "Season points",
        "Expected racing points for one car, with manual or automatic launch.",
        points_engine,
        (
            Field("season", "Season rules", "select", SEASONS[0], options=SEASONS),
            Field("launch", "Launch", "select", "manual", options=LAUNCHES),
            *CAR_FIELDS,
            *REACTION_FIELDS,
            RIVALS,
        ),
    ),
    Tool(
        "advisor",
        "Race strategy",
        "Car A or B",
        "Which car to nominate each knockout round, and what the driver should work on.",
        car_advisor,
        (
            RUNS_CSV,
            Field("a_s", "Car A mean (if under 3 runs)", default=1.07, unit="s", min=0.5, max=5),
            Field("a_sd_ms", "Car A spread", default=25, unit="ms", min=1, max=500),
            Field("b_s", "Car B mean (if under 3 runs)", default=1.005, unit="s", min=0.5, max=5),
            Field("b_sd_ms", "Car B spread", default=15, unit="ms", min=1, max=500),
            Field(
                "reactions",
                "Reaction attempts",
                "csv",
                columns=("reaction_ms",),
                help="reaction_ms, one attempt per line",
            ),
            *REACTION_FIELDS,
            RIVALS,
        ),
    ),
    Tool(
        "faster",
        "Race strategy",
        "Is it really faster?",
        "The chance that a timing gain is real, and how many more runs would prove it.",
        faster,
        (
            RUNS_CSV,
            Field("gain_ms", "Gap seen (no runs pasted)", default=10, unit="ms", min=0, max=500),
            Field("spread_ms", "Spread per run", default=35, unit="ms", min=1, max=500),
            Field("runs_each", "Runs per car", default=8, min=3, max=1000),
        ),
    ),
    Tool(
        "wheels",
        "Car physics",
        "Wheel optimiser",
        "The wheel that gains the most time and still passes a strength check.",
        wheels,
        (
            Field("material", "Material", "select", "PA12 nylon", options=tuple(MATERIALS)),
            Field("load_n", "Design load per wheel", default=5, unit="N", min=0.5, max=100),
            Field("safety", "Safety factor", default=3, min=1, max=10),
            Field(
                "min_wall_mm", "Thinnest wall we can make", default=0.5, unit="mm", min=0.2, max=3
            ),
            Field("bore_mm", "Bore", default=4, unit="mm", min=1, max=10),
            Field("hub_mm", "Hub", default=8, unit="mm", min=2, max=20),
            Field(
                "now_diameter_mm", "Wheel now: diameter", default=28.3, unit="mm", min=28, max=32
            ),
            Field("now_rim_mm", "Wheel now: rim", default=1.0, unit="mm", min=0.2, max=6),
            Field("now_web_mm", "Wheel now: web", default=0.9, unit="mm", min=0.2, max=17),
            *CAR_FIELDS,
        ),
    ),
    Tool(
        "launch",
        "Car physics",
        "Launch stability",
        "Nose lift or dive, off-centre thrust and tether guide rub.",
        launch_stability,
        (
            *CAR_FIELDS,
            Field("front_axle_mm", "Front axle from nose", default=48, unit="mm", min=0, max=300),
            Field("rear_axle_mm", "Rear axle from nose", default=169, unit="mm", min=0, max=300),
            Field("com_x_mm", "Centre of mass from nose", default=115, unit="mm", min=0, max=300),
            Field("com_height_mm", "Centre of mass height", default=26, unit="mm", min=5, max=60),
            Field("thrust_height_mm", "Thrust height", default=33, unit="mm", min=5, max=60),
            Field("thrust_offset_mm", "Thrust off centre", default=0.3, unit="mm", min=-5, max=5),
            Field("thrust_angle_deg", "Thrust angle", default=0.5, unit="deg", min=-5, max=5),
            Field(
                "nozzle_x_mm", "Cartridge nozzle from nose", default=200, unit="mm", min=0, max=300
            ),
            Field("guide_front_mm", "Front tether guide", default=40, unit="mm", min=0, max=300),
            Field("guide_rear_mm", "Rear tether guide", default=190, unit="mm", min=0, max=300),
            Field("guide_friction", "Guide friction", default=0.2, min=0, max=1),
            Field("length_mm", "Car length", default=204, unit="mm", min=100, max=300),
            Field("clearance_mm", "Ground clearance", default=3, unit="mm", min=0.5, max=20),
        ),
    ),
    Tool(
        "pisim",
        "Car physics",
        "PiSim benchmark",
        "Our race model against 7 real cars and 55 real runs published by another team.",
        benchmark,
    ),
)
