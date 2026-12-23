"""Design and CFD-run read endpoints over the local data directory (spec §11.1)."""

from __future__ import annotations

import json
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from daedalus.api._shared import downsample, safe_dir
from daedalus.cfd import OPENFOAM_LAUNCHER, CfdError, read_dat
from daedalus.paths import data_root

router = APIRouter(prefix="/v1", tags=["engineering"])

MAX_HISTORY_POINTS = 600
_FIELD_EXPORT_LOCK = threading.Lock()  # native field reads are memory-heavy


class DesignSummary(BaseModel):
    design_id: str
    source_file: str
    source_sha256: str
    length_m: float
    width_m: float
    height_m: float
    frontal_area_m2: float
    groups: dict[str, list[str]]
    warnings: list[str]
    provenance: str = "estimated"  # reference geometry until canonical team CAD is imported


@router.get("/designs", response_model=list[DesignSummary])
def list_designs() -> list[DesignSummary]:
    root = data_root() / "designs"
    out: list[DesignSummary] = []
    for d in sorted(root.glob("*/geometry.json")) if root.exists() else []:
        g = json.loads(d.read_text())
        out.append(
            DesignSummary(
                design_id=d.parent.name,
                source_file=g["source_file"],
                source_sha256=g["source_sha256"],
                length_m=g["length_m"],
                width_m=g["width_m"],
                height_m=g["height_m"],
                frontal_area_m2=g["frontal_area_m2"],
                groups=g["groups"],
                warnings=g["warnings"],
            )
        )
    return out


@router.get("/designs/{design_id}/display.glb")
def design_glb(design_id: str) -> FileResponse:
    path = safe_dir("designs", design_id) / "display.glb"
    if not path.exists():
        raise HTTPException(404, "display model not generated")
    return FileResponse(path, media_type="model/gltf-binary")


class DesignPart(BaseModel):
    label: str
    group: str
    volume_m3: float
    bbox_min_m: list[float]
    bbox_max_m: list[float]
    centroid_m: tuple[float, float, float] | None = None


class DesignGeometry(BaseModel):
    design_id: str
    source_file: str
    source_sha256: str
    transform: dict[str, Any]
    length_m: float
    width_m: float
    height_m: float
    frontal_area_m2: float
    parts: list[DesignPart]
    groups: dict[str, list[str]]
    warnings: list[str]


@router.get("/designs/{design_id}/geometry.json", response_model=DesignGeometry)
def design_geometry(design_id: str) -> DesignGeometry:
    """Full import record, including per-part volume and watertight warnings."""
    path = safe_dir("designs", design_id) / "geometry.json"
    if not path.exists():
        raise HTTPException(404, "geometry record not found")
    try:
        raw = json.loads(path.read_text())
        return DesignGeometry(design_id=design_id, **raw)
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(422, f"invalid geometry record: {exc}") from exc


class Series(BaseModel):
    iteration: list[int]
    values: dict[str, list[float]]


class CfdRunDetail(BaseModel):
    run_id: str
    state: str  # running | succeeded | failed
    manifest: dict[str, Any]
    result: dict[str, Any] | None
    coefficients: Series | None
    residuals: Series | None
    provenance: str = "simulated"


def _series(path: Path | None, columns: list[str]) -> Series | None:
    if path is None or not path.exists():
        return None
    try:
        names, data = read_dat(path)
    except (CfdError, OSError, ValueError, IndexError):  # a history file being written mid-read
        return None
    idx = downsample(len(data), MAX_HISTORY_POINTS)
    vals: dict[str, list[float]] = {}
    for c in columns:
        if c in names:
            vals[c] = [float(v) for v in data[idx, names.index(c)]]
    return Series(iteration=[int(v) for v in data[idx, 0]], values=vals)


def _run_state(run: Path) -> str:
    result = run / "daedalus_result.json"
    if result.exists():
        return "succeeded" if json.loads(result.read_text())["succeeded"] else "failed"
    return "running"


@router.get("/cfd/runs")
def list_runs() -> list[dict[str, Any]]:
    root = data_root() / "runs"
    out: list[dict[str, Any]] = []
    for m in sorted(root.glob("*/daedalus_manifest.json")) if root.exists() else []:
        run = m.parent
        res_path = run / "daedalus_result.json"
        res = json.loads(res_path.read_text()) if res_path.exists() else None
        out.append(
            {
                "run_id": run.name,
                "state": _run_state(run),
                "speed_m_s": json.loads(m.read_text())["config"]["speed_m_s"],
                "cd": res and res.get("cd"),
                "acceptance": res and res.get("acceptance"),
                "has_viz": (run / "viz/viz.json").exists(),
            }
        )
    return out


