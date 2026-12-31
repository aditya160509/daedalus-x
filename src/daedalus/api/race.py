"""Race simulation endpoint: runs TITAN and returns aligned telemetry channels (spec §5.3, §7.7)."""

from __future__ import annotations

from dataclasses import asdict

import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from daedalus import montecarlo, nominal, oracle, pointsplan, rivals, runanalysis
from daedalus.api._shared import design_checks
from daedalus.dynamics import ModelLevel, simulate
from daedalus.paths import data_root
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
    accel = np.where((res.v <= 0) & (net < 0), 0.0, net / (req.mass_kg + req.rotating_mass_kg))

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


@router.get("/nominal")
def nominal_race() -> dict[str, object]:
    """The default race inputs shared by every page; `race` can be posted to /simulate as is."""
    result = simulate(nominal.CAR, force_terms=False)
    return {
        "race": nominal.RACE.model_dump(mode="json"),
        "thrust_estimate": {
            "peak_n": nominal.PEAK_N,
            "rise_s": nominal.RISE_S,
            "decay_tau_s": nominal.DECAY_TAU_S,
            "burn_s": nominal.BURN_S,
        },
        "time_s": result.time_s,
        "reaction_mean_s": nominal.REACTION_MEAN_S,
        "reaction_sd_s": nominal.REACTION_SD_S,
        "run_spread": nominal.RUN_SPREAD,
        "manufacturing_sigma_mm": nominal.MANUFACTURING_SIGMA_MM,
        "provenance": "estimated",
        "assumptions": list(nominal.ASSUMPTIONS),
    }


class WhatIfRequest(BaseModel):
    """Absolute values; anything left out stays at nominal."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    mass_kg: float = Field(default=nominal.RACE.mass_kg, ge=0.01, le=0.5)
    cda_m2: float = Field(default=nominal.RACE.cda_m2, ge=0, le=0.05)
    crr: float = Field(default=nominal.RACE.crr, ge=0, le=1)
    tether_force_n: float = Field(default=nominal.RACE.tether_force_n, ge=0, le=2)
    rotating_mass_kg: float = Field(default=nominal.RACE.rotating_mass_kg, ge=0, le=0.1)
    manufacturing_sigma_mm: float = Field(default=nominal.MANUFACTURING_SIGMA_MM, gt=0, le=10)
    reaction_mean_s: float = Field(default=nominal.REACTION_MEAN_S, ge=0, le=2)
    rival_count: int = Field(default=rivals.DEFAULT_RIVALS, ge=3, le=500)
    design: str | None = Field(
        default=None, description="design whose CAD dimensions the manufacturing spread applies to"
    )


@router.post("/what-if")
def what_if(req: WhatIfRequest) -> dict[str, object]:
    """Live sliders: time and points of a changed car against the nominal one."""
    checks = design_checks(req.design) if req.design else ()
    setup = pointsplan.Setup(**req.model_dump(exclude={"rival_count", "design"}))
    base = pointsplan.score_setup(pointsplan.Setup(), req.rival_count, checks)
    now = pointsplan.score_setup(setup, req.rival_count, checks)
    observed = [o.cda_m2 for o in oracle.Campaign(data_root()).load()]
    reasons = pointsplan.distrust(setup, now.time_s, observed)

    def shape(s: pointsplan.SetupScore) -> dict[str, float | None]:
        return {**asdict(s), "expected_points": s.expected_points}

    return {
        **shape(now),
        "delta_ms": None
        if now.time_s is None or base.time_s is None
        else (now.time_s - base.time_s) * 1000,
        "delta_points": now.expected_points - base.expected_points,
        "nominal": shape(base),
        "trust": {"ok": not reasons, "reasons": reasons},
        "provenance": "predicted",
        "assumptions": [
            *nominal.ASSUMPTIONS,
            "Only the slider inputs change; thrust, track and run-to-run spread stay at nominal.",
            f"Points are averaged over two sampled fields of {req.rival_count} rivals.",
            f"Manufacturing spread is applied to the CAD dimensions of {req.design}."
            if checks
            else "No design was given, so the manufacturing spread has no dimensions to act on and "
            "adds no penalty.",
            "Below 50 g without the cartridge (about 80 g at launch) the rule T3.6 penalty of "
            "10 points per gram is charged; in reality officials add ballast.",
            *rivals.ASSUMPTIONS,
        ],
    }


class RunVersion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=60)
    race: RaceSimulationRequest


class RunAnalysisRequest(BaseModel):
    """Versions of our car to lay over each other; the others are read against the first."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    versions: list[RunVersion] = Field(min_length=1, max_length=4)
    parts: dict[str, float] = Field(
        default_factory=dict, max_length=12, description="each part's share of the drag, from CFD"
    )


@router.post("/run-analysis")
def run_analysis(req: RunAnalysisRequest) -> dict[str, object]:
    if any(not 0 <= share <= 1 for share in req.parts.values()):
        raise HTTPException(422, "a part's share of the drag must be between 0 and 1")
    try:
        return runanalysis.analyse(
            [runanalysis.Version(v.name, car(v.race)) for v in req.versions], req.parts
        )
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
