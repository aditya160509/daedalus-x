"""Real Formula 1 telemetry: sessions, laps laid over each other, and races."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from daedalus import f1data

router = APIRouter(prefix="/v1/f1", tags=["f1"])
FIRST_YEAR = 2023  # OpenF1 starts here
MAX_SAMPLES = 4000


def _answer[T](work: Callable[[], T]) -> T:
    try:
        return work()
    except f1data.F1DataError as error:
        raise HTTPException(503, str(error)) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.get("/sessions")
def sessions(year: int) -> list[dict[str, Any]]:
    if not FIRST_YEAR <= year <= datetime.now(UTC).year:
        raise HTTPException(422, f"telemetry starts in {FIRST_YEAR}")
    return _answer(lambda: f1data.sessions(year))


@router.get("/sessions/{key}")
def session(key: int) -> dict[str, Any]:
    return _answer(lambda: f1data.session(key))


@router.get("/sessions/{key}/race")
def race(key: int) -> dict[str, Any]:
    return _answer(lambda: f1data.race(key))


class DrivenLap(BaseModel):
    """A lap recorded by our race game."""

    model_config = ConfigDict(extra="ignore")
    lapTime: float = Field(gt=20, lt=1200)  # noqa: N815 - the game's own field name
    s: list[float] = Field(max_length=MAX_SAMPLES)
    t: list[float] = Field(max_length=MAX_SAMPLES)
    speed: list[float] = Field(max_length=MAX_SAMPLES)
    throttle: list[float] = Field(max_length=MAX_SAMPLES)
    brake: list[float] = Field(max_length=MAX_SAMPLES)
    gear: list[float] = Field(max_length=MAX_SAMPLES)


class LapPick(BaseModel):
    model_config = ConfigDict(extra="forbid")
    driver: int = Field(ge=0, le=999)
    lap: int = Field(ge=1, le=200)


class CompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_key: int
    laps: list[LapPick] = Field(min_length=1, max_length=4)
    driven: DrivenLap | None = None


@router.post("/compare")
def compare(request: CompareRequest) -> dict[str, Any]:
    """Up to four real laps, and one of ours, laid over the first."""

    def work() -> dict[str, Any]:
        circuit = f1data.session(request.session_key)["circuit"]
        traces = [f1data.lap_trace(request.session_key, p.driver, p.lap) for p in request.laps]
        if request.driven:
            traces.append(f1data.driven_trace(request.driven.model_dump(), traces[0]))
        return {
            "circuit": circuit,
            "traces": traces,
            "provenance": "measured",
            **f1data.compare(circuit, traces),
        }

    return _answer(work)
