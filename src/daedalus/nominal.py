"""The one set of nominal race inputs. Every page and endpoint that needs a default car uses it.

All values are estimates until the team weighs the car and measures thrust and friction. The total
push is set so that the nominal car runs 1.07 s, which is what seven real cars and their 55
published runs point to (PiSim data in benchmarks/pisim, worked out in apps/team/tools/race.py).
They match the Race page's starting inputs, so the same drag area gives the same time everywhere.
"""

from __future__ import annotations

import numpy as np

from daedalus.contracts import Provenance
from daedalus.dynamics import RHO_AIR
from daedalus.race_models import RaceSimulationRequest, ThrustInput, car

PEAK_N, RISE_S, DECAY_TAU_S, BURN_S = 17.11, 0.02, 0.1, 0.45
THRUST_SAMPLES = 240


def _thrust() -> ThrustInput:
    """Linear rise, exponential decay, zero at burn end: the Race page's estimate shape."""
    t = np.linspace(0.0, BURN_S, THRUST_SAMPLES)
    force = np.where(t <= RISE_S, PEAK_N * t / RISE_S, PEAK_N * np.exp(-(t - RISE_S) / DECAY_TAU_S))
    force[-1] = 0.0
    return ThrustInput(
        t_s=t.tolist(),
        force_n=force.tolist(),
        provenance=Provenance.ESTIMATED,
        source=f"estimated curve: {PEAK_N:g} N peak, 20 ms rise, 100 ms decay, 0.45 s burn, "
        "total push tuned on seven real cars",
    )


RACE = RaceSimulationRequest(
    mass_kg=0.080,
    track_length_m=20.0,
    thrust=_thrust(),
    cda_m2=0.00154,
    crr=0.025,
    rho_kg_m3=RHO_AIR,
    input_provenance=Provenance.ESTIMATED,
)
CAR = car(RACE)

# Assumed driver reaction, the same start values as the Race page's points panel.
REACTION_MEAN_S, REACTION_SD_S = 0.25, 0.03
# Assumed 1-sigma race-day spreads between runs: cartridge, rolling, mass.
RUN_SPREAD = {"thrust_scale": 0.03, "crr": 0.002, "mass_kg": 0.0005}
MANUFACTURING_SIGMA_MM = 0.05  # assumed, the same start value as the rule-risk panel

ASSUMPTIONS = (
    "Every nominal input is an estimate, not a measurement of the team's car.",
    "Mass is the whole launched car: 50 g of car, the rule minimum, plus a full cartridge of about "
    "30 g. It stays the same during the run, although about 8 g of gas leaves.",
    "Wheel spin (about 4 g) and lost gas are not entered separately; the tuned push covers them.",
    "Total push is tuned on 55 published runs of seven other teams' cars, so our time is most "
    "likely between 0.99 and 1.14 s. Only our own thrust test can narrow that.",
)
