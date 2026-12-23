"""Race simulation endpoint: runs TITAN and returns aligned telemetry channels (spec §5.3, §7.7)."""

from __future__ import annotations

import numpy as np
from fastapi import APIRouter

from daedalus import montecarlo
from daedalus.dynamics import ModelLevel, simulate
from daedalus.race_models import (
    Channel,
    MonteCarloRequest,
    MonteCarloResponse,
    RaceSimulationRequest,
    RaceSimulationResponse,
    car,
)

router = APIRouter(prefix="/v1/race", tags=["race"])

MAX_CHANNEL_SAMPLES = 2000


def _downsample(n: int) -> np.ndarray:
    if n <= MAX_CHANNEL_SAMPLES:
        return np.arange(n)
    return np.unique(np.linspace(0, n - 1, MAX_CHANNEL_SAMPLES).round().astype(int))


@router.post("/simulate", response_model=RaceSimulationResponse)
def simulate_race(req: RaceSimulationRequest) -> RaceSimulationResponse:
    res = simulate(car(req), ModelLevel(req.model))
    idx = _downsample(res.t.size)
    terms = res.force_terms
    net = terms["thrust_n"] - terms["drag_n"] - terms["rolling_n"] - terms["tether_n"]
    accel = np.where((res.v <= 0) & (net < 0), 0.0, net / req.mass_kg)

    def ch(name: str, unit: str, arr: np.ndarray) -> Channel:
        return Channel(name=name, unit=unit, values=[float(v) for v in arr[idx]])

    return RaceSimulationResponse(
        model=req.model,
        input_provenance=sorted({req.thrust.provenance, req.input_provenance}),
        finished=res.finished,
        time_s=res.time_s,
        stop_reason=res.stop_reason,
        peak_speed_m_s=res.peak_speed_m_s,
        time_axis=ch("time", "s", res.t),
        channels=[
            ch("position", "m", res.x),
            ch("velocity", "m/s", res.v),
            ch("acceleration", "m/s^2", accel),
            ch("thrust", "N", terms["thrust_n"]),
            ch("drag", "N", terms["drag_n"]),
            ch("rolling_resistance", "N", terms["rolling_n"]),
            ch("tether_resistance", "N", terms["tether_n"]),
        ],
    )


@router.post("/montecarlo")
def race_montecarlo(req: MonteCarloRequest) -> MonteCarloResponse:
    return montecarlo.batch(req)
