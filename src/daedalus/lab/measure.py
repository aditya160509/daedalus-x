"""Tools that wait for the team's own measurements: items 145, 146, 138, 139, 148, 147, 140, 155,
156 and 157. With no rows pasted each one says so and shows nothing else."""

from __future__ import annotations

import math

import numpy as np
from scipy.stats import beta, t

from daedalus import nominal, pointsplan, rivals
from daedalus.dynamics import G0
from daedalus.lab import core
from daedalus.lab.core import Field, Report, Row, Tool, Values, fmt, num, stat, table
from daedalus.lab.race import (
    CAR_FIELDS,
    REACTION_FIELDS,
    RIVALS,
    car_of,
    one_time,
    reaction_samples,
)
from daedalus.outcome import FloatArray, choose_cars, expected_racing_outcome

NONE_YET = "No measurements yet. "


def _fit(design: FloatArray, y: FloatArray) -> tuple[FloatArray, FloatArray, float]:
    """Least squares with 95% half-widths and the residual spread."""
    coef = np.linalg.lstsq(design, y, rcond=None)[0]
    free = len(y) - design.shape[1]
    if free < 1:
        raise ValueError(f"need at least {design.shape[1] + 1} rows")
    if np.linalg.matrix_rank(design) < design.shape[1]:
        raise ValueError("an input never changes between rows, so its effect cannot be found")
    sd = math.sqrt(float(((y - design @ coef) ** 2).sum()) / free)
    spread = np.sqrt(np.diag(np.linalg.inv(design.T @ design))) * sd
    return coef, spread * float(t.ppf(0.975, free)), sd


# 145 Launch camera
def _slope(time: FloatArray, value: FloatArray, window: int = 7) -> FloatArray:
    """Rate of change from a local quadratic fit, which tolerates clicking noise."""
    half = min(window, len(time)) // 2
    out = np.empty_like(value)
    for i in range(len(time)):
        lo = max(0, min(i - half, len(time) - 2 * half - 1))
        span = slice(lo, lo + 2 * half + 1)
        coef = np.polyfit(time[span] - time[i], value[span], min(2, 2 * half))
        out[i] = coef[-2]
    return out


def camera(values: Values) -> Report:
    data = core.rows(values, "track")
    if not data:
        return core.empty(
            NONE_YET + "Film a launch side-on in slow motion, then mark the nose and the tail in "
            "the video tracker above, or paste points exported from Tracker."
        )
    if len(data) < 5:
        raise ValueError("mark at least 5 frames")
    stretch = num(values, "playback_fps") / num(values, "capture_fps")
    time = np.array(core.column(data, "t_s")) * stretch
    if np.any(np.diff(time) <= 0):
        raise ValueError("t_s must increase from row to row")
    nose_x, nose_y = (np.array(core.column(data, f"nose_{a}_mm")) / 1000 for a in "xy")
    rear_x, rear_y = (np.array(core.column(data, f"rear_{a}_mm")) / 1000 for a in "xy")
    speed = np.abs(_slope(time, nose_x))
    # Positive when the nose sits lower than it did in the first frame.
    angle = np.degrees(np.arctan2(rear_y - nose_y, np.abs(rear_x - nose_x)))
    dive = angle - angle[0]
    proof = f"From {len(data)} marked frames; scale and marking error set the accuracy."
    return core.report(
        "measured",
        stats=[
            stat("Peak speed", fmt(float(speed.max()), 2), "m/s", proof),
            stat("Largest nose dive", fmt(float(dive.max()), 2), "deg", proof),
            stat("Largest nose lift", fmt(float(-dive.min()), 2), "deg", proof),
        ],
        charts=[
            core.chart(
                "Speed", "Time s", "m/s", core.series("speed", time.tolist(), speed.tolist())
            ),
            core.chart(
                "Nose dive angle",
                "Time s",
                "deg",
                core.series("angle", time.tolist(), dive.tolist()),
            ),
        ],
    )