@router.get("/cfd/runs/{run_id}", response_model=CfdRunDetail)
def get_run(run_id: str) -> CfdRunDetail:
    run = safe_dir("runs", run_id)
    manifest = json.loads((run / "daedalus_manifest.json").read_text())
    res_path = run / "daedalus_result.json"
    pp = run / "postProcessing"
    coeff = next(iter(sorted(pp.glob("forceCoeffs/*/coefficient.dat"))), None)
    resid = next(iter(sorted(pp.glob("residuals/*/solverInfo.dat"))), None)
    return CfdRunDetail(
        run_id=run_id,
        state=_run_state(run),
        manifest=manifest,
        result=json.loads(res_path.read_text()) if res_path.exists() else None,
        coefficients=_series(coeff, ["Cd", "Cl"]),
        residuals=_series(resid, ["Ux_initial", "p_initial", "k_initial", "omega_initial"]),
    )


@router.get("/cfd/runs/{run_id}/viz.json")
def run_viz_meta(run_id: str) -> FileResponse:
    path = safe_dir("runs", run_id) / "viz/viz.json"
    if not path.exists():
        raise HTTPException(404, "no flow-field export for this run; run `daedalus cfd viz`")
    return FileResponse(path, media_type="application/json")


@router.get("/cfd/runs/{run_id}/viz.bin")
def run_viz_bin(run_id: str) -> FileResponse:
    path = safe_dir("runs", run_id) / "viz/viz.bin"
    if not path.exists():
        raise HTTPException(404, "no flow-field export for this run; run `daedalus cfd viz`")
    return FileResponse(path, media_type="application/octet-stream")


@router.get("/studies")
def list_studies() -> list[dict[str, object]]:
    from daedalus.gridstudy import report

    root = data_root()
    studies = root / "studies"
    return [report(root, plan.parent.name) for plan in sorted(studies.glob("*/plan.json"))]


@router.get("/studies/{study_id}")
def get_study(study_id: str) -> dict[str, object]:
    from daedalus.gridstudy import report

    safe_dir("studies", study_id)
    try:
        return report(data_root(), study_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, "study plan not found") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/cfd/runs/{run_id}/buildup.json")
def run_drag_buildup(run_id: str) -> FileResponse:
    path = safe_dir("runs", run_id) / "viz/buildup.json"
    if not path.exists():
        raise HTTPException(404, "no drag build-up; export flow with wallShearStress first")
    return FileResponse(path, media_type="application/json")


@router.get("/cfd/runs/{run_id}/wake.json")
def run_wake(run_id: str) -> FileResponse:
    """Momentum-deficit drag and total-pressure loss behind the car (cross-check of forces)."""
    from daedalus.viz.wake import export_wake

    run = safe_dir("runs", run_id)
    try:
        with _FIELD_EXPORT_LOCK:
            path = export_wake(run)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    return FileResponse(path, media_type="application/json")


@router.get("/cfd/runs/{run_id}/vtk/velocity.json")
def run_velocity_meta(run_id: str) -> FileResponse:
    """Grid metadata for the GPU particle advection texture."""
    from daedalus.viz.vtkexport import export_velocity

    run = safe_dir("runs", run_id)
    try:
        with _FIELD_EXPORT_LOCK:
            _, meta_path = export_velocity(run)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    return FileResponse(meta_path, media_type="application/json")


@router.get("/cfd/runs/{run_id}/vtk/velocity.bin")
def run_velocity_texture(run_id: str) -> FileResponse:
    """RGBA Float32 velocity texture (u/U∞, v/U∞, w/U∞, valid) for the flow particles."""
    from daedalus.viz.vtkexport import export_velocity

    run = safe_dir("runs", run_id)
    try:
        with _FIELD_EXPORT_LOCK:
            path, _ = export_velocity(run)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    return FileResponse(
        path,
        media_type="application/octet-stream",
        headers={"Cache-Control": "private, max-age=300"},
    )


