"""Black box (item 174): thrust, drag and friction from one accelerometer run."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from daedalus import blackbox, nominal
from daedalus import contracts as c
from daedalus.dynamics import RHO_AIR
from daedalus.paths import data_root
from daedalus.store import PROJECT_ID, EvidenceStore, ensure_project

router = APIRouter(prefix="/v1/blackbox", tags=["blackbox"])


class SetupInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mass_kg: float = Field(gt=0, le=1, description="car, sensor and full cartridge")
    sensor_range_g: float = Field(gt=0, le=2000)
    gas_kg: float = Field(default=0.0, ge=0, le=0.02)
    rotating_mass_kg: float = Field(default=0.0, ge=0, le=0.1)
    rho_kg_m3: float = Field(default=RHO_AIR, gt=0.5, lt=1.5)
    track_length_m: float = Field(default=nominal.RACE.track_length_m, gt=0, le=100)
    burn_s: float = Field(default=0.45, ge=0.05, le=2)
    run_time_s: float | None = Field(default=None, gt=0, le=10)


class SeparateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    csv: str = Field(min_length=1, max_length=5_000_000)
    setup: SetupInput


class SimulateRequest(BaseModel):
    """A made-up run of the nominal car, to try the method before a sensor exists."""

    model_config = ConfigDict(extra="forbid")

    vibration_g: float = Field(default=0.5, ge=0, le=20)
    sensor_range_g: float = Field(default=200.0, ge=2, le=2000)
    seed: int = Field(default=0, ge=0, le=1_000_000)


def _separate(run: blackbox.Recording, setup: blackbox.Setup, *, synthetic: bool) -> dict[str, Any]:
    try:
        return blackbox.separate(run, setup, synthetic=synthetic)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/separate")
def separate(request: SeparateRequest) -> dict[str, Any]:
    try:
        run = blackbox.read_csv(request.csv)
        setup = blackbox.Setup(**request.setup.model_dump())
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    result = _separate(run, setup, synthetic=False)
    with EvidenceStore(data_root()) as store:
        ensure_project(store)
        source = store.put_artifact(
            request.model_dump_json().encode(),
            kind="blackbox_recording",
            source_entity_id=PROJECT_ID,
            provenance=c.Provenance.ESTIMATED,
            warnings=("User-supplied recording; the sensor is not independently verified",),
        )
        artifact = store.put_artifact(
            json.dumps(result, allow_nan=False).encode(),
            kind="blackbox_separation",
            source_entity_id=source.artifact_id,
            provenance=c.Provenance.ESTIMATED,
        )
    return {**result, "truth": None, "result_artifact_id": artifact.artifact_id}


@router.post("/simulate")
def simulate(request: SimulateRequest) -> dict[str, Any]:
    """Synthetic run, separated again, next to the values that made it. Nothing is stored."""
    car = nominal.CAR
    run, run_time = blackbox.simulated_run(
        car,
        vibration_g=request.vibration_g,
        sensor_range_g=request.sensor_range_g,
        seed=request.seed,
    )
    setup = blackbox.Setup(car.mass_kg, request.sensor_range_g, track_length_m=car.track_length_m)
    result = _separate(run, replace(setup, run_time_s=run_time), synthetic=True)
    return {**result, "truth": blackbox.truth(car), "result_artifact_id": None}
