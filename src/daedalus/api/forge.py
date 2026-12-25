"""FORGE endpoints (T11): rule checks for a design, CAD-only until inspected."""

from __future__ import annotations

import math
from dataclasses import asdict
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from daedalus import contracts as c
from daedalus import forge, forge_class, forge_probability, offload
from daedalus.paths import data_root
from daedalus.store import EvidenceStore, StoreError

router = APIRouter(prefix="/v1/forge", tags=["forge"])


def _rulebook_path(name: str) -> Path:
    if name not in forge.RULEBOOKS:
        raise HTTPException(
            404, f"rulebook {name!r} not found; choose from {sorted(forge.RULEBOOKS)}"
        )
    return forge.RULEBOOKS[name]


def _design_dir(design: str) -> Path:
    if "/" in design or ".." in design or "\\" in design:
        raise HTTPException(404, f"design {design!r} not found")
    design_dir = data_root() / "designs" / design
    if not (design_dir / "geometry.json").is_file():
        raise HTTPException(404, f"design {design!r} not found")
    return design_dir


@router.get("/checks")
def checks(design: str, rulebook: str = forge.DEFAULT_RULEBOOK) -> dict[str, object]:
    path = _rulebook_path(rulebook)
    design_dir = _design_dir(design)
    book = forge.load_rulebook(path)
    results = forge.check_design(design_dir, path)
    return {
        "revision": book["revision"],
        "rulebook": rulebook,
        "is_reference_only": book["is_reference_only"],
        "checks": [asdict(c) for c in results],
        "points_at_risk": asdict(forge.points_at_risk(results)),
    }


@router.get("/changes")
def changes(design: str, season: str, since: str = forge.DEFAULT_RULEBOOK) -> dict[str, object]:
    """What a new season changes, and what each change does to this car."""
    folder = _design_dir(design)
    before, after = (
        {c.rule_id: c for c in forge.check_design(folder, _rulebook_path(name))}
        for name in (since, season)
    )
    rows = []
    for rule_id in [*after, *(before.keys() - after.keys())]:
        old, new = before.get(rule_id), after.get(rule_id)
        if old and new and (old.min, old.max, old.name) == (new.min, new.max, new.name):
            continue
        rows.append({"rule_id": rule_id, "old": old and asdict(old), "new": new and asdict(new)})
    return {"season": season, "since": since, "rows": rows}


@router.get("/frontier")
def frontier(design: str, rulebook: str = forge.DEFAULT_RULEBOOK) -> dict[str, object]:
    """T29: measured rules ranked by headroom to the nearest limit, tightest first."""
    path = _rulebook_path(rulebook)
    results = forge.check_design(_design_dir(design), path)
    return {"rows": [asdict(r) for r in forge.frontier(results)]}


@router.get("/classes")
def classes(
    design: str,
    rulebook: str = forge.DEFAULT_RULEBOOK,
    guard_mm: float = forge_class.DEFAULT_GUARD_BAND["mm"],
    sigma_mm: float = 0.05,
    cars: int = forge_class.CARS_JUDGED,
) -> dict[str, object]:
    """Class-aware view: points by class, rectification, award eligibility and guard band."""
    path = _rulebook_path(rulebook)
    book = forge.load_rulebook(path)
    results = forge.check_design(_design_dir(design), path)
    guard = {**forge_class.DEFAULT_GUARD_BAND, "mm": guard_mm}
    try:
        summary = forge_class.class_summary(results, guard_band=guard, cars=cars)
    except forge_class.ForgeClassError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        risk: dict[str, object] | None = forge_class.class_risk(
            results, sigma_mm=sigma_mm, guard_band=guard, cars=cars
        ).to_mapping()
    except forge_class.ForgeClassError as exc:
        if "no rule has a CAD value" not in str(exc):
            raise HTTPException(422, str(exc)) from exc
        risk = None  # nothing measurable yet: the summary still lists every rule for review
    return {
        "design": design,
        "rulebook": rulebook,
        "revision": book["revision"],
        "provenance": "estimated",
        "summary": summary.to_mapping(),
        "risk": risk,
    }


@router.post("/measure")
def measure(design: str) -> dict[str, object]:
    """Derive CAD features without modifying the immutable imported geometry."""
    from daedalus.api.cad import _source_step

    directory = _design_dir(design)
    source = _source_step(directory)
    if source is None:
        raise HTTPException(409, "Original STEP source is unavailable; import it in Design Studio")
    try:
        features = offload.call("daedalus.forge_features:measure_design", directory, source)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"design": design, "parts_measured": len(features)}


class ProbabilityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    design: str = Field(min_length=1, max_length=120)
    rulebook: str = Field(default=forge.DEFAULT_RULEBOOK, max_length=120)
    sigma_mm: float = Field(gt=0, le=10)
    rule_sigmas: dict[str, float] = Field(default_factory=dict, max_length=200)
    samples: int = Field(default=forge_probability.DEFAULT_SAMPLES, ge=1_000, le=100_000)


@router.post("/pass-probability")
def pass_probability(request: ProbabilityRequest) -> dict[str, object]:
    """T20: P(pass) and expected points lost under a declared manufacturing sigma."""
    path = _rulebook_path(request.rulebook)
    book = forge.load_rulebook(path)
    checks = forge.check_design(_design_dir(request.design), path)
    try:
        result = forge_probability.manufacturing_risk(
            checks,
            sigma_mm=request.sigma_mm,
            rule_sigmas=request.rule_sigmas,
            samples=request.samples,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {
        "design": request.design,
        "rulebook": request.rulebook,
        "revision": book["revision"],
        **asdict(result),
    }


class BuildRegistration(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    batch: str = Field(min_length=1, max_length=100)
    route: str = Field(min_length=1, max_length=100)


class InspectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)
    build_id: str = Field(min_length=1, max_length=100)
    rule_id: str = Field(min_length=1, max_length=100)
    physical_part: str = Field(min_length=1, max_length=100)
    operator: str = Field(min_length=1, max_length=100)
    instrument: str = Field(min_length=1, max_length=100)
    unit: str = Field(min_length=1, max_length=30)
    readings: list[float] = Field(min_length=1, max_length=30)
    verdict: Literal["pass_measured", "fail_measured", "manual_review"]


@router.get("/physical-builds")
def physical_builds(design: str) -> list[c.PhysicalBuild]:
    _design_dir(design)
    with EvidenceStore(data_root()) as store:
        return [item for item in store.records(c.PhysicalBuild) if item.design_id == design]


@router.post("/physical-builds", status_code=201)
def register_physical_build(design: str, data: BuildRegistration) -> c.PhysicalBuild:
    _design_dir(design)
    with EvidenceStore(data_root()) as store:
        try:
            store.get(design, c.Design)
        except (KeyError, StoreError) as exc:
            raise HTTPException(
                409, "Import the design in Design Studio to register its physical builds"
            ) from exc
        return store.add(
            c.PhysicalBuild(
                design_id=design, build_batch=data.batch, manufacturing_route=data.route
            )
        )


@router.get("/inspections")
def inspections(design: str) -> list[c.Inspection]:
    _design_dir(design)
    with EvidenceStore(data_root()) as store:
        return [item for item in store.records(c.Inspection) if item.design_id == design][-100:][
            ::-1
        ]


@router.post("/inspections", status_code=201)
def record_inspection(
    design: str, data: InspectionInput, rulebook: str = forge.DEFAULT_RULEBOOK
) -> c.Inspection:
    path = _rulebook_path(rulebook)
    rules = forge.check_design(_design_dir(design), path)
    rule = next((r for r in rules if r.rule_id == data.rule_id), None)
    if rule is None or (rule.unit and rule.unit != data.unit):
        raise HTTPException(422, "Choose a rule and record readings in its declared unit")
    if not all(math.isfinite(value) for value in data.readings):
        raise HTTPException(422, "Readings must be finite")
    with EvidenceStore(data_root()) as store:
        try:
            build = store.get(data.build_id, c.PhysicalBuild)
        except (KeyError, StoreError) as exc:
            raise HTTPException(404, "Physical build not found") from exc
        if build.design_id != design:
            raise HTTPException(422, "Physical build belongs to a different design")
        return store.add(
            c.Inspection(
                build_id=build.build_id,
                design_id=design,
                rule_id=None,
                rule_clause=rule.rule_id,
                rule_revision=str(forge.load_rulebook(path)["revision"]),
                instrument=data.instrument,
                operator=data.operator,
                raw_readings=tuple(c.Quantity(value=v, unit=data.unit) for v in data.readings),
                verdict=c.ComplianceState(data.verdict),
                physical_part=data.physical_part,
                rulebook=rulebook,
            )
        )