# 146 Cartridge lab
def cartridges(values: Values) -> Report:
    data = core.rows(values, "shots")
    curve = core.rows(values, "curve")
    if not data and not curve:
        return core.empty(
            NONE_YET + "Weigh each cartridge full and empty, note its temperature, and fire it on "
            "a thrust rig."
        )
    stats: list[core.Stat] = []
    tables: list[core.Table] = []
    charts: list[core.Chart] = []
    if curve:
        time = np.array(core.column(curve, "t_s"))
        force = np.array(core.column(curve, "force_n"))
        if len(curve) < 3 or np.any(np.diff(time) <= 0):
            raise ValueError("the thrust curve needs 3 or more rows with increasing time")
        impulse = float(np.trapezoid(force, time))
        stats += [
            stat("Impulse of this curve", fmt(impulse, 3), "N s", "Area under the logged thrust."),
            stat("Peak thrust", fmt(float(force.max()), 2), "N"),
        ]
        charts.append(
            core.chart(
                "Logged thrust", "Time s", "N", core.series("thrust", time.tolist(), force.tolist())
            )
        )
    if data:
        gas = np.array([float(r["full_g"]) - float(r["empty_g"]) for r in data])
        temp = np.array(core.column(data, "temp_c"))
        impulse_each = np.array(core.column(data, "impulse_ns"))
        if np.any(gas <= 0):
            raise ValueError("every cartridge must weigh more full than empty")
        design = np.column_stack([np.ones_like(gas), gas - gas.mean(), temp - 20])
        coef, half, sd = _fit(design, impulse_each)
        car = nominal.CAR
        base = one_time(car)
        warmer = one_time(car, 1 + float(coef[2]) / float(impulse_each.mean()))
        proof = f"Straight-line fit to {len(data)} fired cartridges; 95% range shown."
        stats += [
            stat("Impulse per extra gram of CO2", f"{coef[1]:.3f} ± {half[1]:.3f}", "N s", proof),
            stat("Impulse per °C", f"{coef[2]:.4f} ± {half[2]:.4f}", "N s", proof),
            stat(
                "Race time per °C warmer",
                fmt((warmer - base) * 1000, 2),
                "ms",
                "Race model with the assumed curve shape, scaled by the measured effect.",
            ),
            stat("Scatter left over", fmt(sd, 4), "N s"),
        ]
        charts.append(
            core.chart(
                "Impulse against CO2 mass",
                "CO2 g",
                "N s",
                core.series("cartridges", gas.tolist(), impulse_each.tolist(), "scatter"),
            )
        )
        tables.append(
            table(
                "Cartridges",
                ["Id", "CO2 g", "Temp °C", "Impulse N s"],
                [
                    [str(r["id"]), f"{g:.2f}", f"{c:.1f}", f"{i:.3f}"]
                    for r, g, c, i in zip(data, gas, temp, impulse_each, strict=True)
                ],
            )
        )
    return core.report("measured", stats=stats, tables=tables, charts=charts)


