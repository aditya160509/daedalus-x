"""Request and response shapes for race physics, shared by the HTTP API and queued jobs."""

from __future__ import annotations

from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from daedalus.contracts import Provenance
from daedalus.dynamics import RHO_AIR, CarParams, ThrustCurve


def car(request: RaceSimulationRequest) -> CarParams:
    """The physics car described by a validated race request."""
    thrust = ThrustCurve(
        np.asarray(request.thrust.t_s, float), np.asarray(request.thrust.force_n, float)
    )
    return CarParams(
        mass_kg=request.mass_kg,
        track_length_m=request.track_length_m,
        thrust=thrust,
        cda_m2=request.cda_m2,
        crr=request.crr,
        tether_force_n=request.tether_force_n,
        rotating_mass_kg=request.rotating_mass_kg,
        rho_kg_m3=request.rho_kg_m3,
    )


class ThrustInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    t_s: list[float] = Field(min_length=2, max_length=20_000)
    force_n: list[float] = Field(min_length=2, max_length=20_000)
    provenance: Provenance
    source: str = Field(min_length=1, description="file name, instrument or assumption")

    @model_validator(mode="after")
    def same_length(self) -> ThrustInput:
        if len(self.t_s) != len(self.force_n):
            raise ValueError("t_s and force_n must have the same length")
        if any(b <= a for a, b in zip(self.t_s, self.t_s[1:], strict=False)):
            raise ValueError("t_s must be strictly increasing")
        if any(f < 0 for f in self.force_n):
            raise ValueError("force_n must be non-negative")
        return self


class RaceSimulationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: Literal["M1", "M2"] = "M2"
    mass_kg: float = Field(gt=0, le=1)
    track_length_m: float = Field(gt=0, le=100)
    thrust: ThrustInput
    cda_m2: float = Field(ge=0, le=0.05)
    crr: float = Field(ge=0, le=1)
    tether_force_n: float = Field(default=0.0, ge=0, le=2)
    rotating_mass_kg: float = Field(
        default=0.0, ge=0, le=0.1, description="wheel spin inertia, sum of I/r^2 over the wheels"
    )
    rho_kg_m3: float = Field(default=RHO_AIR, gt=0.5, lt=1.5)
    input_provenance: Provenance = Field(
        description="weakest provenance among mass, CdA and friction inputs"
    )


class UncertaintyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mass: float = Field(default=0.005, ge=0, lt=0.5)
    cda: float = Field(default=0.05, ge=0, lt=0.5)
    crr: float = Field(default=0.2, ge=0, lt=0.5)
    thrust: float = Field(default=0.05, ge=0, lt=0.5)
    cartridge_mass_half_range_g: float = Field(default=0.0, ge=0, le=5)
    tether_force_scale_n: float = Field(default=0.0, ge=0, le=2)
    expelled_gas_g: float = Field(default=0.0, ge=0, le=20)


class MonteCarloRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    race: RaceSimulationRequest
    uncertainty: UncertaintyInput = UncertaintyInput()
    n: int = Field(default=1000, ge=10, le=5000)
    seed: int = Field(default=0, ge=0)
    trajectory_band: bool = Field(
        default=False, description="return p5/p50/p95 of v(t) on a common 200-point grid"
    )

    @model_validator(mode="after")
    def gas_below_mass(self) -> MonteCarloRequest:
        if self.uncertainty.expelled_gas_g >= self.race.mass_kg * 1000:
            raise ValueError("expelled gas must weigh less than the starting car")
        return self


class Channel(BaseModel):
    name: str
    unit: str
    values: list[float]


class RaceSimulationResponse(BaseModel):
    model: str
    provenance: Literal["predicted"] = "predicted"
    input_provenance: list[Provenance]
    finished: bool
    time_s: float | None
    stop_reason: str
    peak_speed_m_s: float
    time_axis: Channel
    channels: list[Channel]


class Histogram(BaseModel):
    edges_s: list[float]
    counts: list[int]


class TrajectoryBand(BaseModel):
    time_s: list[float]
    p5: list[float]
    p50: list[float]
    p95: list[float]


class MonteCarloResponse(BaseModel):
    provenance: Literal["predicted"] = "predicted"
    n: int
    seed: int
    finish_fraction: float
    mean_s: float | None
    std_s: float | None
    percentiles_s: dict[str, float]
    sensitivity: dict[str, float]
    histogram: Histogram
    trajectory_band: TrajectoryBand | None = None
