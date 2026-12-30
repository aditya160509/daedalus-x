"""The race time on the site, calibrated on seven real STEM Racing cars.

    uv run --no-project --with numpy --with scipy python race.py <film.json> <promise.json>

The cars, their 55 finish times and the cartridge masses are from E. Tatsis, PiSim dataset v1.0
(CC BY 4.0, https://doi.org/10.5281/zenodo.24063810). Nobody has published the force of a cartridge
over time with that data, so its length is unknown: every plausible length is fitted to the real
finish times and used in turn. The drag is our own accepted air simulation; because all seven real
cars have far more drag than it says, half of the draws lean towards the best of them.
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
G, RHO, TRACK, STEP = 9.80665, 1.204, 20.0, 5e-4
FULL = 0.2663 / 9  # a full cartridge, kg: nine were weighed together
GAS = FULL - 0.1722 / 8  # what leaves it: eight empty ones were weighed together
RISE = 0.01
OUR_DRAG_AREA = 0.6847 * 0.00224632  # run garuda_10mm_settled
BODY = 0.050  # the lightest legal car, without its cartridge


def drive(body, area, roll, spin, impulse, fall):
    """Distances, speeds and times of one run; the car gets lighter as the gas leaves."""
    peak = impulse / (RISE / 2 + fall)
    x = v = t = used = 0.0
    path = [(0.0, 0.0, 0.0)]
    while x < TRACK and t < 4:
        push = peak * t / RISE if t < RISE else peak * np.exp(-(t - RISE) / fall)
        mass = body + FULL - GAS * min(1.0, used / impulse)
        pull = (push - 0.5 * RHO * area * v * v - roll * mass * G) / (mass + spin)
        after = max(0.0, v + pull * STEP)
        x += (v + after) / 2 * STEP
        v = after
        t += STEP
        used += push * STEP
        path.append((t, x, v))
    path = np.array(path)
    end = np.interp(TRACK, path[:, 1], path[:, 0])
    return float(end), path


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
best_drag_area = min(c[0][1] for c in cars)
rng = np.random.default_rng(1)
times, fits = [], {}
for fall in (0.1, 0.15, 0.2, 0.25, 0.3):

    def miss(impulse, fall=fall):
        return sum((drive(*c, impulse, fall)[0] - real) ** 2 for c, real in cars)

    fits[fall] = float(minimize_scalar(miss, bounds=(1.6, 3.0), method="bounded").x)
    for _ in range(24):
        lean = rng.uniform(0, 1) if rng.random() < 0.5 else 0.0
        area = (OUR_DRAG_AREA + lean * (best_drag_area - OUR_DRAG_AREA)) * rng.normal(1, 0.05)
        run = drive(BODY, area, rng.normal(0.0246, 0.003), 0.0054, fits[fall], fall)[0]
        times.append(run + rng.normal(0, 0.02))
low, middle, high = np.percentile(times, [5, 50, 95])

# One run whose time is the middle one, for the picture.
fall = 0.2
area = minimize_scalar(
    lambda a: abs(drive(BODY, a, 0.0246, 0.0054, fits[fall], fall)[0] - middle),
    bounds=(0.0008, 0.005),
    method="bounded",
).x
end, path = drive(BODY, area, 0.0246, 0.0054, fits[fall], fall)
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
print(
    text,
    "\npeak",
    film["race"]["peak_m_s"],
    "m/s; impulse by length",
    {k: round(v, 2) for k, v in fits.items()},
)
