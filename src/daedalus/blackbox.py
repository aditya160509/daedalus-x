"""Black box (item 174): split one on-car accelerometer run into thrust, drag and friction.

Model, the same balance as `dynamics` (M2), with v integrated from rest:

    (m(t) + m_rot) a = T(t) - 0.5 rho CdA v^2 - F        measured = a + bias + vibration

Thrust is a free curve of straight segments that is zero after the burn, so no canister shape is
assumed. Drag and friction are told apart after the burn, because drag falls with speed squared and
friction does not. Rolling and tether friction are both constant and cannot be separated from one
another. The sensor bias looks exactly like friction while the car moves, so it must come from the
car standing still before launch.

The fit is Bayesian with weak Gaussian priors (`PRIORS`), solved by nonlinear least squares, with a
Gaussian approximation of the posterior. Samples at the sensor's limit only say "at least this much"
(a Tobit likelihood). Vibration is measured from the residuals of the run itself; if neighbouring
residuals are correlated, every interval is widened for the smaller number of independent samples.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from daedalus.dynamics import G0, RHO_AIR, CarParams, simulate

FloatArray = NDArray[np.float64]

KNOTS = 30
FIT_RATE_HZ = 1000.0  # faster recordings are averaged down to this
MIN_RATE_HZ = 200.0
MIN_REST_S = 0.05
USEFUL_DRAG = 0.25  # a 95 % half-width above this share of CdA is not a useful drag number
DRAWS = 2000
CLIP_SHARE = 0.995  # samples this close to the sensor range count as clipped

# Mean and standard deviation. Wide on purpose: they only matter when the run says nothing.
PRIORS = {
    "thrust_n": (10.0, 20.0),
    "thrust_bend_n": (0.0, 6.0),  # change of slope between neighbouring segments
    "cda_m2": (1.5e-3, 1.5e-3),
    "friction_n": (0.015, 0.03),
    "bias_floor_g": (0.0, 0.01),  # tilt and warm-up drift between standing still and running
    "bias_without_rest_g": (0.0, 0.5),
    "finish_s": (0.0, 0.003),  # uncertainty of the timed run
}


NO_GAS_WARNING = (
    "No gas mass given. A cartridge loses about 8 g, so thrust and drag read about 10 % too high."
)


class RunRejectedError(ValueError):
    """The recording cannot support a separation; the message says why."""


@dataclass(frozen=True)
class Setup:
    """What must be known about the car and sensor besides the recording."""

    mass_kg: float  # car, sensor and full cartridge
    sensor_range_g: float
    gas_kg: float = 0.0  # gas that leaves during the burn
    rotating_mass_kg: float = 0.0
    rho_kg_m3: float = RHO_AIR
    track_length_m: float = 20.0
    burn_s: float = 0.45  # thrust is zero after this; too short a value turns thrust into drag
    run_time_s: float | None = None  # timed from first movement to the finish line

    def __post_init__(self) -> None:
        if not 0 < self.mass_kg <= 1 or not 0 <= self.gas_kg < self.mass_kg:
            raise ValueError("mass must be in (0, 1] kg and the gas lighter than the car")
        if self.sensor_range_g <= 0 or self.track_length_m <= 0 or self.rho_kg_m3 <= 0:
            raise ValueError("sensor range, track length and air density must be positive")
        if not 0.05 <= self.burn_s <= 2 or self.rotating_mass_kg < 0:
            raise ValueError("burn must last 0.05-2 s and the rotating mass cannot be negative")
        if self.run_time_s is not None and self.run_time_s <= self.burn_s + 0.05:
            raise ValueError("the run must last at least 0.05 s longer than the burn")


@dataclass(frozen=True)
class Recording:
    """Forward acceleration in g on an even time base."""

    t_s: FloatArray
    accel_g: FloatArray

    @property
    def rate_hz(self) -> float:
        return float((len(self.t_s) - 1) / (self.t_s[-1] - self.t_s[0]))


def read_csv(text: str) -> Recording:
    """Two columns, time and forward acceleration; the header names the units.

    Accepted: `time_s` or `time_ms`; `accel_g` or `accel_m_s2`.
    """
    rows = [
        r
        for r in csv.reader(io.StringIO(text.lstrip("\ufeff")))
        if any(cell.strip() for cell in r) and not r[0].lstrip().startswith("#")
    ]
    if len(rows) < 2:
        raise RunRejectedError("the file has no data rows")
    header = [cell.strip().lower() for cell in rows[0]]
    times, accels = {"time_s": 1.0, "time_ms": 1e-3}, {"accel_g": 1.0, "accel_m_s2": 1 / G0}
    columns = [
        [(i, scale[name]) for i, name in enumerate(header) if name in scale]
        for scale in (times, accels)
    ]
    if any(len(found) != 1 for found in columns):
        raise RunRejectedError(
            "the header needs one of time_s, time_ms and one of accel_g, accel_m_s2"
        )
    (time, time_scale), (accel, accel_scale) = columns[0][0], columns[1][0]
    try:
        data = np.array([[float(r[time]), float(r[accel])] for r in rows[1:]])
    except (ValueError, IndexError) as exc:
        raise RunRejectedError("every row needs a number for time and for acceleration") from exc
    return recording(data[:, 0] * time_scale, data[:, 1] * accel_scale)


def recording(t_s: FloatArray, accel_g: FloatArray) -> Recording:
    if len(t_s) != len(accel_g) or len(t_s) < 100:
        raise RunRejectedError("a recording needs at least 100 matching samples")
    if not (np.all(np.isfinite(t_s)) and np.all(np.isfinite(accel_g))):
        raise RunRejectedError("times and accelerations must be finite")
    step = np.diff(t_s)
    if np.any(step <= 0):
        raise RunRejectedError("times must increase")
    if step.max() > 3 * np.median(step):
        raise RunRejectedError("samples are missing: a gap is over three times the usual step")
    result = Recording(np.asarray(t_s, float), np.asarray(accel_g, float))
    if result.rate_hz < MIN_RATE_HZ:
        raise RunRejectedError(f"{result.rate_hz:.0f} samples per second is too slow; use 200+")
    return result


# --- physics --------------------------------------------------------------------------------


def _knot_times(burn_s: float) -> FloatArray:
    """Closer together at the start, where thrust changes fastest."""
    return np.asarray(burn_s * np.linspace(0, 1, KNOTS + 2) ** 2)


def _forward(
    theta: FloatArray, t: FloatArray, setup: Setup
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Acceleration (m/s2), speed and distance at `t` for a batch of parameters (batch, K + 2)."""
    knots = np.column_stack([np.zeros(len(theta)), theta[:, :KNOTS], np.zeros(len(theta))])
    times = _knot_times(setup.burn_s)
    place = np.clip(np.searchsorted(times, t, side="right") - 1, 0, KNOTS)
    share = np.clip((t - times[place]) / (times[place + 1] - times[place]), 0, 1)
    thrust = knots[:, place] * (1 - share) + knots[:, place + 1] * share
    thrust[:, t >= setup.burn_s] = 0.0
    # Gas leaves in step with the thrust it makes.
    pushed = np.maximum(thrust, 0)
    used = np.cumsum((pushed[:, 1:] + pushed[:, :-1]) / 2 * np.diff(t), axis=1)
    used = np.column_stack([np.zeros(len(theta)), used]) / np.maximum(used[:, -1:], 1e-9)
    mass = setup.mass_kg - setup.gas_kg * used + setup.rotating_mass_kg
    push = (thrust - theta[:, KNOTS + 1 : KNOTS + 2]) / mass
    drag = 0.5 * setup.rho_kg_m3 * theta[:, KNOTS : KNOTS + 1] / mass

    accel, speed, distance = (np.zeros((len(theta), len(t))) for _ in range(3))
    v = np.zeros(len(theta))
    x = np.zeros(len(theta))
    for i in range(len(t)):
        if i:
            step = t[i] - t[i - 1]
            guess = np.maximum(v + step * accel[:, i - 1], 0)
            slope = push[:, i] - drag[:, i] * guess * guess
            new = np.maximum(v + step * (accel[:, i - 1] + slope) / 2, 0)
            x = x + step * (v + new) / 2
            v = new
        a = push[:, i] - drag[:, i] * v * v
        accel[:, i] = np.where((v <= 0) & (a < 0), 0.0, a)  # friction cannot push a parked car back
        speed[:, i], distance[:, i] = v, x
    return accel, speed, distance


