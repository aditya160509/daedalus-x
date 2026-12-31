"""Validated asynchronous job API. Solvers never execute inside the API process."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from daedalus import jobs
from daedalus.contracts import JobState
from daedalus.jobspecs import JobRequest

router = APIRouter(prefix="/v1/jobs", tags=["jobs"])


def queue() -> jobs.JobQueue:
    return jobs.JobQueue(jobs.data_root())


@router.post("", status_code=202)
def submit(req: JobRequest) -> dict[str, object]:
    try:
        return queue().submit(req.kind, req.params.model_dump(mode="json")).public()
    except FileExistsError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("")
def list_jobs(state: JobState | None = None) -> list[dict[str, object]]:
    store = queue()
    store.recover()  # a solver that was killed must not look busy for ever
    return [job.public() for job in store.list(state)]


@router.get("/{job_id}")
def get_job(job_id: str) -> dict[str, object]:
    try:
        return queue().get(job_id).public()
    except KeyError as exc:
        raise HTTPException(404, "job not found") from exc


@router.post("/{job_id}/start", status_code=202)
def start_job(job_id: str) -> dict[str, object]:
    try:
        return queue().start(job_id).public()
    except KeyError as exc:
        raise HTTPException(404, "job not found") from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/{job_id}/cancel")
def cancel_job(job_id: str) -> dict[str, object]:
    try:
        return queue().cancel(job_id).public()
    except KeyError as exc:
        raise HTTPException(404, "job not found") from exc


@router.get("/{job_id}/log")
def job_log(job_id: str, offset: Annotated[int, Query(ge=0)] = 0) -> dict[str, object]:
    try:
        return queue().log(job_id, offset)
    except KeyError as exc:
        raise HTTPException(404, "job not found") from exc
    except ValueError as exc:
        raise HTTPException(416, str(exc)) from exc
