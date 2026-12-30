"""ORACLE endpoints (T10): campaign state, aero map, next-best run, benchmark."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Any, Literal

import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from daedalus import contracts as c
from daedalus import geometry, nominal, oracle, pointsplan, rivals, runs
from daedalus.api._shared import safe_dir
from daedalus.contracts import Provenance
from daedalus.oracle_benchmark import BenchmarkSpec
from daedalus.paths import data_root
from daedalus.store import PROJECT_ID, EvidenceStore

router = APIRouter(prefix="/v1/oracle", tags=["oracle"])

MAP_N = 25


def race_time(cda: np.ndarray) -> np.ndarray:
    """Race time of the nominal car at each drag area."""
    return pointsplan.nominal_times(cda, pointsplan.no_noise(len(cda)))


def _benchmark() -> dict[str, list[float]] | None:
    """Compatibility summary from completed evidence; never run a benchmark on page load."""
    from daedalus import benchmark_campaign, jobs
    from daedalus.contracts import JobState
    from daedalus.store import IntegrityError

    for job in jobs.JobQueue(data_root()).list(JobState.SUCCEEDED):
        if job.kind != "oracle_benchmark":
            continue
        try:
            result = benchmark_campaign.detail(data_root(), job)["result"]
            if isinstance(result, dict):
                methods = {m["id"]: m["mean_cda_m2"] for m in result["methods"]}
                return {"gp": methods["gp_ei"], "lhs": methods["lhs"]}
        except (ValueError, OSError, KeyError, IntegrityError):
            continue
    return None


@router.get("/state")
def state() -> dict[str, object]:
    obs = oracle.Campaign(data_root()).load()
    x = np.array([o.params for o in obs])
    y = np.array([o.cda_m2 for o in obs])
    u, ei, gp = oracle.next_best(x, y, candidate_filter=oracle.study_feasible)
    best_i = int(np.argmin(y))
    mean, sd = gp.predict(u[None, :])

    g = np.linspace(0, 1, MAP_N)
    grid = np.tile(x[best_i], (MAP_N * MAP_N, 1))
    grid[:, 0], grid[:, 1] = np.repeat(g, MAP_N), np.tile(g, MAP_N)
    map_mean, map_sd = gp.predict(grid)

    times = race_time(np.array([y[best_i], mean[0]]))
    names = [v.name for v in oracle.VARIABLES]
    return {
        "variables": [vars(v) for v in oracle.VARIABLES],
        "observations": [
            {
                "params": dict(
                    zip(names, oracle.to_physical(np.array(o.params)).tolist(), strict=True)
                ),
                "unit": list(o.params),
                "cda_m2": o.cda_m2,
                "provenance": o.provenance,
            }
            for o in obs
        ],
        "best": {"index": best_i, "cda_m2": float(y[best_i]), "race_time_s": float(times[0])},
        "next": {
            "params": dict(zip(names, oracle.to_physical(u).tolist(), strict=True)),
            "unit": u.tolist(),
            "expected_improvement_m2": ei,
            "shortest_length_scale_variable": names[int(np.argmin(gp.log_ls))],
            "cda_m2": float(mean[0]),
            "cda_sd_m2": float(sd[0]),
            "race_time_s": float(times[1]),
        },
        "aero_map": {
            "x": names[0],
            "y": names[1],
            "axis": g.tolist(),
            "cda_m2": map_mean.reshape(MAP_N, MAP_N).tolist(),
            "cda_sd_m2": map_sd.reshape(MAP_N, MAP_N).tolist(),
        },
        "benchmark": _benchmark(),
        "provenance": obs[0].provenance,
    }


class ObservationIn(BaseModel):
    """Names the evidence; the drag area and parameters are read from it, never typed in."""

    model_config = ConfigDict(extra="forbid")
    design: str
    run: str


@router.get("/pareto")
def pareto_front() -> dict[str, object]:
    obs = oracle.Campaign(data_root()).load()
    gp = oracle.GP(np.array([o.params for o in obs]), np.array([o.cda_m2 for o in obs]))
    front = oracle.pareto(gp)
    names = [v.name for v in oracle.VARIABLES]
    p50, p90 = robust_times(front["cda_m2"], front["cda_sd_m2"])
    best = int(np.nanargmin(p90))
    chord = [v.name for v in oracle.VARIABLES].index("rear_wing_chord")
    chords = oracle.to_physical(front["unit"])[:, chord]
    # How far inside the 15 to 25 mm rear-wing chord rule each design sits.
    margin = np.minimum(chords - 15.0, 25.0 - chords)
    mass = pointsplan.candidate_mass(front["unit"], FOAM_DENSITY) * 1000
    return {
        "objectives": ["cda_m2", "cda_sd_m2"],
        "points": [
            {
                "params": dict(zip(names, oracle.to_physical(u).tolist(), strict=True)),
                "cda_m2": float(m),
                "cda_sd_m2": float(s),
                "race_p50_s": float(a),
                "race_p90_s": float(b),
                "mass_g": float(g),
                "rule_margin_mm": float(r),
            }
            for u, m, s, a, b, g, r in zip(
                front["unit"],
                front["cda_m2"],
                front["cda_sd_m2"],
                p50,
                p90,
                mass,
                margin,
                strict=True,
            )
        ],
        "robust_index": best,
        "race_spread": nominal.RUN_SPREAD,
        "provenance": "predicted",
    }


ROBUST_N = 400
FOAM_DENSITY = 163.0  # kg/m3, a typical model-block figure: assumed until the block is weighed
POINTS_FIELDS = 4  # sampled rival fields, so one lucky draw does not set the picks


def robust_times(cda: np.ndarray, cda_sd: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Median and 90th-percentile race time per design under GP and race-day uncertainty."""
    rng = np.random.default_rng(7)
    n, k = len(cda), ROBUST_N
    c = np.clip(np.repeat(cda, k) + rng.standard_normal(n * k) * np.repeat(cda_sd, k), 1e-5, None)
    times = pointsplan.nominal_times(c, pointsplan.run_noise(n * k, rng)).reshape(n, k)
    return np.nanpercentile(times, 50, axis=1), np.nanpercentile(times, 90, axis=1)


class PointsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    candidates: int = Field(default=200, ge=10, le=400)
    rival_count: int = Field(default=rivals.DEFAULT_RIVALS, ge=3, le=500)
    reaction_mean_s: float = Field(default=nominal.REACTION_MEAN_S, ge=0, le=2)
    reaction_sd_s: float = Field(default=nominal.REACTION_SD_S, ge=0, le=1)
    manufacturing_sigma_mm: float = Field(default=nominal.MANUFACTURING_SIGMA_MM, gt=0, le=10)
    body_density_kg_m3: float | None = Field(
        default=None, gt=0, le=2000, description="weighed block density; mass is fixed without it"
    )
    seed: int = Field(default=0, ge=0)


def _pick(pick: pointsplan.Pick) -> dict[str, object]:
    names = [v.name for v in oracle.VARIABLES]
    values = oracle.to_physical(np.array(pick.unit)).tolist()
    return {
        "id": f"design-{pick.index + 1}",
        "params": dict(zip(names, values, strict=True)),
        **{key: value for key, value in vars(pick).items() if key != "index"},
    }


def _decision(plan: pointsplan.Plan) -> dict[str, object]:
    gain = plan.gain
    drag, chosen = (f"design-{p.index + 1}" for p in (plan.lowest_drag, plan.recommended))
    if gain.same_design:
        text = f"Lowest drag and most expected points both pick {drag}, so there is no trade-off."
    else:
        text = (
            f"Lowest drag picks {drag}, we picked {chosen}, worth {gain.points:+.1f} points "
            f"(95% interval {gain.low95:+.1f} to {gain.high95:+.1f})."
        )
        if not gain.distinguishable:
            text += " The interval includes zero, so the two designs cannot be told apart yet."
    return {
        "lowest_drag_id": drag,
        "picked_id": chosen,
        **vars(gain),
        "distinguishable": gain.distinguishable,
        "summary": text,
    }