def _launch(run: Recording, limit_g: float) -> int:
    """First sample of the push: a median of five samples above 1.5 g and well above the noise."""
    count = max(10, int(MIN_REST_S * run.rate_hz))
    start = run.accel_g[:count]
    quiet = float(np.median(start))
    spread = 1.4826 * float(np.median(np.abs(start - quiet)))
    threshold = min(max(1.5, 8 * spread), 0.5 * limit_g)
    windows = np.lib.stride_tricks.sliding_window_view(run.accel_g - quiet, 5)
    found = np.flatnonzero(np.median(windows, axis=1) > threshold)
    if not len(found):
        raise RunRejectedError("no launch found: the acceleration never stays above 1.5 g")
    first = int(found[0])
    while first > 0 and run.accel_g[first - 1] - quiet > 3 * spread + 0.1:
        first -= 1
    return first


@dataclass(frozen=True)
class _Data:
    t: FloatArray
    accel_g: FloatArray
    clipped: NDArray[np.bool_]
    bias_g: float
    bias_sd_g: float
    rest_s: float
    rest_noise_g: float


def _prepare(run: Recording, setup: Setup) -> _Data:
    limit = CLIP_SHARE * setup.sensor_range_g
    if np.max(np.abs(run.accel_g)) > 1.02 * setup.sensor_range_g:
        raise RunRejectedError("the recording exceeds the stated sensor range: check the range")
    first = _launch(run, setup.sensor_range_g)
    rest = run.accel_g[: max(first - 2, 0)]
    rest_s = len(rest) / run.rate_hz
    if rest_s >= MIN_REST_S:
        bias, noise = float(rest.mean()), float(rest.std(ddof=1))
        spread = float(np.hypot(PRIORS["bias_floor_g"][1], noise / np.sqrt(len(rest) / 5)))
    else:
        (bias, spread), noise = PRIORS["bias_without_rest_g"], 0.0
    t = run.t_s[first:] - run.t_s[max(first - 1, 0)]
    y = run.accel_g[first:]
    if setup.run_time_s is not None:
        end = setup.run_time_s
    else:
        # Stop before the finish-line catcher; clipping only makes this distance too short.
        speed = np.cumsum((y - bias) * G0) / run.rate_hz
        past = np.flatnonzero(np.cumsum(speed) / run.rate_hz > 0.97 * setup.track_length_m)
        end = float(t[past[0]]) if len(past) else float(t[-1])
    keep = t <= end
    t, y = t[keep], y[keep]
    if t[-1] < setup.burn_s + 0.05:
        raise RunRejectedError("the recording ends before the car coasts, so drag cannot be found")
    clipped = np.abs(y) >= limit
    group = max(1, round(run.rate_hz / FIT_RATE_HZ))
    if group > 1:
        size = len(t) // group * group
        t, y = (a[:size].reshape(-1, group).mean(axis=1) for a in (t, y))
        clipped = clipped[:size].reshape(-1, group).any(axis=1)
    return _Data(t, y, clipped, bias, spread, rest_s, noise)