# 138 Wheel spin-down
def spindown(values: Values) -> Report:
    data = core.rows(values, "turns")
    if not data:
        return core.empty(
            NONE_YET + "Put a mark on a wheel, spin it, film in slow motion and note the time of "
            "every full turn."
        )
    inertia = num(values, "inertia_g_cm2") * 1e-7
    radius = num(values, "diameter_mm") / 2000
    weight = num(values, "mass_g") / 1000 * G0
    per_wheel = []
    charts = []
    for wheel, times in core.groups(data, "wheel", "time_s").items():
        stamp = np.array(times)
        period = np.diff(stamp)
        if len(period) < 4 or np.any(period <= 0):
            raise ValueError(f"wheel {wheel}: give 5 or more increasing turn times")
        omega = 2 * np.pi / period
        middle = stamp[:-1] + period / 2
        decel = -np.diff(omega) / np.diff(middle)
        speed = (omega[1:] + omega[:-1]) / 2
        design = np.column_stack([np.ones_like(speed), speed])
        coef = np.linalg.lstsq(design, decel, rcond=None)[0]
        if coef[0] < 0 or coef[1] < 0:
            # A negative part is click noise; keep the physical one-term fit.
            coef = np.array([float(decel.mean()), 0.0])
        per_wheel.append((wheel, float(coef[0]), float(coef[1])))
        charts.append(core.series(wheel, speed.tolist(), decel.tolist(), "scatter"))
    constant = float(np.mean([w[1] for w in per_wheel]))
    viscous = float(np.mean([w[2] for w in per_wheel]))

    def coefficient(speed_m_s: float) -> float:
        return 4 * inertia * (constant + viscous * speed_m_s / radius) / radius / weight

    proof = "Spin-down with no load on the bearing; inertia is the value you entered."
    return core.report(
        "measured",
        stats=[
            stat("Bearing drag coefficient at rest", fmt(coefficient(0), 5), proof=proof),
            stat("At 15 m/s", fmt(coefficient(15), 5), proof=proof),
            stat("Drag force at 15 m/s", fmt(coefficient(15) * weight * 1000, 2), "mN", proof),
        ],
        tables=[
            table(
                "Wheels",
                ["Wheel", "Constant rad/s²", "Per rad/s"],
                [[w, f"{c:.2f}", f"{v:.4f}"] for w, c, v in per_wheel],
            )
        ],
        charts=[core.chart("Slowing against spin speed", "rad/s", "rad/s²", *charts)],
        notes=[
            "A free spin also includes air drag on the wheel and leaves out the load of the car, "
            "so use it to compare bearings and wheels, not as the full rolling resistance.",
        ],
    )


def _two_cars(data: list[Row]) -> np.ndarray:
    cars = [str(r["car"]) for r in data]
    if set(cars) != {"A", "B"}:
        raise ValueError("give runs for both car A and car B")
    return np.array([c == "B" for c in cars], dtype=float)


# 139 Lucky canister
def canister(values: Values) -> Report:
    data = core.rows(values, "runs")
    if not data:
        return core.empty(NONE_YET + "For every run note the car, the time and the cartridge mass.")
    is_b = _two_cars(data)
    time = np.array(core.column(data, "time_s"))
    gas = np.array(
        [
            float(r["full_g"]) - (0.0 if math.isnan(float(r["empty_g"])) else float(r["empty_g"]))
            for r in data
        ]
    )
    design = np.column_stack([np.ones_like(time), is_b, gas - gas.mean()])
    coef, half, _ = _fit(design, time)
    raw = float(time[is_b == 1].mean() - time[is_b == 0].mean())
    adjusted, width = float(coef[1]), float(half[1])
    real = abs(adjusted) > width
    proof = "Car and cartridge mass fitted together; 95% range."
    return core.report(
        "measured",
        stats=[
            stat("Car B minus car A, as timed", fmt(raw * 1000, 1), "ms"),
            stat(
                "With equal cartridges",
                f"{adjusted * 1000:.1f} ± {width * 1000:.1f}",
                "ms",
                proof,
                "ok" if real else "risk",
            ),
            stat("Effect of 0.1 g more", fmt(float(coef[2]) * 100, 1), "ms", proof),
            stat("Verdict", "real gap" if real else "not proven"),
        ],
        charts=[
            core.chart(
                "Time against cartridge mass",
                "g",
                "s",
                core.series("car A", gas[is_b == 0].tolist(), time[is_b == 0].tolist(), "scatter"),
                core.series("car B", gas[is_b == 1].tolist(), time[is_b == 1].tolist(), "scatter"),
            )
        ],
        notes=["Give the empty mass too when you can: full mass alone includes shell differences."],
    )


# 148 As-built twins
TWIN_FIELDS = (
    ("mass_g", "Mass g", nominal.RACE.mass_kg * 1000),
    ("rotating_g", "Rotating g", nominal.RACE.rotating_mass_kg * 1000),
    ("crr", "Rolling", nominal.RACE.crr),
    ("cda_cm2", "Drag area cm²", nominal.RACE.cda_m2 * 1e4),
)