@router.post("/points")
def points_aware(req: PointsRequest) -> dict[str, object]:
    """Pick by expected racing points, and say what that is worth against lowest drag."""
    obs = oracle.Campaign(data_root()).load()
    gp = oracle.GP(np.array([o.params for o in obs]), np.array([o.cda_m2 for o in obs]))
    # The study bounds keep half of the unit cube, so draw enough to fill the request.
    pool = oracle.candidates(4 * req.candidates, seed=req.seed)
    units = pool[oracle.study_feasible(pool)][: req.candidates]
    try:
        plan = pointsplan.plan(
            gp,
            units,
            [rivals.sample_field(req.rival_count, req.seed + k) for k in range(POINTS_FIELDS)],
            reaction_mean_s=req.reaction_mean_s,
            reaction_sd_s=req.reaction_sd_s,
            sigma_mm=req.manufacturing_sigma_mm,
            density_kg_m3=req.body_density_kg_m3,
            seed=req.seed,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    synthetic = sum(o.provenance == Provenance.SYNTHETIC for o in obs)
    return {
        "fastest": _pick(plan.fastest),
        "safest": _pick(plan.safest),
        "recommended": _pick(plan.recommended),
        "lowest_drag": _pick(plan.lowest_drag),
        "decision": _decision(plan),
        "candidates": len(units),
        "observations": {"total": len(obs), "synthetic": synthetic},
        "field": rivals.WORLD_FINALS_2026,
        "provenance": "synthetic" if synthetic else "predicted",
        "assumptions": [
            f"{synthetic} of {len(obs)} drag-area observations are synthetic stand-ins, not CFD or "
            "tunnel results, so the picks show the method, not a design to build."
            if synthetic
            else "Drag areas come from the campaign's non-synthetic observations.",
            f"Mass uses the study shape's volume at {req.body_density_kg_m3:g} kg/m³ around the "
            "nominal mass, never below the 50 g minimum plus cartridge."
            if req.body_density_kg_m3
            else "Mass is held at nominal for every design because the body density is not known. "
            "The variables do change body volume, so give body_density_kg_m3 to include it.",
            "Rule risk covers the rear-wing chord only, the one rule the variables move close to "
            f"its limits, at an assumed manufacturing sigma of {req.manufacturing_sigma_mm:g} mm. "
            "The other rules need the built CAD.",
            "Expected penalties are subtracted from the points and their percentiles alike.",
            "The points interval covers drag-area uncertainty and the sampled rival field; the "
            "thrust, mass, friction and scoring assumptions are not part of it.",
            "Safest means the highest average over the worst tenth of outcomes.",
            *nominal.ASSUMPTIONS,
            *rivals.ASSUMPTIONS,
        ],
    }


@router.post("/observations", status_code=201)
def add_observation(body: ObservationIn) -> dict[str, int]:
    snapshot, solved = _solved_candidate(body.design, body.run)
    try:
        obs = oracle.Campaign(data_root()).add(
            oracle.Observation(
                tuple(snapshot["unit"]), solved.cda_m2, Provenance.SIMULATED.value, body.run
            )
        )
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"accepted": len(obs), "needed": oracle.MIN_ACCEPTED}


@lru_cache(maxsize=8)
def _sensitivity(body: str, method: Literal["sobol", "morris"]) -> dict[str, object]:
    import json

    from daedalus import sensitivity

    observations = json.loads(body)
    gp = oracle.GP(
        np.array([o["params"] for o in observations]), np.array([o["cda_m2"] for o in observations])
    )
    result = sensitivity.analyze(
        lambda x: gp.predict(x)[0], [v.name for v in oracle.VARIABLES], method=method
    )
    result["gp"] = gp.diagnostics()
    result["observations"] = len(observations)
    result["provenance"] = observations[0]["provenance"]
    return result


@router.get("/sensitivity")
def sensitivity_analysis(method: Literal["sobol", "morris"] = "sobol") -> dict[str, object]:
    import json
    from dataclasses import asdict

    from fastapi import HTTPException

    body = json.dumps([asdict(o) for o in oracle.Campaign(data_root()).load()], sort_keys=True)
    try:
        return _sensitivity(body, method)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


class BuildNextIn(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    baseline: str = Field(pattern=r"^[a-z0-9_]{3,64}$")
    unit: list[Annotated[float, Field(ge=0, le=1)]] = Field(
        min_length=oracle.DIM, max_length=oracle.DIM
    )


@router.post("/build-next", status_code=201)
def build_next(body: BuildNextIn) -> dict[str, object]:
    """Build the selected recommendation as an estimated study, never a certified car."""
    from fastapi import HTTPException

    from daedalus import design_loop, forge
    from daedalus.store import PROJECT_ID

    baseline = safe_dir("designs", body.baseline)
    try:
        return design_loop.build(
            data_root(), baseline, tuple(body.unit), forge.RULEBOOK, project_id=PROJECT_ID
        )
    except design_loop.BuildBusyError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (ValueError, OSError, geometry.GeometryError) as exc:
        raise HTTPException(422, f"Study build failed: {exc}") from exc


@router.post("/benchmarks", status_code=202)
def submit_benchmark(body: BenchmarkSpec) -> dict[str, object]:
    from daedalus import benchmark_campaign

    return benchmark_campaign.register(data_root(), body, PROJECT_ID)


@router.get("/benchmarks")
def list_benchmarks() -> list[dict[str, object]]:
    from daedalus import jobs

    return [
        job.public() for job in jobs.JobQueue(data_root()).list() if job.kind == "oracle_benchmark"
    ]


@router.get("/benchmarks/{job_id}")
def get_benchmark(job_id: str) -> dict[str, object]:
    from fastapi import HTTPException

    from daedalus import benchmark_campaign, jobs
    from daedalus.store import IntegrityError

    try:
        return benchmark_campaign.detail(data_root(), jobs.JobQueue(data_root()).get(job_id))
    except KeyError as exc:
        raise HTTPException(404, "Benchmark or evidence not found") from exc
    except (ValueError, OSError, IntegrityError) as exc:
        raise HTTPException(409, str(exc)) from exc


@lru_cache(maxsize=4)
def _diagnostics(snapshot: str) -> dict[str, object]:
    import json

    from daedalus.oracle_diagnostics import leave_one_out

    return leave_one_out(
        [
            oracle.Observation(tuple(row["params"]), row["cda_m2"], row["provenance"], row["run"])
            for row in json.loads(snapshot)
        ]
    )


@router.get("/diagnostics")
def diagnostics() -> dict[str, object]:
    import json
    from dataclasses import asdict

    from fastapi import HTTPException

    snapshot = json.dumps(
        [asdict(row) for row in oracle.Campaign(data_root()).load()], sort_keys=True
    )
    try:
        return _diagnostics(snapshot)
    except (ValueError, np.linalg.LinAlgError) as exc:
        raise HTTPException(409, str(exc)) from exc


UnitPoint = Annotated[
    list[Annotated[float, Field(ge=0, le=1)]],
    Field(min_length=oracle.DIM, max_length=oracle.DIM),
]


class AcquisitionDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)
    action: Literal["proceed", "edit", "veto"]
    unit: UnitPoint
    edited_unit: UnitPoint | None = None
    reason: str = Field(min_length=3, max_length=400)

    @model_validator(mode="after")
    def validate_edit(self) -> AcquisitionDecision:
        if (self.action == "edit") != (self.edited_unit is not None):
            raise ValueError("Supply revised parameters only for an edit")
        if self.edited_unit is not None and (
            self.edited_unit == self.unit
            or not oracle.study_feasible(np.asarray(self.edited_unit))[0]
        ):
            raise ValueError("Edit must change a parameter and stay within the study bounds")
        return self


