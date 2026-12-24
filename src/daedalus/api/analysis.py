"""Analysis endpoints: test planner (T23), beam FEM (T21), racing points
(T15). Thin wrappers; the engineering lives in the modules."""

from __future__ import annotations

from typing import Any, Literal

import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from daedalus import outcome, rivals, structure, testplan
from daedalus.api._shared import safe_dir
from daedalus.dynamics import RHO_AIR, CarParams, ThrustCurve

router = APIRouter(prefix="/v1/analysis", tags=["analysis"])
MAX_SAMPLES = 20_000
PAIRED_SAMPLES = 200  # both cars must finish at every sampled draw for a paired comparison


class Thrust(BaseModel):
    model_config = ConfigDict(extra="forbid")

    t_s: list[float] = Field(min_length=2, max_length=MAX_SAMPLES)
    force_n: list[float] = Field(min_length=2, max_length=MAX_SAMPLES)

    def curve(self) -> ThrustCurve:
        try:
            return ThrustCurve(np.array(self.t_s, dtype=float), np.array(self.force_n, dtype=float))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc


class CarRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mass_kg: float = Field(gt=0, le=1)
    track_length_m: float = Field(gt=0, le=100)
    thrust: Thrust
    cda_m2: float = Field(ge=0, le=0.05)
    crr: float = Field(ge=0, le=1)
    tether_force_n: float = Field(default=0.0, ge=0, le=2)
    rotating_mass_kg: float = Field(default=0.0, ge=0, le=0.1)
    rho_kg_m3: float = Field(default=RHO_AIR, gt=0.5, lt=1.5)


class ConditionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    track_m: float = Field(gt=0, le=100)
    mass_kg: float = Field(gt=0, le=1)


class CoastDownIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    speed_mps: float = Field(gt=0, le=40)
    distance_m: float = Field(gt=0, le=100)
    mass_kg: float = Field(gt=0, le=1)


class TestPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    thrust: Thrust
    cda_m2: float = Field(gt=0, le=0.05)
    crr: float = Field(gt=0, le=1)
    thrust_scale: float = Field(default=1.0, gt=0, le=5)
    rho_kg_m3: float = Field(default=RHO_AIR, gt=0.5, lt=1.5)
    candidates: list[ConditionIn] = Field(min_length=1, max_length=50)
    coast_downs: list[CoastDownIn] = Field(default_factory=list, max_length=20)
    done: list[ConditionIn] = Field(default_factory=list, max_length=500)
    sigma_s: float = Field(default=0.005, gt=0, le=1)
    prior_relative_sd: float = Field(default=0.2, gt=0, le=5)
    budget: int = Field(default=3, ge=1, le=20)
    points_target: ConditionIn | None = None
    points_per_ms: float = Field(default=0, ge=0, le=100)


@router.post("/test-plan")
def test_plan(req: TestPlanRequest) -> dict[str, object]:
    def cond(c: ConditionIn) -> testplan.Condition:
        return testplan.Condition(c.track_m, c.mass_kg)

    try:
        plan = testplan.plan_tests(
            req.thrust.curve(),
            testplan.Nominal(req.cda_m2, req.crr, req.thrust_scale, req.rho_kg_m3),
            [
                *(cond(c) for c in req.candidates),
                *(
                    testplan.CoastDown(c.speed_mps, c.distance_m, c.mass_kg)
                    for c in req.coast_downs
                ),
            ],
            done=[cond(c) for c in req.done],
            sigma_s=req.sigma_s,
            prior_relative_sd=req.prior_relative_sd,
            budget=req.budget,
            points_target=cond(req.points_target) if req.points_target else None,
            points_per_ms=req.points_per_ms,
        )
    except testplan.PlanError as exc:
        raise HTTPException(422, str(exc)) from exc
    return plan.to_mapping()


class SectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["rectangle", "circle", "tube"]
    width_m: float | None = Field(default=None, gt=0, le=1)
    depth_m: float | None = Field(default=None, gt=0, le=1)
    outer_m: float | None = Field(default=None, gt=0, le=1)
    inner_m: float | None = Field(default=None, ge=0, le=1)

    def build(self) -> structure.Section:
        if self.kind == "rectangle" and self.width_m and self.depth_m:
            return structure.Section.rectangle(self.width_m, self.depth_m)
        if self.kind == "circle" and self.outer_m:
            return structure.Section.circle(self.outer_m)
        if self.kind == "tube" and self.outer_m and self.inner_m is not None:
            return structure.Section.tube(self.outer_m, self.inner_m)
        raise HTTPException(422, f"missing dimensions for a {self.kind} section")


class BeamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    length_m: float = Field(gt=0, le=1)
    section: SectionIn
    material: str = Field(description=f"one of {sorted(structure.MATERIALS)}")
    supports: dict[float, Literal["fixed", "pinned"]] = Field(min_length=1)
    point_loads_n: dict[float, float] = Field(default_factory=dict)
    distributed_n_per_m: float = 0.0


@router.get("/beam/materials")
def beam_materials() -> dict[str, object]:
    return {
        "materials": {
            key: {
                "name": m.name,
                "youngs_modulus_gpa": m.youngs_modulus_pa / 1e9,
                "strength_mpa": m.strength_pa / 1e6,
                "source": m.source,
                "note": m.note,
            }
            for key, m in structure.MATERIALS.items()
        },
        "rule_load_tests_kg": structure.RULE_LOAD_TESTS,
    }


@router.post("/beam")
def beam(req: BeamRequest) -> dict[str, object]:
    material = structure.MATERIALS.get(req.material)
    if material is None:
        raise HTTPException(404, f"material {req.material!r} not found")
    try:
        result = structure.solve_beam(
            req.length_m,
            req.section.build(),
            material,
            supports=req.supports,
            point_loads_n=req.point_loads_n,
            distributed_n_per_m=req.distributed_n_per_m,
        )
    except structure.StructureError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {
        **result.to_mapping(),
        "x_mm": (result.x_m * 1000).tolist(),
        "deflection_mm": (result.deflection_m * 1000).tolist(),
    }


class OutcomeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    car_time_s: list[float] = Field(min_length=10, max_length=MAX_SAMPLES)
    reaction_mean_s: float = Field(ge=0, le=2)
    reaction_sd_s: float = Field(ge=0, le=1)
    field: rivals.FieldName | None = Field(
        default=None, description="published field to use instead of explicit rival samples"
    )
    rival_count: int = Field(
        default=rivals.DEFAULT_RIVALS, ge=3, le=500, description="with `field`"
    )
    other_best_total_s: list[float] | None = Field(default=None, min_length=1, max_length=500)
    other_best_car_s: list[float] | None = Field(default=None, min_length=1, max_length=500)
    round_opponents_s: list[list[float]] | None = Field(default=None, min_length=4, max_length=4)
    field_source: outcome.FieldSource | None = None
    reaction_races: int = Field(default=2, ge=1, le=10)
    dnf_probability: float = Field(default=0.0, ge=0, le=1)
    performance_compliant: bool = True
    seed: int = 0

    @model_validator(mode="after")
    def one_field(self) -> OutcomeRequest:
        samples = (
            self.other_best_total_s,
            self.other_best_car_s,
            self.round_opponents_s,
            self.field_source,
        )
        if self.field and any(s is not None for s in samples):
            raise ValueError("give either a published field or explicit rival samples, not both")
        if not self.field and any(s is None for s in samples):
            raise ValueError(
                "without a published field, other_best_total_s, other_best_car_s, "
                "round_opponents_s and field_source are all required"
            )
        return self

    def model(self) -> outcome.FieldModel:
        if self.field:
            return rivals.sample_field(self.rival_count, self.seed)
        return outcome.FieldModel(
            np.array(self.other_best_total_s, dtype=float),
            np.array(self.other_best_car_s, dtype=float),
            tuple(np.array(o, dtype=float) for o in self.round_opponents_s or ()),
            self.field_source or "synthetic",
        )


@router.get("/field")
def published_field() -> dict[str, object]:
    """Percentiles of the best times at the World Finals 2026, with source and caveat."""
    return rivals.describe()


@router.post("/racing-points")
def racing_points(req: OutcomeRequest) -> dict[str, object]:
    try:
        total = outcome.total_time_samples(
            req.car_time_s,
            reaction_mean_s=req.reaction_mean_s,
            reaction_sd_s=req.reaction_sd_s,
            seed=req.seed,
        )
        result = outcome.expected_racing_outcome(
            car_time_s=req.car_time_s,
            total_time_s=total,
            field_model=req.model(),
            reaction_races=req.reaction_races,
            dnf_probability=req.dnf_probability,
            performance_compliant=req.performance_compliant,
            seed=req.seed,
        )
    except outcome.OutcomeInputError as exc:
        raise HTTPException(422, str(exc)) from exc
    body = result.to_mapping()
    if req.field:
        body["assumptions"] = [*result.assumptions, *rivals.ASSUMPTIONS]
    return body


class BreakdownRequest(CarRequest):
    reaction_s: float = Field(default=0.0, ge=0, le=2)