def twins(values: Values) -> Report:
    data = core.rows(values, "parts")
    if not data:
        return core.empty(
            NONE_YET + "Weigh each built car and, where you can, measure wheel inertia, rolling "
            "resistance and drag."
        )
    table_rows: list[list[str]] = []
    stats: list[core.Stat] = []
    for car in sorted({str(r["car"]) for r in data}):
        cells = [car]
        setup: dict[str, float] = {}
        for name, _, fallback in TWIN_FIELDS:
            seen = [
                float(r[name]) for r in data if r["car"] == car and not math.isnan(float(r[name]))
            ]
            setup[name] = float(np.mean(seen)) if seen else fallback
            cells.append(f"{setup[name]:.4g} ({'measured' if seen else 'estimate'})")
        score = pointsplan.score_setup(
            pointsplan.Setup(
                mass_kg=setup["mass_g"] / 1000,
                rotating_mass_kg=setup["rotating_g"] / 1000,
                crr=setup["crr"],
                cda_m2=setup["cda_cm2"] / 1e4,
            )
        )
        table_rows.append([*cells, fmt(score.time_s, 4), fmt(score.expected_points, 1)])
        stats.append(
            stat(
                f"Car {car} predicted time",
                fmt(score.time_s, 4),
                "s",
                "Race model with this car's own measurements; blanks use the team estimate.",
            )
        )
    return core.report(
        "predicted",
        stats=stats,
        tables=[
            table(
                "As-built cars",
                ["Car", *(label for _, label, _ in TWIN_FIELDS), "Time s", "Points"],
                table_rows,
            )
        ],
        notes=["Thrust is the same assumed curve for both cars."],
    )


# 147 Correlation wall
SOURCES = ("cfd_n", "tunnel_n", "track_n")


def correlation(values: Values) -> Report:
    data = core.rows(values, "drag")
    if not data:
        return core.empty(
            NONE_YET + "Enter drag force at the same speeds from CFD, the wind tunnel and the "
            "track. Leave a cell blank when you do not have it."
        )
    speed = np.array(core.column(data, "speed_m_s"))
    force = np.array([[float(r[s]) for s in SOURCES] for r in data])
    gaps: dict[str, list[float]] = {}
    for row in force:
        for i, j in ((0, 1), (0, 2), (1, 2)):
            if np.isfinite(row[i]) and np.isfinite(row[j]) and row[i] + row[j] > 0:
                key = f"{SOURCES[i][:-2]} and {SOURCES[j][:-2]}"
                gaps.setdefault(key, []).append(200 * abs(row[i] - row[j]) / (row[i] + row[j]))
    if not gaps:
        raise ValueError("at least one speed needs two sources")
    mean = float(np.mean([g for v in gaps.values() for g in v]))
    score = max(0.0, 100 - mean)
    order = np.argsort(speed)
    return core.report(
        "measured",
        stats=[
            stat(
                "Trust score",
                fmt(score, 0),
                "of 100",
                "100 minus the average percentage gap between sources at matching speeds.",
                "ok" if score >= 90 else "risk",
            ),
            stat("Average gap", fmt(mean, 1), "%"),
        ],
        tables=[
            table(
                "Gap by pair",
                ["Pair", "Average gap %", "Speeds compared"],
                [[k, f"{np.mean(v):.1f}", str(len(v))] for k, v in gaps.items()],
            )
        ],
        charts=[
            core.chart(
                "Drag against speed",
                "m/s",
                "N",
                *(
                    core.series(name[:-2], speed[order].tolist(), force[order, i].tolist())
                    for i, name in enumerate(SOURCES)
                ),
            )
        ],
        notes=["The CFD value is only as good as its acceptance state: use accepted runs."],
    )