# --- inference ------------------------------------------------------------------------------


def _residuals(theta: FloatArray, data: _Data, setup: Setup, noise_g: float) -> FloatArray:
    """Normalised residuals of data and priors for a batch, shape (batch, samples + priors)."""
    from scipy.special import log_ndtr

    accel, speed, distance = _forward(theta, data.t, setup)
    model = accel / G0 + theta[:, KNOTS + 2 :]
    gap = (data.accel_g - model) / noise_g
    # Clipped: the true value lies beyond the limit, so only a model below it is penalised.
    beyond = np.sign(data.accel_g[data.clipped]) * -gap[:, data.clipped]
    gap[:, data.clipped] = np.sqrt(-2 * log_ndtr(beyond))

    thrust = theta[:, :KNOTS]
    level, bend = PRIORS["thrust_n"], PRIORS["thrust_bend_n"]
    prior = [
        (thrust - level[0]) / level[1],
        np.diff(np.column_stack([thrust, np.zeros(len(theta))]), n=2, axis=1) / bend[1],
        (theta[:, KNOTS : KNOTS + 1] - PRIORS["cda_m2"][0]) / PRIORS["cda_m2"][1],
        (theta[:, KNOTS + 1 : KNOTS + 2] - PRIORS["friction_n"][0]) / PRIORS["friction_n"][1],
        (theta[:, KNOTS + 2 :] - data.bias_g) / data.bias_sd_g,
    ]
    if setup.run_time_s is not None:
        late = (setup.track_length_m - distance[:, -1]) / np.maximum(speed[:, -1], 1.0)
        late -= setup.run_time_s - data.t[-1]
        prior.append(late[:, None] / PRIORS["finish_s"][1])
    return np.column_stack([gap, *prior])