@router.post("/race-breakdown")
def race_breakdown(req: BreakdownRequest) -> dict[str, object]:
    """Race-time budget, tornado and exchange rates (ORDER 4, C19-C21)."""
    from daedalus import raceanalysis

    try:
        car = raceanalysis.Car(
            req.thrust.curve(),
            req.mass_kg,
            req.cda_m2,
            req.crr,
            req.rho_kg_m3,
            req.track_length_m,
            req.tether_force_n,
            req.rotating_mass_kg,
        )
        return {
            "budget_ms": raceanalysis.time_budget(car, reaction_s=req.reaction_s),
            "tornado": raceanalysis.tornado(car),
            "exchange_rates": raceanalysis.exchange_rates(car),
        }
    except raceanalysis.RaceAnalysisError as exc:
        raise HTTPException(422, str(exc)) from exc


class ComparisonCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    design: str
    run: str
    mass_kg: float = Field(gt=0, le=1)


class DesignComparisonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    a: ComparisonCandidate
    b: ComparisonCandidate
    track_length_m: float = Field(gt=0, le=100)
    thrust: Thrust
    crr: float = Field(ge=0, le=1)
    tether_force_n: float = Field(default=0, ge=0, le=2)
    rotating_mass_kg: float = Field(default=0.0, ge=0, le=0.1)
    rho_kg_m3: float = Field(default=RHO_AIR, gt=0.5, lt=1.5)


@router.post("/design-comparison")
def compare_designs(req: DesignComparisonRequest) -> dict[str, object]:
    from daedalus import forge, montecarlo, runs

    if req.a.design == req.b.design or req.a.run == req.b.run:
        raise HTTPException(422, "Select two distinct designs and CFD runs")
    try:
        curve = req.thrust.curve()

        def evaluate(
            candidate: ComparisonCandidate,
        ) -> tuple[dict[str, Any], tuple[object, ...], np.ndarray]:
            design = safe_dir("designs", candidate.design)
            solved = runs.accepted_run(safe_dir("runs", candidate.run))
            if not solved.solved_for(design):
                raise ValueError(
                    f"{candidate.run} does not match {candidate.design}'s CFD surfaces"
                )
            manifest = solved.manifest
            area, cd = solved.area_m2, solved.cd
            checks = forge.check_design(design, forge.RULEBOOK)
            car = CarParams(
                candidate.mass_kg,
                req.track_length_m,
                thrust=curve,
                cda_m2=area * cd,
                crr=req.crr,
                rho_kg_m3=req.rho_kg_m3,
                tether_force_n=req.tether_force_n,
                rotating_mass_kg=req.rotating_mass_kg,
            )
            mc = montecarlo.run(car, montecarlo.Uncertainty(), n=PAIRED_SAMPLES, seed=17)
            if mc.finish_fraction != 1:
                raise ValueError(
                    "A/B needs all paired samples to finish under the shared assumptions"
                )
            geom = manifest["car"]
            config = {key: value for key, value in manifest["config"].items() if key != "n_procs"}
            return (
                {
                    "design": candidate.design,
                    "run": candidate.run,
                    "mass_g": candidate.mass_kg * 1000,
                    "area_cm2": area * 10000,
                    "cd": cd,
                    "cda_cm2": area * cd * 10000,
                    "length_mm": geom["length_m"] * 1000,
                    "width_mm": geom["width_m"] * 1000,
                    "height_mm": geom["height_m"] * 1000,
                    "acceptance": "accepted",
                    "margins_mm": {
                        row.rule_id: row.margin
                        for row in checks
                        if row.unit == "mm"
                        and row.margin is not None
                        and row.state != "manual_review"
                    },
                    "failed_rules": sum(row.state == "fail_cad" for row in checks),
                    "manual_rules": sum(row.state == "manual_review" for row in checks),
                    "p5_s": mc.percentiles_s["p5"],
                    "p50_s": mc.percentiles_s["p50"],
                    "p95_s": mc.percentiles_s["p95"],
                },
                (manifest["template"], config, solved.speed_m_s),
                mc.times_s,
            )

        a, setup_a, time_a = evaluate(req.a)
        b, setup_b, time_b = evaluate(req.b)
        if setup_a != setup_b:
            raise ValueError("Use runs with matching CFD template, settings and inlet speed")
        low, median, high = (
            float(v) for v in np.quantile((time_b - time_a) * 1000, (0.05, 0.5, 0.95))
        )
        winner = "A" if low > 0 else "B" if high < 0 else None
        return {
            "a": a,
            "b": b,
            "delta_ms": [low, median, high],
            "winner": winner,
            "speed_m_s": setup_a[2],
            "samples": PAIRED_SAMPLES,
        }
    except (KeyError, OSError, ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