# 140 Simulator error
def simulator_error(values: Values) -> Report:
    data = core.rows(values, "pairs")
    if not data:
        return core.empty(NONE_YET + "Seal a prediction before each run, then enter both times.")
    if len(data) < 3:
        raise ValueError("at least 3 runs are needed")
    predicted = np.array(core.column(data, "predicted_s"))
    error = np.array(core.column(data, "measured_s")) - predicted
    n = len(error)
    bias, sd = float(error.mean()), float(error.std(ddof=1))
    half = float(t.ppf(0.975, n - 1)) * sd * math.sqrt(1 + 1 / n)
    # Each run is corrected with the bias of the other runs, so the test is not on itself.
    others = (error.sum() - error) / (n - 1)
    raw, fixed = float(np.abs(error).mean()), float(np.abs(error - others).mean())
    new = num(values, "new_prediction_s")
    return core.report(
        "measured",
        stats=[
            stat(
                "Simulator reads wrong by",
                f"{bias * 1000:+.1f}",
                "ms",
                f"Mean of measured minus predicted over {n} runs.",
            ),
            stat(
                "Corrected prediction",
                f"{new + bias:.3f} ± {half:.3f}",
                "s",
                "95% range for one new run.",
            ),
            stat("Error before", fmt(raw * 1000, 1), "ms"),
            stat(
                "Error after correction",
                fmt(fixed * 1000, 1),
                "ms",
                "Leave-one-out: each run corrected using only the others.",
                "ok" if fixed < raw else "risk",
            ),
        ],
        charts=[
            core.chart(
                "Error by run",
                "Run",
                "ms",
                core.series(
                    "measured minus predicted",
                    list(range(1, n + 1)),
                    (error * 1000).tolist(),
                    "scatter",
                ),
            )
        ],
        notes=[] if fixed < raw else ["The correction does not help yet: do not use it."],
    )


def _outcome(times: FloatArray, reaction: FloatArray, rivals_n: int, dnf: float) -> float:
    return expected_racing_outcome(
        car_time_s=times,
        total_time_s=times + reaction,
        field_model=rivals.sample_field(rivals_n, 0),
        dnf_probability=dnf,
    ).expected_total_points


def _car_times(values: Values, n: int = 4000) -> FloatArray:
    car = car_of(values)
    noise = pointsplan.run_noise(n, np.random.default_rng(0))
    times = pointsplan.car_times(car, np.full(n, car.cda(0.0)), noise)
    return np.asarray(np.where(np.isfinite(times), times, np.inf))


# 155 Driver picker
def drivers(values: Values) -> Report:
    data = core.rows(values, "attempts")
    if not data:
        return core.empty(NONE_YET + "Record every driver's reaction attempts, false starts too.")
    times = _car_times(values)
    found = []
    for name in sorted({str(r["driver"]) for r in data}):
        ms = [float(r["reaction_ms"]) for r in data if r["driver"] == name]
        valid = [v for v in ms if v >= 100]
        if len(valid) < 3:
            raise ValueError(f"driver {name} needs 3 or more valid reactions")
        false = len(ms) - len(valid)
        rate = (false + 0.5) / (len(ms) + 1)
        mean, sd = float(np.mean(valid)), float(np.std(valid, ddof=1))
        points = _outcome(
            times, reaction_samples(mean, sd, len(times)), int(num(values, "rivals")), rate
        )
        found.append((points, name, mean, sd, false, len(ms)))
    found.sort(reverse=True)
    close = len(found) > 1 and found[0][0] - found[1][0] < 1
    return core.report(
        "predicted",
        stats=[
            stat(
                "Pick",
                found[0][1],
                proof="Most expected points with their own reactions and false starts.",
            ),
            stat("Expected points", fmt(found[0][0], 1), "pts"),
        ],
        tables=[
            table(
                "Drivers",
                ["Driver", "Mean ms", "Spread ms", "False starts", "Points"],
                [
                    [name, f"{mean:.0f}", f"{sd:.0f}", f"{false} of {n}", f"{points:.1f}"]
                    for points, name, mean, sd, false, n in found
                ],
            )
        ],
        notes=[
            "Assumes a false start loses that knockout race.",
            *(
                ["The top two are under 1 point apart: choose on calm, not on this."]
                if close
                else []
            ),
        ],
    )


