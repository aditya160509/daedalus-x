"""Command line: `daedalus geometry import ...`, `daedalus cfd run ...`."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections.abc import Callable
from dataclasses import asdict
from importlib import import_module
from pathlib import Path

# Areas with their own argument parser, imported only when used.
SUBCOMMANDS = {
    "adjoint": "daedalus.adjoint",
    "factory": "daedalus.factory",
    "grid": "daedalus.gridstudy",
    "jobs": "daedalus.jobs",
}


def _variant_overrides(a: argparse.Namespace) -> dict[str, object]:
    """The study options of `cfd run`: crooked car, paint, transition model and gas jet."""
    out: dict[str, object] = {}
    if a.yaw is not None:
        out["yaw_deg"] = a.yaw
    if a.roughness_um is not None:
        out["roughness_m"] = a.roughness_um * 1e-6
    if a.transition:
        out["turbulence_model"] = "kOmegaSSTLM"
    if a.jet:
        out["jet"] = (a.jet[0], a.jet[1] / 1000, a.jet[2] / 1000)
    if a.transient is not None:
        out["transient_s"] = a.transient
    if a.first_layer_um is not None:
        out["first_layer_m"] = a.first_layer_um * 1e-6
    if a.startup:
        out["startup_iterations"] = a.startup
    if a.time_step_us is not None:
        out["time_step_s"] = a.time_step_us * 1e-6
    return out


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if args and args[0] in SUBCOMMANDS:
        run: Callable[[list[str]], int] = import_module(SUBCOMMANDS[args[0]]).main
        return run(args[1:])
    from daedalus import cfd

    p = argparse.ArgumentParser(prog="daedalus")
    sub = p.add_subparsers(dest="area", required=True)
    sub.add_parser("grid", help="queue a mesh/speed study or report its results")
    sub.add_parser("adjoint", help="points map: adjoint solve, patch re-solves and verdict")
    sub.add_parser("factory", help="reshape a car in batches: plan, build, report, install")
    sub.add_parser("jobs", help="durable job submission, worker and listing")

    g = sub.add_parser("geometry").add_subparsers(dest="cmd", required=True)
    gi = g.add_parser("import", help="STEP assembly -> engineering frame, CFD STLs, GLB")
    gi.add_argument("step", type=Path)
    gi.add_argument("out", type=Path)
    gi.add_argument("--forward", required=True, help="source axis pointing to the nose, e.g. -Y")
    gi.add_argument("--up", required=True, help="source axis pointing up, e.g. +Z")

    c = sub.add_parser("cfd").add_subparsers(dest="cmd", required=True)
    cr = c.add_parser("run", help="generate, mesh, solve and evaluate one case")
    cr.add_argument("design", type=Path, help="design directory from `geometry import`")
    cr.add_argument("case", type=Path, help="new case directory (must not exist)")
    cr.add_argument("--speed", type=float, default=20.0, help="freestream speed, m/s")
    cr.add_argument("--procs", type=int, default=6)
    cr.add_argument(
        "--fidelity",
        choices=sorted(cfd.FIDELITY),
        default="final",
        help="quick: coarse mesh for design screening; final: reported numbers",
    )
    cr.add_argument("--max-iter", type=int, help="override the fidelity's iteration cap")
    cr.add_argument("--base-cell", type=float, help="override background cell size, m")
    cr.add_argument(
        "--domain-cell", type=float, help="fixed domain rounding cell size for grid studies"
    )
    stopping = cr.add_mutually_exclusive_group()
    stopping.add_argument("--no-early-stop", action="store_true", help="always run to max-iter")
    stopping.add_argument(
        "--early-stop-tolerance", type=float, help="Cd stopping tolerance in (0, 0.1)"
    )
    cr.add_argument("--early-stop-window", type=int, help="Cd averaging window, >=20 iterations")
    cr.add_argument(
        "--acceptance-mode",
        choices=("steady", "averaged"),
        help="default: averaged for wheel geometry, steady otherwise",
    )
    cr.add_argument("--resume-from", help="re-run an existing case from this step")
    cr.add_argument("--yaw", type=float, help="crooked-car study: flow angle in degrees")
    cr.add_argument("--roughness-um", type=float, help="paint study: sand-grain height, um")
    cr.add_argument("--transition", action="store_true", help="use the k-omega SST LM model")
    cr.add_argument(
        "--jet",
        type=float,
        nargs=3,
        metavar=("THRUST_N", "X_MM", "Z_MM"),
        help="gas-jet study: push and nozzle position in the design frame",
    )
    cr.add_argument(
        "--transient", type=float, metavar="SECONDS", help="solve the wheel wakes in real time"
    )
    cr.add_argument("--first-layer-um", type=float, help="height of the first wall layer, um")
    cr.add_argument(
        "--startup", type=int, metavar="N", help="gentle first iterations, for cells under 15 mm"
    )
    cr.add_argument("--time-step-us", type=float, help="time step of the transient stage, us")
    cr.add_argument("--ground-offset", type=float, help="ground plane rise into the wheels, m")
    cr.add_argument(
        "--mesh-only", action="store_true", help="stop after checkMesh (mesh-quality iteration)"
    )

    ca = c.add_parser("accept", help="sign off a reviewed run so ORACLE may learn from it")
    ca.add_argument("case", type=Path)
    ca.add_argument("--reviewer", required=True)
    ca.add_argument("--note", required=True, help="what you checked, e.g. the mesh study")

    cv = c.add_parser("viz", help="export pressure, streamlines and slices for the cockpit")
    cv.add_argument("case", type=Path, help="finished, reconstructed case directory")

    a = p.parse_args(argv)
    if a.area == "cfd" and a.cmd == "viz":
        from daedalus import viz  # heavy (VTK); only loaded when needed

        print(viz.export(a.case))
        return 0
    if a.area == "cfd" and a.cmd == "accept":
        from daedalus import runs

        try:
            accepted = runs.accept(a.case, a.reviewer, a.note)
        except ValueError as exc:
            p.error(str(exc))
        print(f"accepted {a.case.name}: CdA {accepted.cda_m2:.6g} m2")
        return 0
    if a.area == "geometry":
        from daedalus import geometry

        r = geometry.import_car(a.step, a.out, forward_axis=a.forward, up_axis=a.up)
        source = a.out / "source.step"  # the CAD tab opens this copy
        if not source.exists():
            shutil.copyfile(a.step, source)
        print(
            json.dumps(
                {
                    "size_m": [r.length_m, r.width_m, r.height_m],
                    "frontal_area_m2": r.frontal_area_m2,
                    "groups": r.groups,
                    "warnings": r.warnings,
                },
                indent=2,
            )
        )
        return 0
    overrides: dict[str, object] = {"speed_m_s": a.speed, "n_procs": a.procs}
    if a.max_iter is not None:
        overrides["max_iterations"] = a.max_iter
    if a.base_cell is not None:
        overrides["base_cell_m"] = a.base_cell
    if a.domain_cell is not None:
        overrides["domain_cell_m"] = a.domain_cell
    if a.acceptance_mode is not None:
        overrides["acceptance_mode"] = a.acceptance_mode
    if a.ground_offset is not None:
        overrides["ground_offset_m"] = a.ground_offset
    if a.early_stop_tolerance is not None:
        overrides["early_stop_tolerance"] = a.early_stop_tolerance
    if a.early_stop_window is not None:
        overrides["early_stop_window"] = a.early_stop_window
    if a.no_early_stop:
        overrides["early_stop_tolerance"] = None
    overrides |= _variant_overrides(a)
    cfg = cfd.CaseConfig.preset(a.fidelity, **overrides)
    if a.resume_from is None:
        cfd.write_case(a.case, a.design, cfg)
    res = cfd.run_case(
        a.case,
        cfg.n_procs,
        resume_from=a.resume_from,
        stop_after="checkMesh" if a.mesh_only else None,
    )
    if a.mesh_only:
        print(json.dumps({"mesh_ok": res.mesh_ok, "failures": res.mesh_failures}, indent=2))
        return 0 if res.mesh_ok else 1
    if res.succeeded:
        from daedalus import viz

        try:
            viz.export(a.case)
        except Exception as e:  # visual export must never mask a solver result
            print(f"warning: flow-field export failed: {e}", file=sys.stderr)
    print(json.dumps(asdict(res), indent=2))
    return 0 if res.succeeded else 1


if __name__ == "__main__":
    sys.exit(main())