@router.get("/cfd/runs/{run_id}/vtk/{filename}")
def run_vtk_layer(run_id: str, filename: str) -> FileResponse:
    """Decimated, zlib-compressed VTK XML layer for the 3D flow viewer (cached under viz/vtk)."""
    from daedalus.viz.vtkexport import LAYERS, export_layer

    layer, _, ext = filename.partition(".")
    if LAYERS.get(layer) != ext:
        raise HTTPException(404, f"unknown layer {filename!r}")
    run = safe_dir("runs", run_id)
    try:
        with _FIELD_EXPORT_LOCK:
            path = export_layer(run, layer)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return FileResponse(
        path, media_type="text/xml", headers={"Cache-Control": "private, max-age=300"}
    )


@router.get("/cfd/runs/{run_id}/mesh-diagnostics")
@router.post("/cfd/runs/{run_id}/mesh-diagnostics")
def run_mesh_diagnostics(run_id: str, request: Request) -> dict[str, object]:
    from daedalus.viz import CAR_GROUPS
    from daedalus.viz.mesh_quality import read_mesh_summary
    from daedalus.viz.vtkexport import _latest_time

    run = safe_dir("runs", run_id)
    try:
        manifest = json.loads((run / "daedalus_manifest.json").read_text())
        with _FIELD_EXPORT_LOCK:
            latest = _latest_time(run)
            if latest is None:
                raise FileNotFoundError("No reconstructed solution to inspect")
            if request.method == "POST" and not all(
                (latest / field).is_file() or (latest / f"{field}.gz").is_file()
                for field in ("skewness", "nonOrthoAngle")
            ):
                if not json.loads((run / "daedalus_result.json").read_text()).get("succeeded"):
                    raise ValueError("Mesh diagnostics require a finished reconstructed run")
                with (run / "log.meshDiagnostics").open("w") as log:
                    subprocess.run(
                        [
                            OPENFOAM_LAUNCHER,
                            "-c",
                            "checkMesh -latestTime -writeFields '(skewness nonOrthoAngle)'",
                        ],
                        cwd=run,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        timeout=120,
                        check=True,
                    )
            groups = [group for group in manifest["car"]["groups"] if group in CAR_GROUPS]
            return read_mesh_summary(run, groups)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except subprocess.SubprocessError as exc:
        raise HTTPException(
            422, "checkMesh did not finish successfully. See log.meshDiagnostics."
        ) from exc


class ProbeLine(BaseModel):
    start_m: tuple[float, float, float]
    end_m: tuple[float, float, float]


@router.post("/cfd/runs/{run_id}/cp-probe")
def cp_probe(run_id: str, line: ProbeLine) -> dict[str, object]:
    import pyvista as pv

    from daedalus.viz import _reader
    from daedalus.viz.vtkexport import probe_cp

    run = safe_dir("runs", run_id)
    try:
        manifest = json.loads((run / "daedalus_manifest.json").read_text())
        with _FIELD_EXPORT_LOCK:
            internal = _reader(run, [])["internalMesh"]
            if not isinstance(internal, pv.DataSet):
                raise ValueError("run does not contain a solved internal mesh")
            samples = probe_cp(
                internal,
                list(line.start_m),
                list(line.end_m),
                float(manifest["reference"]["U_m_s"]),
            )
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"samples": samples}


@router.get("/cfd/compare/cp/metadata")
def compare_cp_metadata(base: str, other: str) -> dict[str, object]:
    from daedalus.viz.compare import compare_sources

    try:
        a, b = compare_sources(safe_dir("runs", base), safe_dir("runs", other))
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    return {
        "base": a,
        "other": b,
        "coordinate_frame": "engineering metres, symmetry y=0",
        "definition": "Cp(other) - Cp(base), Cp = p/(0.5 U_inf^2)",
        "method": "identical indexed surface; no interpolation; mesh check on VTP request",
    }


@router.get("/cfd/compare/cp/surface.vtp")
def compare_cp_surface(base: str, other: str) -> Response:
    from daedalus.viz.compare import build_comparison
    from daedalus.viz.vtkexport import _write

    try:
        with _FIELD_EXPORT_LOCK:
            surface, meta = build_comparison(safe_dir("runs", base), safe_dir("runs", other))
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "delta.vtp"
                _write(surface, path)
                data = path.read_bytes()
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    return Response(
        data,
        media_type="text/xml",
        headers={
            "Cache-Control": "no-store",
            "X-Delta-Cp-Max": str(meta["max_abs_delta_cp"]),
            "X-Base-Time": meta["base"]["field_time"],
            "X-Other-Time": meta["other"]["field_time"],
            "X-Geometry-Sha256": meta["base"]["geometry_sha256"],
        },
    )