# 156 Finish every race
def finishing(values: Values) -> Report:
    data = core.rows(values, "runs")
    if not data:
        return core.empty(NONE_YET + "Log every practice run: 1 if it finished, 0 if not, and why.")
    flags = core.column(data, "finished")
    if set(flags) - {0.0, 1.0}:
        raise ValueError("finished must be 1 or 0")
    n, failed = len(flags), int(flags.count(0.0))
    rate = (failed + 0.5) / (n + 1)
    low, high = beta.ppf([0.05, 0.95], failed + 0.5, n - failed + 0.5)
    times = _car_times(values)
    reaction = reaction_samples(
        num(values, "reaction_ms"), num(values, "reaction_sd_ms"), len(times)
    )
    count = int(num(values, "rivals"))
    risky = times.copy()
    risky[: round(rate * len(times))] = np.inf
    np.random.default_rng(0).shuffle(risky)
    perfect, real = _outcome(times, reaction, count, 0.0), _outcome(risky, reaction, count, rate)
    causes: dict[str, int] = {}
    for r in data:
        if r["finished"] == 0.0:
            cause = str(r["cause"]) or "not written down"
            causes[cause] = causes.get(cause, 0) + 1
    return core.report(
        "predicted",
        stats=[
            stat(
                "Chance of not finishing",
                fmt(100 * rate, 1),
                "%",
                f"{failed} of {n} runs; 90% range {100 * low:.0f} to {100 * high:.0f}%.",
            ),
            stat(
                "Points this risk costs",
                fmt(perfect - real, 1),
                "pts",
                "Against a car that always finishes.",
            ),
        ],
        tables=[
            table(
                "Why runs failed",
                ["Cause", "Runs"],
                [[k, str(v)] for k, v in sorted(causes.items(), key=lambda i: -i[1])],
            )
        ]
        if causes
        else [],
    )


# 157 Live race wall
def wall(values: Values) -> Report:
    data = core.rows(values, "runs")
    if not data:
        return core.empty(NONE_YET + "Add one line after every run at the track.")
    by_car: dict[str, list[float]] = core.groups(data, "car", "time_s")
    if set(by_car) - {"A", "B"}:
        raise ValueError("car must be A or B")
    last = data[-1]
    stats = [stat("Runs so far", str(len(data)))]
    before = by_car[str(last["car"])][:-1]
    if before:
        delta = (float(last["time_s"]) - float(np.mean(before))) * 1000
        stats.append(
            stat(
                f"Last run, car {last['car']}",
                f"{delta:+.0f}",
                "ms against its average",
                tone="risk" if delta > 50 else "",
            )
        )
    notes = []
    if len(by_car) == 2 and min(len(v) for v in by_car.values()) >= 2:
        rng = np.random.default_rng(0)
        pooled = max(float(np.mean([np.std(v, ddof=1) for v in by_car.values()])), 0.005)
        react = reaction_samples(num(values, "reaction_ms"), num(values, "reaction_sd_ms"), 4000)
        a, b = (rng.normal(np.mean(by_car[c]), pooled, 4000) + react for c in "AB")
        field = rivals.sample_field(int(num(values, "rivals")), 0)
        pick = choose_cars(np.maximum(a, 0.1), np.maximum(b, 0.1), field.round_opponents_s)
        gap = float(np.mean(by_car["A"]) - np.mean(by_car["B"]))
        se = pooled * math.sqrt(1 / len(by_car["A"]) + 1 / len(by_car["B"]))
        sure = float(t.cdf(abs(gap) / se, len(data) - 2))
        stats += [
            stat("Race next", f"car {pick.choices[0]}", proof="Best odds in knockout round 1."),
            stat(
                f"Chance car {'B' if gap > 0 else 'A'} is faster",
                fmt(100 * sure, 0),
                "%",
                tone="ok" if sure >= 0.9 else "risk",
            ),
        ]
    else:
        notes.append("Advice on the car starts after 2 runs of each.")
    reactions = [float(r["reaction_ms"]) for r in data if not math.isnan(float(r["reaction_ms"]))]
    if len(reactions) >= 3:
        stats.append(
            stat(
                "Reaction, last 3",
                fmt(float(np.mean(reactions[-3:])), 0),
                "ms",
                f"All day: {np.mean(reactions):.0f} ms.",
            )
        )
    return core.report(
        "measured",
        stats=stats,
        charts=[
            core.chart(
                "Times today",
                "Run",
                "s",
                *(
                    core.series(
                        f"car {car}",
                        [i for i, r in enumerate(data, 1) if r["car"] == car],
                        times,
                        "scatter",
                    )
                    for car, times in sorted(by_car.items())
                ),
            )
        ],
        notes=notes,
    )


