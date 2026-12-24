"""Every durable job kind: what it accepts, what it needs on disk, and how it runs.

The queue, the worker and the HTTP API all read this registry, so a kind is added or
changed here once. Request shapes are already validated here before anything is stored.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

from daedalus import montecarlo, snapshots
from daedalus.contracts import LocalJob
from daedalus.paths import NEW_ITEM_ID
from daedalus.race_models import MonteCarloRequest

ItemId = Annotated[str, Field(pattern=NEW_ITEM_ID.pattern)]
Axis = Literal["+X", "-X", "+Y", "-Y", "+Z", "-Z"]
AXES = ("+X", "-X", "+Y", "-Y", "+Z", "-Z")


class Layout(Protocol):
    """Where a job's inputs and outputs live; implemented by `jobs.JobQueue`."""

    root: Path

    def item_path(self, kind: str, item_id: object) -> Path: ...

    def path_under_root(self, relative: str) -> Path: ...


def cpu_limit(requested: int) -> int:
    return max(1, min(requested, 8, (os.cpu_count() or 2) - 2))


class Params(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class CfdParams(Params):
    design: ItemId
    run: ItemId
    speed: float = Field(default=20, gt=0, lt=100)
    fidelity: Literal["quick", "final"] = "quick"
    procs: int = Field(default=8, ge=1, le=256)
    base_cell_m: float | None = Field(default=None, gt=0, le=0.5)
    domain_cell_m: float | None = Field(default=None, gt=0, le=0.5)
    acceptance_mode: Literal["steady", "averaged"] | None = None
    no_early_stop: bool = False
    early_stop_tolerance: float | None = Field(default=None, gt=0, lt=0.1)
    early_stop_window: int | None = Field(default=None, ge=20, le=100_000)
    max_iterations: int | None = Field(default=None, ge=50, le=100_000)

    @model_validator(mode="after")
    def stop_settings(self) -> CfdParams:
        if self.no_early_stop and self.early_stop_tolerance is not None:
            raise ValueError("Disable early stopping or specify tolerance, not both")
        cap = self.max_iterations or (1200 if self.fidelity == "quick" else 1500)
        window = self.early_stop_window or (150 if self.fidelity == "quick" else 200)
        if not self.no_early_stop and window > cap:
            raise ValueError("Early-stop window cannot exceed the iteration cap")
        return self


class VizParams(Params):
    run: ItemId


class GeometryParams(Params):
    design: ItemId
    step: str = Field(min_length=1, max_length=500)
    forward: Axis
    up: Axis

    @model_validator(mode="after")
    def perpendicular(self) -> GeometryParams:
        if self.forward[-1] == self.up[-1]:
            raise ValueError("forward and up must be perpendicular")
        return self


class OracleBenchmarkParams(Params):
    protocol_id: str = Field(pattern=NEW_ITEM_ID.pattern)


class CfdRequest(Params):
    kind: Literal["cfd_run"]
    params: CfdParams


class VizRequest(Params):
    kind: Literal["cfd_viz"]
    params: VizParams


class GeometryRequest(Params):
    kind: Literal["geometry_import"]
    params: GeometryParams


class MonteCarloRequestWrapper(Params):
    kind: Literal["montecarlo_batch"]
    params: MonteCarloRequest


class OracleBenchmarkRequest(Params):
    kind: Literal["oracle_benchmark"]
    params: OracleBenchmarkParams


JobRequest = Annotated[
    CfdRequest | VizRequest | GeometryRequest | MonteCarloRequestWrapper | OracleBenchmarkRequest,
    Field(discriminator="kind"),
]


def _require_design(layout: Layout, design: str) -> None:
    if not (layout.item_path("designs", design) / "geometry.json").is_file():
        raise ValueError("design does not contain geometry.json")


def _prepare_cfd(layout: Layout, params: CfdParams) -> CfdParams:
    _require_design(layout, params.design)
    snapshots.take(layout.root, params.design, "queued for CFD")
    return params.model_copy(update={"procs": cpu_limit(params.procs)})


def _prepare_viz(layout: Layout, params: VizParams) -> VizParams:
    if not (layout.item_path("runs", params.run) / "daedalus_result.json").is_file():
        raise ValueError("visualization requires a finished CFD run")
    return params


def _prepare_geometry(layout: Layout, params: GeometryParams) -> GeometryParams:
    step = layout.path_under_root(params.step)
    if not step.is_file() or step.suffix.lower() not in (".step", ".stp"):
        raise ValueError("step must name an existing STEP file under data")
    return params


def _prepare_benchmark(layout: Layout, params: OracleBenchmarkParams) -> OracleBenchmarkParams:
    from daedalus.benchmark_campaign import read_protocol

    read_protocol(layout.root, params.protocol_id)
    return params


def _cfd_args(layout: Layout, params: CfdParams) -> list[str]:
    args = [
        "cfd",
        "run",
        str(layout.item_path("designs", params.design)),
        str(layout.item_path("runs", params.run)),
        "--speed",
        str(params.speed),
        "--procs",
        str(params.procs),
        "--fidelity",
        params.fidelity,
    ]
    for value, flag in (
        (params.base_cell_m, "--base-cell"),
        (params.domain_cell_m, "--domain-cell"),
        (params.acceptance_mode, "--acceptance-mode"),
        (params.early_stop_tolerance, "--early-stop-tolerance"),
        (params.early_stop_window, "--early-stop-window"),
        (params.max_iterations, "--max-iter"),
    ):
        if value is not None:
            args.extend([flag, str(value)])
    if params.no_early_stop:
        args.append("--no-early-stop")
    return args


def _viz_args(layout: Layout, params: VizParams) -> list[str]:
    return ["cfd", "viz", str(layout.item_path("runs", params.run))]


def _geometry_args(layout: Layout, params: GeometryParams) -> list[str]:
    return [
        "geometry",
        "import",
        str(layout.path_under_root(params.step)),
        str(layout.item_path("designs", params.design)),
        f"--forward={params.forward}",
        f"--up={params.up}",
    ]


def _run_output(layout: Layout, params: Any) -> Path:
    return layout.item_path("runs", params.run)


def _design_output(layout: Layout, params: Any) -> Path:
    return layout.item_path("designs", params.design)


def _run_benchmark(root: Path, job: LocalJob, _params: BaseModel) -> None:
    from daedalus import benchmark_campaign

    benchmark_campaign.execute(root, job)


def _run_montecarlo(_root: Path, job: LocalJob, params: BaseModel) -> None:
    if not isinstance(params, MonteCarloRequest):
        raise TypeError(f"unexpected params for a Monte Carlo job: {type(params).__name__}")
    result = montecarlo.batch(params)
    Path(job.result_path or "").write_text(result.model_dump_json(indent=2))
    print(f"Monte Carlo result: {job.result_path}", flush=True)


@dataclass(frozen=True)
class JobSpec:
    params: type[BaseModel]
    prepare: Callable[[Layout, Any], BaseModel]
    output: Callable[[Layout, Any], Path] | None = None
    argv: Callable[[Layout, Any], list[str]] | None = None
    run: Callable[[Path, LocalJob, BaseModel], None] | None = None
    exclusive: bool = False
    single_threaded: bool = False


JOB_KINDS: dict[str, JobSpec] = {
    "cfd_run": JobSpec(
        params=CfdParams,
        prepare=_prepare_cfd,
        output=_run_output,
        argv=_cfd_args,
        exclusive=True,
    ),
    "cfd_viz": JobSpec(
        params=VizParams,
        prepare=_prepare_viz,
        argv=_viz_args,
        exclusive=True,
    ),
    "geometry_import": JobSpec(
        params=GeometryParams,
        prepare=_prepare_geometry,
        output=_design_output,
        argv=_geometry_args,
    ),
    "montecarlo_batch": JobSpec(
        params=MonteCarloRequest,
        prepare=lambda _layout, p: p,
        run=_run_montecarlo,
    ),
    "oracle_benchmark": JobSpec(
        params=OracleBenchmarkParams,
        prepare=_prepare_benchmark,
        run=_run_benchmark,
        exclusive=True,
        single_threaded=True,
    ),
}

KINDS = tuple(JOB_KINDS)
EXCLUSIVE_KINDS = tuple(kind for kind, spec in JOB_KINDS.items() if spec.exclusive)
DETACHED_KINDS = tuple(kind for kind, spec in JOB_KINDS.items() if spec.run is not None)
