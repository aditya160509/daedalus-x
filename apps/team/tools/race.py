"""The race time on the site, calibrated on seven real STEM Racing cars.

    uv run --no-project --with numpy --with scipy python race.py <film.json> <promise.json>

The cars, their 55 finish times and the cartridge masses are from E. Tatsis, PiSim dataset v1.0
(CC BY 4.0, https://doi.org/10.5281/zenodo.24063810). Nobody has published the force of a cartridge
over time with that data, so its length is unknown: every plausible length is fitted to the real
finish times and used in turn. Two more unknowns are drawn and refitted each time: the extra drag
the gas jet causes while it flows (0 to 67 %, from our own unchecked jet simulation), and how much
the real cars' listed drag may read high (they are scaled by 0.5 to 1). Our drag is our own accepted
air simulation with a 5 % spread; our wheel inertia comes from the CAD volumes.
"""

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar

FILM, PROMISE = Path(sys.argv[1]), Path(sys.argv[2])
DATA = Path(__file__).resolve().parents[3] / "benchmarks" / "pisim"
G, RHO, TRACK, STEP = 9.80665, 1.204, 20.0, 1e-3
FULL = 0.2663 / 9  # a full cartridge, kg: nine were weighed together
GAS = FULL - 0.1722 / 8  # what leaves it: eight empty ones were weighed together
RISE = 0.01
OUR_DRAG_AREA = 0.6847 * 0.00224632  # run garuda_10mm_settled
BODY = 0.050  # the lightest legal car, without its cartridge
JET_FULL = 3.5  # N, the push at which the simulated jet added its drag
# Wheel volumes from CAD, two front and two rear. The material is not recorded: assumed to be
# printed nylon PA12 at 1.01 g/cm^3. Spin inertia from CAD is 0.53 m r^2.
WHEEL_KG = (2 * 1.772 + 2 * 2.205) * 1.01e-3
OUR_SPIN = 0.53 * WHEEL_KG


def drive(body, area, roll, spin, impulse, fall, jet, step=STEP, path=None):
    """Finish times of many runs at once; each car gets lighter as its gas leaves."""
    shape = np.broadcast_shapes(*map(np.shape, (body, area, roll, spin, impulse, fall, jet)))
    peak = impulse / (RISE / 2 + fall)
    x, v, used = np.zeros(shape), np.zeros(shape), np.zeros(shape)
    end = np.full(shape, np.nan)
    t = 0.0
    while np.isnan(end).any() and t < 4:
        push = peak * t / RISE if t < RISE else peak * np.exp(-(t - RISE) / fall)
        mass = body + FULL - GAS * np.minimum(1.0, used / impulse)
        drag = area * (1 + jet * np.minimum(1.0, push / JET_FULL))
        pull = (push - 0.5 * RHO * drag * v * v - roll * mass * G) / (mass + spin)
        after = np.maximum(0.0, v + pull * step)
        further = x + (v + after) / 2 * step
        crossed = np.isnan(end) & (further >= TRACK)
        end = np.where(crossed, t + step * (TRACK - x) / np.maximum(further - x, 1e-12), end)
        x, v = further, after
        t += step
        used = used + push * step
        if path is not None:
            path.append((t, float(x), float(v)))
    return np.where(np.isnan(end), 4.0, end)


def real_cars():
    runs = {}
    for r in csv.DictReader((DATA / "runs.csv").open()):
        runs.setdefault(r["car"], []).append(float(r["time_ms"]) / 1000)
    for c in csv.DictReader((DATA / "cars.csv").open()):
        radius = float(c["wheel_diameter_mm"]) / 2000
        yield (
            (
                float(c["mass_without_cartridge_g"]) / 1000,
                float(c["cfd_drag_at_20_m_s_N"]) / (0.5 * RHO * 400),
                float(c["incline_percent"]) / 100,
                4 * float(c["wheel_inertia_g_cm2_per_wheel"]) * 1e-7 / radius**2,
            ),
            float(np.mean(runs[c["car"]])),
        )


cars = list(real_cars())
body, listed, roll, spin = np.array([c[0] for c in cars]).T
real = np.array([c[1] for c in cars])
falls = np.array([0.1, 0.15, 0.2, 0.25, 0.3])
jets = np.linspace(0, 0.67, 3)
scales = np.linspace(0.5, 1, 4)
impulses = np.linspace(1.2, 3.4, 45)


