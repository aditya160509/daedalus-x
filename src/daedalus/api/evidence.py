"""ATLAS evidence endpoints (T12): newest-first timeline and artifact hash verification."""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field

from daedalus import contracts as c
from daedalus import coverage, predictions
from daedalus.paths import data_root
from daedalus.store import EvidenceStore, MissingReferenceError

router = APIRouter(prefix="/v1/evidence", tags=["evidence"])


@router.get("/records")
def records(
    kind: str | None = None, q: str | None = None, limit: int = Query(200, ge=1, le=1000)
) -> list[dict[str, object]]:
    with EvidenceStore(data_root()) as store:
        broken = set(store.verify_all())
        return [
            {
                "id": rid,
                "kind": k,
                "created_at": t,
                "body": json.loads(body),
                "verified": rid not in broken,
            }
            for rid, k, t, body in store.timeline(limit, kind, q)
        ]


RecordId = Annotated[str, Field(min_length=1, max_length=120)]


class DecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    candidate_ids: list[RecordId] = Field(min_length=2, max_length=20)
    accepted_id: RecordId
    supporting_ids: list[RecordId] = Field(min_length=1, max_length=30)
    rationale: str = Field(min_length=5, max_length=2000)
    reviewer: str = Field(min_length=1, max_length=120)


@router.get("/decisions")
def list_decisions() -> list[c.Decision]:
    with EvidenceStore(data_root()) as store:
        return list(store.records(c.Decision))[-100:][::-1]


@router.post("/decisions", status_code=201)
def save_decision(request: DecisionInput) -> c.Decision:
    candidates = tuple(dict.fromkeys(request.candidate_ids))
    supporting = tuple(dict.fromkeys(request.supporting_ids))
    if len(candidates) < 2 or request.accepted_id not in candidates:
        raise HTTPException(422, "Pick one accepted candidate from at least two distinct records")
    try:
        with EvidenceStore(data_root()) as store:
            return store.add(
                c.Decision(
                    candidate_ids=candidates,
                    accepted_id=request.accepted_id,
                    supporting_ids=supporting,
                    rationale=request.rationale,
                    reviewer=request.reviewer,
                )
            )
    except MissingReferenceError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/verify")
def verify() -> dict[str, object]:
    with EvidenceStore(data_root()) as store:
        broken = store.verify_all()
        return {"ok": not broken, "broken": broken}


@router.get("/coverage")
def coverage_report() -> dict[str, object]:
    """Next actions the store has no record of, tied to the waiting records."""
    with EvidenceStore(data_root()) as store:
        actions = coverage.missing_actions(store)
        return {
            "items": [action.to_mapping() for action in actions],
            "counts": coverage.counts(actions),
        }


@router.get("/lineage")
def lineage(limit: int = Query(500, ge=1, le=2000)) -> dict[str, object]:
    """Read-only graph of actual stored references, parent → dependent record.

    Never synthesize placeholder nodes for references outside the returned window.
    """
    with EvidenceStore(data_root()) as store:
        timeline = store.timeline(limit + 1)
        broken = set(store.verify_all())
        gaps = coverage.coverage_by_entity(store)
        nodes = [
            {
                "id": rid,
                "kind": kind,
                "created_at": stamp,
                "body": json.loads(body),
                "verified": rid not in broken,
                "gaps": [gap.to_mapping() for gap in gaps.get(rid, [])],
            }
            for rid, kind, stamp, body in timeline[:limit]
        ]
        visible = {str(node["id"]) for node in nodes}
        edges: list[dict[str, str]] = []
        outside: set[str] = set()
        missing: set[str] = set()
        for node in nodes:
            for field, value in node["body"].items():
                references: list[str] = []
                if field.endswith("_id") and isinstance(value, str):
                    references = [value]
                elif field.endswith("_ids") and isinstance(value, list):
                    references = [v for v in value if isinstance(v, str)]
                for parent in references:
                    if parent == node["id"]:
                        continue
                    if parent in visible:
                        edges.append(
                            {
                                "id": f"{parent}:{node['id']}:{field}",
                                "source": parent,
                                "target": str(node["id"]),
                                "field": field,
                            }
                        )
                    elif store.exists(parent):
                        outside.add(parent)
                    else:
                        missing.add(parent)
        return {
            "nodes": nodes,
            "edges": list({edge["id"]: edge for edge in edges}.values()),
            "truncated": len(timeline) > limit,
            "outside_window": len(outside),
            "missing_references": sorted(missing),
        }


@router.get("/league")
def prediction_league() -> dict[str, object]:
    """Track record of sealed predictions against the results recorded for them."""
    with EvidenceStore(data_root()) as store:
        table = predictions.league(store)
    return {
        **table,
        "status": "scored" if table["scored"] else "no_scored_predictions",
        "provenance": "measured" if table["scored"] else None,
        "assumptions": [
            "Error is measured minus predicted: a positive bias means the car was slower than "
            "predicted.",
            "Results are typed in by the team when a prediction is scored; only the first result "
            "for each prediction counts.",
            "Every prediction is re-checked against its seal; one with a broken seal is excluded.",
            "With few scored predictions the share inside the interval is only a rough check.",
        ],
    }


@router.get("/ai-log")
def ai_log() -> dict[str, object]:
    """AI Assistance and Verification Log rows from the repository history."""
    from daedalus import ailog

    rows = ailog.entries(data_root().parent)
    return {"rule": "STEM Racing C2.18.3", "count": len(rows), "rows": rows}


@router.get("/ai-log.csv", response_class=PlainTextResponse)
def ai_log_csv() -> PlainTextResponse:
    from daedalus import ailog

    return PlainTextResponse(
        ailog.to_csv(ailog.entries(data_root().parent)),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="ai-assistance-log.csv"'},
    )
