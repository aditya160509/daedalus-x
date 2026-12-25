"""The one set of nominal race inputs. Every page and endpoint that needs a default car uses it.

All values are assumptions until the team weighs the car and measures thrust and friction. They
match the Race page's starting inputs, so the same drag area gives the same race time everywhere.
"""

from __future__ import annotations

import numpy as np

from daedalus.contracts import Provenance
from daedalus.dynamics import RHO_AIR
from daedalus.race_models import RaceSimulationRequest, ThrustInput, car

PEAK_N, RISE_S, DECAY_TAU_S, BURN_S = 20.0, 0.02, 0.06, 0.4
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
        source="assumed curve: 20 N peak, 20 ms rise, 60 ms decay, 0.4 s burn",
    )


RACE = RaceSimulationRequest(
    mass_kg=0.055,
    track_length_m=20.0,
    thrust=_thrust(),
    cda_m2=0.0015,
    crr=0.02,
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
    "Mass is one number for the whole launched car. The 50 g rule limit excludes the cartridge, so "
    "a weighed launch mass will be higher than 55 g.",
    "Wheel spin is left out (rotating mass 0) because no wheel inertia has been measured; adding "
    "it makes the predicted time slower.",
    "Thrust is an assumed curve and sets most of the race time, so times are uncalibrated.",
)