def fit(falls, jets, scales, step=STEP):
    """The best impulse for every push length, jet rise and drag scale, and its misses."""
    f, j, k, i = (a[..., None] for a in np.meshgrid(falls, jets, scales, impulses, indexing="ij"))
    miss = drive(body, k * listed, roll, spin, i, f, j, step) - real
    cost = (miss**2).sum(-1)
    best = np.clip(cost.argmin(-1), 1, len(impulses) - 2)
    low, mid, high = (
        np.take_along_axis(cost, (best + d)[..., None], -1)[..., 0] for d in (-1, 0, 1)
    )
    shift = 0.5 * (low - high) / (low - 2 * mid + high)
    return impulses[best] + shift * (impulses[1] - impulses[0]), np.sqrt(mid / len(cars))


fitted, errors = fit(falls, jets, scales)


def impulse_at(n, jet, scale):
    by_jet = [np.interp(scale, scales, row) for row in fitted[n]]
    return float(np.interp(jet, jets, by_jet))


rng = np.random.default_rng(1)
N = 1000
n = rng.integers(len(falls), size=N)
jet = rng.uniform(0, 0.67, N)
scale = rng.uniform(0.5, 1, N)
impulse = np.array([impulse_at(*d) for d in zip(n, jet, scale, strict=True)])
area = OUR_DRAG_AREA * rng.normal(1, 0.05, N)
rolls = rng.normal(0.0246, 0.003, N)
times = drive(BODY, area, rolls, OUR_SPIN, impulse, falls[n], jet) + rng.normal(0, 0.02, N)
low, middle, high = np.percentile(times, [5, 50, 95])

# One run whose time is the middle one, for the picture.
show = (OUR_SPIN, impulse_at(2, 0.33, 0.75), 0.2, 0.33)


def shown(area, impulse=show[1], path=None):
    return float(drive(BODY, area, 0.0246, show[0], impulse, show[2], show[3], path=path))


area, push = OUR_DRAG_AREA, show[1]
fitted_area = minimize_scalar(
    lambda a: abs(shown(a) - middle), bounds=(0.0003, 0.006), method="bounded"
).x
if abs(fitted_area / OUR_DRAG_AREA - 1) <= 0.25:
    area = fitted_area
else:
    push = minimize_scalar(
        lambda i: abs(shown(OUR_DRAG_AREA, i) - middle), bounds=(1.2, 3.4), method="bounded"
    ).x
path = [(0.0, 0.0, 0.0)]
end = shown(area, push, path)
path = np.array(path)
at = np.linspace(0, end, 160)
film = json.loads(FILM.read_text())
film["race"] = {
    "time_s": round(end, 4),
    "low_s": round(float(low), 2),
    "high_s": round(float(high), 2),
    "peak_m_s": round(float(path[:, 2].max()), 3),
    "t": at.round(5).tolist(),
    "x": np.minimum(TRACK, np.interp(at, path[:, 0], path[:, 1])).round(4).tolist(),
    "v": np.interp(at, path[:, 0], path[:, 2]).round(3).tolist(),
}
FILM.write_text(json.dumps(film, separators=(",", ":")))
text = (
    f"Garuda, 30 December 2026. We expect our car to run 20 metres in {end:.2f} seconds, "
    f"and between {low:.2f} and {high:.2f} seconds nine times out of ten."
)
PROMISE.write_text(json.dumps({"text": text, "sha256": hashlib.sha256(text.encode()).hexdigest()}))
fine = fit(falls, jets, scales, STEP / 2)[0]
fine_times = drive(BODY, area, 0.0246, OUR_SPIN, push, 0.2, 0.33, STEP / 2)
print(text)
print("median, 5th, 95th", middle, low, high, "peak", film["race"]["peak_m_s"])
print("drag change", area / OUR_DRAG_AREA - 1, "impulse", push, "spin", OUR_SPIN)
print("7-car rms error ms: best, median, worst", *np.percentile(errors * 1000, [0, 50, 100]))
print("impulse range", fitted.min(), fitted.max())
print("0.5 ms step changes the shown run by ms", (float(fine_times) - end) * 1000)
print("and the fitted impulses by up to", np.abs(fine - fitted).max())