def _csv(name: str, label: str, *columns: str) -> Field:
    return Field(name, label, "csv", columns=columns)


GROUP_BENCH = "Bench tests"
GROUP_TRACK = "Track day"

TOOLS = (
    Tool(
        "camera",
        GROUP_BENCH,
        "Launch camera",
        "Speed and nose dive from slow-motion video.",
        camera,
        (
            Field("capture_fps", "Camera frames per second", default=240, min=1, max=10000),
            Field(
                "playback_fps",
                "Video plays at (set equal if times are real)",
                default=240,
                min=1,
                max=10000,
            ),
            _csv(
                "track", "Marked points", "t_s", "nose_x_mm", "nose_y_mm", "rear_x_mm", "rear_y_mm"
            ),
        ),
    ),
    Tool(
        "cartridges",
        GROUP_BENCH,
        "Cartridge lab",
        "Thrust against CO2 mass and temperature.",
        cartridges,
        (
            _csv("shots", "Fired cartridges", "id$", "full_g", "empty_g", "temp_c", "impulse_ns"),
            _csv("curve", "One logged thrust curve", "t_s", "force_n"),
        ),
    ),
    Tool(
        "spindown",
        GROUP_BENCH,
        "Wheel spin-down",
        "Bearing friction from the turns of a wheel.",
        spindown,
        (
            _csv("turns", "Turn times", "wheel$", "time_s"),
            Field("inertia_g_cm2", "Wheel inertia", default=2.8, unit="g cm²", min=0.1, max=100),
            Field("diameter_mm", "Wheel diameter", default=28.3, unit="mm", min=20, max=40),
            Field("mass_g", "Car mass", default=55, unit="g", min=20, max=300),
        ),
    ),
    Tool(
        "twins",
        GROUP_BENCH,
        "As-built cars",
        "Car A and car B from their own measurements.",
        twins,
        (_csv("parts", "Measurements", "car$", "mass_g?", "rotating_g?", "crr?", "cda_cm2?"),),
    ),
    Tool(
        "correlation",
        GROUP_BENCH,
        "Correlation wall",
        "CFD, tunnel and track drag side by side.",
        correlation,
        (_csv("drag", "Drag force", "speed_m_s", "cfd_n?", "tunnel_n?", "track_n?"),),
    ),
    Tool(
        "race-wall",
        GROUP_TRACK,
        "Live race wall",
        "Advice that updates after every run.",
        wall,
        (_csv("runs", "Runs today", "car$", "time_s", "reaction_ms?"), *REACTION_FIELDS, RIVALS),
    ),
    Tool(
        "canister",
        GROUP_TRACK,
        "Lucky canister",
        "A real gain, or a stronger cartridge?",
        canister,
        (_csv("runs", "Runs", "car$", "time_s", "full_g", "empty_g?"),),
    ),
    Tool(
        "sim-error",
        GROUP_TRACK,
        "Simulator error",
        "How wrong the simulator is, and the fix.",
        simulator_error,
        (
            _csv("pairs", "Sealed against measured", "run$", "predicted_s", "measured_s"),
            Field("new_prediction_s", "Next prediction", default=1.15, unit="s", min=0.3, max=10),
        ),
    ),
    Tool(
        "drivers",
        GROUP_TRACK,
        "Driver picker",
        "Who should press the button.",
        drivers,
        (_csv("attempts", "Reaction attempts", "driver$", "reaction_ms"), *CAR_FIELDS, RIVALS),
    ),
    Tool(
        "finishing",
        GROUP_TRACK,
        "Finish every race",
        "What a did-not-finish risk costs.",
        finishing,
        (
            _csv("runs", "Practice runs", "finished", "cause$?"),
            *CAR_FIELDS,
            *REACTION_FIELDS,
            RIVALS,
        ),
    ),
)