@router.get("/acquisition")
def acquisition_history() -> list[dict[str, object]]:
    with EvidenceStore(data_root()) as store:
        records = [a for a in store.records(c.Artifact) if a.kind == "oracle_acquisition"][-100:]
        return [
            {
                **json.loads(store.read_artifact(a.artifact_id)),
                "id": a.artifact_id,
                "created_at": a.created_at.isoformat(),
            }
            for a in records
        ]


@router.post("/acquisition", status_code=201)
def record_acquisition(decision: AcquisitionDecision) -> dict[str, str]:

    root = data_root()
    obs = oracle.Campaign(root).load()
    record = {
        **decision.model_dump(),
        "campaign_observations": len(obs),
        **oracle.forecast(obs, tuple(decision.unit)),
    }
    with EvidenceStore(root) as store:
        if not store.exists(PROJECT_ID):
            raise HTTPException(409, "Import a project design before recording a decision")
        artifact = store.put_artifact(
            json.dumps(record, allow_nan=False).encode(),
            kind="oracle_acquisition",
            source_entity_id=PROJECT_ID,
            provenance=c.Provenance.ESTIMATED,
        )
        return {"id": artifact.artifact_id}


@router.get("/candidate-forecasts")
def candidate_forecasts() -> list[str]:
    with EvidenceStore(data_root()) as store:
        records = [a for a in store.records(c.Artifact) if a.kind == "oracle_candidate"][-100:]
        return [
            a.source_entity_id
            for a in reversed(records)
            if "forecast" in json.loads(store.read_artifact(a.artifact_id))
        ]


def _solved_candidate(design: str, run: str) -> tuple[dict[str, Any], runs.AcceptedRun]:
    """An ORACLE candidate and the accepted run that solved exactly its surfaces."""
    safe_dir("designs", design)
    case = safe_dir("runs", run)
    with EvidenceStore(data_root()) as store:
        record = next(
            (
                a
                for a in store.records(c.Artifact)
                if a.kind == "oracle_candidate" and a.source_entity_id == design
            ),
            None,
        )
        if record is None:
            raise HTTPException(404, "No candidate forecast")
        snapshot: dict[str, Any] = json.loads(store.read_artifact(record.artifact_id))
    try:
        solved = runs.accepted_run(case)
        if (
            not snapshot.get("surface_hashes")
            or snapshot["surface_hashes"] != solved.surface_hashes
        ):
            raise ValueError("Candidate and run do not share identical CFD surface hashes")
    except (ValueError, OSError, KeyError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    return snapshot, solved


@router.get("/candidate-score")
def candidate_score(design: str, run: str) -> dict[str, object]:
    snapshot, solved = _solved_candidate(design, run)
    forecast = snapshot.get("forecast")
    if not forecast:
        raise HTTPException(404, "Candidate was built before prospective forecasts were captured")
    return {
        **forecast,
        "actual_cda_m2": solved.cda_m2,
        "speed_m_s": solved.speed_m_s,
        "design": design,
        "run": run,
    }