SCALE = np.r_[np.full(KNOTS, 1e-3), 1e-7, 1e-5, 1e-5]  # finite-difference steps


def _jacobian(theta: FloatArray, data: _Data, setup: Setup, noise_g: float) -> FloatArray:
    steps = np.diag(SCALE)
    both = _residuals(np.vstack([theta + steps, theta - steps]), data, setup, noise_g)
    return np.asarray((both[: len(SCALE)] - both[len(SCALE) :]).T / (2 * SCALE))


def _solve(theta: FloatArray, data: _Data, setup: Setup, noise_g: float) -> FloatArray:
    """Levenberg-Marquardt, with every trial damping tested in one batch."""
    damping = 1e-3 * 10.0 ** np.arange(-3, 6)
    cost = float(np.sum(_residuals(theta[None], data, setup, noise_g) ** 2))
    for _ in range(40):
        jacobian = _jacobian(theta, data, setup, noise_g)
        residual = _residuals(theta[None], data, setup, noise_g)[0]
        normal, slope = jacobian.T @ jacobian, jacobian.T @ residual
        trial = np.array(
            [theta - np.linalg.solve(normal + d * np.diag(np.diag(normal)), slope) for d in damping]
        )
        costs = np.sum(_residuals(trial, data, setup, noise_g) ** 2, axis=1)
        best = int(np.nanargmin(costs))
        if not costs[best] < cost:
            return theta
        gained, cost, theta = cost - float(costs[best]), float(costs[best]), np.asarray(trial[best])
        if gained < 1e-6 * cost:
            return theta
    raise RunRejectedError("the fit did not settle: check the mass, burn time and sensor range")


