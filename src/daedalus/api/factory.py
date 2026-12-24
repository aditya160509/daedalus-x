"""Design factory (item 175): the latest morning report and the next batch. Solves run on GitHub."""

from __future__ import annotations

import json
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query

from daedalus import factory, reshape
from daedalus.api._shared import safe_dir
from daedalus.paths import data_root

router = APIRouter(prefix="/v1/factory", tags=["factory"])


@router.get("/report")
def report() -> dict[str, Any]:
    result = factory.latest(data_root())
    if result is None:
        raise HTTPException(404, "No batch yet: plan one, solve it on GitHub, then install it")
    return result


@router.get("/plan")
def plan(
    baseline: str, count: Annotated[int, Query(ge=1, le=factory.MAX_VARIANTS)] = 18, seed: int = 0
) -> dict[str, Any]:
    """The next batch and the command that starts it. Starting it stays with the engineer."""
    safe_dir("designs", baseline)
    batch = factory.plan(data_root(), baseline, count, seed)
    units = json.dumps(batch.units, separators=(",", ":"))
    return {
        "source": batch.source,
        "accepted_runs": batch.accepted_runs,
        "needed_runs": len(reshape.KNOBS) + 1,
        "command": f"gh workflow run factory.yml -f design={baseline} -f units='{units}'",
    }