def correlation_time(residual: FloatArray) -> float:
    """Samples per independent sample; at least 1.

    The larger of the initial positive autocorrelations and the first-order value: fitting the curve
    removes some slow vibration from the residuals, which makes the plain sum too small.
    """
    centred = residual - residual.mean()
    power = float(centred @ centred)
    if power == 0:
        return 1.0
    first = min(float(centred[:-1] @ centred[1:]) / power, 0.99)
    total = 1.0
    for lag in range(1, len(centred) // 4):
        rho = float(centred[:-lag] @ centred[lag:]) / power
        if rho <= 0:
            break
        total += 2 * rho
    return max(total, (1 + first) / (1 - first))


def _interval(draws: FloatArray, estimate: float, floor: float | None = None) -> dict[str, float]:
    low, high = np.quantile(draws, (0.025, 0.975))
    if floor is not None:
        low, high, estimate = max(low, floor), max(high, floor), max(estimate, floor)
    return {"value": float(estimate), "low95": float(low), "high95": float(high)}


def separate(run: Recording, setup: Setup, *, synthetic: bool, seed: int = 0) -> dict[str, Any]:
    """Thrust, drag and friction of one run, each with a 95 % interval."""
    data = _prepare(run, setup)
    theta = np.r_[np.full(KNOTS, 5.0), PRIORS["cda_m2"][0], PRIORS["friction_n"][0], data.bias_g]
    free = ~data.clipped
    noise = 1.0
    for _ in range(4):
        theta = _solve(theta, data, setup, noise)
        accel, speed, _ = _forward(theta[None], data.t, setup)
        residual = data.accel_g - accel[0] / G0 - theta[-1]
        updated = max(float(residual[free].std(ddof=min(KNOTS, free.sum() - 2))), 1e-3)
        settled = abs(updated - noise) < 0.02 * noise
        noise = updated
        if settled:
            break
    stretch = correlation_time(residual[free])
    jacobian = _jacobian(theta, data, setup, noise)
    samples = len(data.t)
    # Correlated vibration carries less information; priors are not vibration, so they keep theirs.
    from_data = jacobian[:samples].T @ jacobian[:samples] / stretch
    from_priors = jacobian[samples:].T @ jacobian[samples:]
    precision = from_data + from_priors
    rng = np.random.default_rng(seed)
    root = np.linalg.cholesky(precision)
    draws = theta + np.linalg.solve(root.T, rng.standard_normal((len(theta), DRAWS))).T

    times = _knot_times(setup.burn_s)
    curve = np.column_stack([np.zeros(DRAWS), np.maximum(draws[:, :KNOTS], 0), np.zeros(DRAWS)])
    middle = np.r_[0.0, np.maximum(theta[:KNOTS], 0), 0.0]
    # Impulse uses the raw curve: raising negative noise to zero would add thrust that is not there.
    segment = np.trapezoid(np.eye(KNOTS + 2), times, axis=1)[1:-1]
    cda = _interval(draws[:, KNOTS], theta[KNOTS], 0.0)
    # Clipping the interval at zero must not make a poor drag number look better.
    drag_error = float(1.96 * draws[:, KNOTS].std() / max(abs(theta[KNOTS]), 1e-9))
    useful = theta[KNOTS] > 0 and drag_error <= USEFUL_DRAG

    top = float(speed[0].max())
    grid = np.unique(np.linspace(0, samples - 1, min(samples, 600)).round().astype(int))
    v = speed[0][grid]
    drag_n = 0.5 * setup.rho_kg_m3 * theta[KNOTS] * v * v
    peaks = curve.max(axis=1)
    # Straight segments cut a sharp peak off; the bend at the peak says by how much it could be.
    at_peak = int(np.clip(np.argmax(middle), 1, KNOTS))
    bend = abs(middle[at_peak - 1] - 2 * middle[at_peak] + middle[at_peak + 1])
    peaks = peaks + rng.normal(0, bend / 8, DRAWS)
    coast = (data.t >= setup.burn_s) & (speed[0] > 0)
    square = float(np.mean(speed[0][coast] ** 2))
    resistance = 0.5 * setup.rho_kg_m3 * square * draws[:, KNOTS] + draws[:, KNOTS + 1]

    def error_at(share: float) -> float:
        cov = np.linalg.inv(from_data / share**2 + from_priors)
        return float(1.96 * np.sqrt(cov[KNOTS, KNOTS]) / max(abs(theta[KNOTS]), 1e-9))

    quieter = [s for s in np.geomspace(1, 0.05, 40) if error_at(s) <= USEFUL_DRAG]
    band = np.quantile(curve, (0.025, 0.975), axis=0)
    clipped_s = float(data.clipped.mean() * (data.t[-1] - data.t[0]))
    return {
        "provenance": "synthetic" if synthetic else "estimated",
        "thrust_peak_n": _interval(peaks, float(middle.max())),
        "thrust_impulse_n_s": _interval(
            draws[:, :KNOTS] @ segment, float(theta[:KNOTS] @ segment), 0.0
        ),
        "cda_m2": cda,
        "friction_n": _interval(draws[:, KNOTS + 1], theta[KNOTS + 1], 0.0),
        # Drag and friction together while coasting: far better known than either alone.
        "coast_resistance_n": _interval(resistance, float(np.median(resistance)), 0.0),
        "coast_speed_m_s": float(np.sqrt(square)),
        "bias_g": _interval(draws[:, KNOTS + 2], theta[KNOTS + 2]),
        "drag_error": drag_error,
        "drag_useful": bool(useful),
        "vibration_g": noise,
        # Highest vibration at which this same run would give a useful drag number, if any.
        "vibration_needed_g": None if useful or not quieter else noise * float(quieter[0]),
        "correlation_samples": stretch,
        "clipped_samples": int(data.clipped.sum()),
        "clipped_s": clipped_s,
        "rest_s": data.rest_s,
        "sample_rate_hz": run.rate_hz,
        "top_speed_m_s": top,
        "warnings": [
            *_warnings(data, setup, useful, noise, drag_error, clipped_s),
            *([] if synthetic or setup.gas_kg else [NO_GAS_WARNING]),
        ],
        "thrust_curve": {
            "t_s": times.tolist(),
            "force_n": middle.tolist(),
            "low95_n": band[0].tolist(),
            "high95_n": band[1].tolist(),
        },
        "series": {
            "t_s": data.t[grid].tolist(),
            "measured_g": data.accel_g[grid].tolist(),
            "fitted_g": (accel[0][grid] / G0 + theta[-1]).tolist(),
            "thrust_n": np.interp(data.t[grid], times, middle, right=0.0).tolist(),
            "drag_n": drag_n.tolist(),
            "friction_n": np.where(v > 0, max(theta[KNOTS + 1], 0.0), 0.0).tolist(),
        },
        "assumptions": [
            f"No thrust after {setup.burn_s:g} s; a longer burn would be read as less drag.",
            "Drag area is the same at every speed.",
            "Rolling and tether friction are one constant force; one run cannot split them.",
            "Straight, level track and a sensor that points along it.",
            "The gas leaves in step with the thrust."
            if setup.gas_kg
            else "The car's mass does not change; enter the gas mass to correct for it.",
        ],
    }


def _warnings(
    data: _Data, setup: Setup, useful: bool, noise: float, drag_error: float, clipped_s: float
) -> list[str]:
    out = []
    if not useful:
        out.append(
            f"Vibration of {noise:.2f} g is too high for a useful drag number: the error is "
            f"{drag_error:.0%} of the drag. Mount the sensor better or average several runs."
        )
    if data.clipped.any():
        out.append(
            f"The sensor hit its {setup.sensor_range_g:g} g limit for {clipped_s * 1000:.0f} ms. "
            "Peak thrust is inferred, not measured, during that time."
        )
        if setup.run_time_s is None:
            out.append("Add the timed run: it recovers the speed lost while clipped.")
    if data.rest_s < MIN_REST_S:
        out.append("No standstill before launch, so sensor offset looks like friction.")
    return out


# --- simulated runs -------------------------------------------------------------------------


def simulated_run(
    car: CarParams,
    *,
    vibration_g: float,
    sensor_range_g: float,
    rate_hz: float = 1000.0,
    bias_g: float = 0.15,
    rest_s: float = 0.5,
    correlation: float = 0.3,
    seed: int = 0,
) -> tuple[Recording, float]:
    """A synthetic recording from the race model, and its run time. Never a measurement."""
    if callable(car.cda_m2):
        raise ValueError("the simulated run needs one drag area")
    result = simulate(car)
    if result.time_s is None:
        raise ValueError("the simulated car does not finish")
    inertia = car.mass_kg + car.rotating_mass_kg
    terms = result.force_terms
    net = terms["thrust_n"] - terms["drag_n"] - terms["rolling_n"] - terms["tether_n"]
    accel = np.where((result.v <= 0) & (net < 0), 0.0, net / inertia) / G0
    rng = np.random.default_rng(seed)
    t = np.arange(0, rest_s + result.time_s, 1 / rate_hz)
    moving = t >= rest_s
    white = rng.standard_normal(len(t))
    noise = np.empty(len(t))
    noise[0] = white[0]
    for i in range(1, len(t)):
        noise[i] = correlation * noise[i - 1] + np.sqrt(1 - correlation**2) * white[i]
    y = np.where(moving, np.interp(t - rest_s, result.t, accel), 0.0)
    y += bias_g + noise * np.where(moving, vibration_g, 0.02)
    return Recording(t, np.clip(y, -sensor_range_g, sensor_range_g)), result.time_s


def truth(car: CarParams) -> dict[str, float]:
    """The values a simulated run was made from, under the names `separate` reports."""
    if car.thrust is None or callable(car.cda_m2):
        raise ValueError("the simulated run needs a thrust curve and one drag area")
    return {
        "thrust_peak_n": float(car.thrust.force_n.max()),
        "thrust_impulse_n_s": float(np.trapezoid(car.thrust.force_n, car.thrust.t_s)),
        "cda_m2": car.cda_m2,
        "friction_n": car.crr * car.mass_kg * G0 + car.tether_force_n,
    }
