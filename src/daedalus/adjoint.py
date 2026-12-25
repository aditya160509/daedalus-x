"""Adjoint drag sensitivity of a solved car, and the re-solves that check it (item 173).

`adjointOptimisationFoam` (OpenFOAM v2606, adjoint k-omega SST) gives dCd per metre of wall
movement and square metre of wall, for every wall face, from one extra solve. The primal differs
from the `cfd.py` template in one place: `nutkWallFunction` replaces the Spalding wall function,
because it is the only wall function that the adjoint k-omega SST model differentiates. The
dictionaries follow OpenFOAM's own `sensitivityMaps/motorBike` and `naca0012/kOmegaSST` tutorials.

The check never trusts the adjoint: `displace` moves the mesh of the solved case by a smooth bump,
out and in, and each copy is solved again with the normal solver; `pointsmap.verdict` compares them.
Moving the mesh, instead of meshing again, keeps the cells the same: a new mesh alone changes Cd by
1-4 %, far more than a bump of a few tenths of a millimetre.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from dataclasses import asdict, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
from numpy.typing import NDArray

from daedalus import cfd

if TYPE_CHECKING:
    import pyvista as pv

FloatArray = NDArray[np.float64]

MOVABLE_GROUPS = ("body", "front_wing", "rear_wing")  # wheels keep their shape
WALL_FUNCTION = "nutkWallFunction"
PRIMAL_ITERATIONS, ADJOINT_ITERATIONS = 600, 2000
# Behind a blunt car the steady adjoint converges for some hundred iterations, then a slowly growing
# mode takes over and it blows up. Stopping here, over four orders of magnitude down, comes before
# that; a solve that never gets here gives no map.
ADJOINT_STOP = '"Ua.*" 5e-5; "pa.*" 5e-4; "ka.*" 1e-4; "wa.*" 1e-4;'
CHECK_ITERATIONS = 1500
GROUND_FADE_M = 0.003  # a bump fades to nothing over this height, so the ground stays flat


def write_primal(case: Path, design: Path, cfg: cfd.CaseConfig) -> None:
    """The standard case with the wall function the adjoint model supports."""
    manifest = cfd.write_case(case, design, cfg)
    nut = case / "0/nut"
    nut.write_text(nut.read_text().replace("nutUSpaldingWallFunction", WALL_FUNCTION))
    assumptions = [
        str(a).replace("Spalding wall function", "nutk wall function (needed by the adjoint)")
        for a in manifest["assumptions"]  # type: ignore[attr-defined]
    ]
    (case / "daedalus_manifest.json").write_text(
        json.dumps({**manifest, "assumptions": assumptions}, indent=2)
    )


def _config(case: Path) -> tuple[cfd.CaseConfig, cfd.CarGeometry, dict[str, Any]]:
    manifest = json.loads((case / "daedalus_manifest.json").read_text())
    config, car = manifest["config"], manifest["car"]
    config["surface_level"] = tuple(config["surface_level"])
    config["wing_level"] = tuple(config["wing_level"])
    return cfd.CaseConfig(**config), cfd.CarGeometry(**car), manifest


def _latest(folder: Path) -> str:
    times = [p.name for p in folder.iterdir() if re.fullmatch(r"[1-9]\d*", p.name)]
    if not times:
        raise cfd.CfdError(f"{folder} has no solved time")
    return max(times, key=int)


def _optimisation_dict(cfg: cfd.CaseConfig, car: cfd.CarGeometry) -> str:
    return (
        cfd._dict("optimisationDict")
        + f"""optimisationManager singleRun;
primalSolvers
{{
    op1
    {{
        active true; type incompressible; solver simple;
        solutionControls
        {{
            consistent yes;
            nNonOrthogonalCorrectors 1;
            nIters {PRIMAL_ITERATIONS};
            residualControl {{ "p.*" 1e-7; "U.*" 1e-7; }}
            averaging {{ average true; startIter {PRIMAL_ITERATIONS // 6}; }}
        }}
    }}
}}
adjointManagers
{{
    adjManager1
    {{
        primalSolver op1;
        adjointSolvers
        {{
            adjS1
            {{
                active true; type incompressible; solver adjointSimple;
                objectives
                {{
                    type incompressible;
                    objectiveNames
                    {{
                        drag
                        {{
                            weight 1; type force; patches ({" ".join(car.groups)});
                            direction (1 0 0);
                            Aref {car.frontal_area_m2 / 2:.6g}; rhoInf 1; UInf {cfg.speed_m_s:.6g};
                        }}
                    }}
                }}
                ATCModel
                {{
                    ATCModel standard; extraConvection 0; nSmooth 0;
                    zeroATCPatchTypes (wall patch); maskType pointCells;
                }}
                solutionControls
                {{
                    consistent yes;
                    nNonOrthogonalCorrectors 1;
                    nIters {ADJOINT_ITERATIONS};
                    residualControl {{ {ADJOINT_STOP} }}
                }}
            }}
        }}
    }}
}}
optimisation
{{
    designVariables
    {{
        sensitivityType surface;
        includeSurfaceArea true;
        patches ({" ".join(g for g in car.groups if g in MOVABLE_GROUPS)});
        adjointEikonalSolver {{ tolerance 1e-5; iters 1000; epsilon 0.1; }}
    }}
}}
"""
    )


# First-order adjoint convection and heavy relaxation: the steady adjoint behind a blunt car
# diverges otherwise.
_ADJOINT_DIV = """    default Gauss linear;
    div(-phi,Ua) bounded Gauss upwind;
    div(-phiMean,Ua) bounded Gauss upwind;
    div(-phi,ka) bounded Gauss upwind;
    div(-phiMean,ka) bounded Gauss upwind;
    div(-phi,wa) bounded Gauss upwind;
    div(-phiMean,wa) bounded Gauss upwind;
    div(-yPhi,da) Gauss upwind;
"""


def _adjoint_fields(car: cfd.CarGeometry) -> dict[str, str]:
    zero = "value $internalField;"
    wall = f"type adjointWallVelocity; {zero}"
    return {
        "Ua": cfd._field(
            "volVectorField",
            "Ua",
            "[0 1 -1 0 0 0 0]",
            "uniform (0 0 0)",
            car,
            {
                "inlet": f"type adjointInletVelocity; {zero}",
                "outlet": f"type adjointOutletVelocity; inletValue uniform (0 0 0); {zero}",
                "ground": wall,
                "_car": wall,
            },
        ),
        "pa": cfd._field(
            "volScalarField",
            "pa",
            "[0 2 -2 0 0 0 0]",
            "uniform 0",
            car,
            {
                "inlet": "type zeroGradient;",
                "outlet": f"type adjointOutletPressure; {zero}",
                "ground": "type zeroGradient;",
                "_car": "type zeroGradient;",
            },
        ),
        **{
            name: cfd._field(
                "volScalarField",
                name,
                dims,
                "uniform 0",
                car,
                {
                    "inlet": f"type adjointZeroInlet; {zero}",
                    "outlet": f"type {outlet}; {zero}",
                    "ground": f"type {wall_type}; {zero}",
                    "_car": f"type {wall_type}; {zero}",
                },
            )
            for name, dims, outlet, wall_type in (
                ("ka", "[0 0 0 0 0 0 0]", "adjointOutletKa", "kaqRWallFunction"),
                ("wa", "[0 2 -1 0 0 0 0]", "adjointOutletWa", "waWallFunction"),
            )
        },
    }


def write_adjoint(case: Path) -> dict[str, str]:
    """Add the adjoint dictionaries to a solved case. Returns the adjoint fields."""
    cfg, car, _ = _config(case)
    system = case / "system"
    schemes = cfd._FV_SCHEMES.replace("    default none;\n", _ADJOINT_DIV).replace(
        "grad(U) cellLimited Gauss linear 1;",
        "grad(U) cellLimited Gauss linear 1; gradUATC cellLimited Gauss linear 1;",
    )
    solution = cfd._FV_SOLUTION.replace(
        "    Phi { $p; }\n",
        "    Phi { $p; }\n    pa { $p; }\n"
        "    ma { solver PCG; preconditioner DIC; tolerance 1e-9; relTol 0.01; }\n",
    ).replace('"(U|k|omega)"', '"(U|k|omega|Ua|ka|wa|da)"')
    normal = re.search(r"relaxationFactors \{ equations \{ (.*?) \} \}", solution)
    if normal is None:
        raise cfd.CfdError("the solver template has no relaxation to add the adjoint's to")
    solution = solution.replace(
        normal[0],
        "relaxationFactors\n{\n    fields { pa 0.3; }\n"
        f"    equations {{ {normal[1]} Ua 0.3; ka 0.3; wa 0.3; da 0.5; }}\n}}",
    )
    control = cfd._control_dict(cfg, car, car.frontal_area_m2 / 2)
    control = control[: control.index("functions\n")].replace(
        "simpleFoam", "adjointOptimisationFoam"
    )
    (system / "fvSchemes").write_text(schemes)
    (system / "fvSolution").write_text(solution)
    (system / "controlDict").write_text(control)
    (system / "optimisationDict").write_text(_optimisation_dict(cfg, car))
    (case / "constant/adjointRASProperties").write_text(
        cfd._dict("adjointRASProperties")
        + "adjointRASModel adjointkOmegaSST;\nadjointTurbulence on;\nprintCoeffs off;\n"
        "adjointkOmegaSSTCoeffs\n{\n    nSmooth 0; zeroATCPatchTypes (wall patch); "
        "maskType pointCells;\n}\n"
    )
    return _adjoint_fields(car)


RESIDUAL = re.compile(r"Solving for (Uax|Uay|Uaz|pa|ka|wa), Initial residual = ([^,]+),")


def residuals(log: str) -> dict[str, list[float]]:
    """Initial residuals per adjoint field, in iteration order."""
    out: dict[str, list[float]] = {}
    for name, value in RESIDUAL.findall(log):
        out.setdefault(name, []).append(cfd._to_float(value))
    return out


def solve_adjoint(case: Path, n_procs: int) -> dict[str, Any]:
    """Run the adjoint on a case that `cfd.run_case` finished; report how well it converged."""
    fields = write_adjoint(case)
    folders = sorted(case.glob("processor*")) if n_procs > 1 else [case]
    for folder in folders:
        for name, text in fields.items():
            (folder / _latest(folder) / name).write_text(text)
    steps: list[cfd.StepLog] = []
    parallel = n_procs > 1
    run = f"mpirun -np {n_procs} " if parallel else ""
    cfd._run(
        case,
        "adjointOptimisationFoam",
        f"{run}adjointOptimisationFoam{' -parallel' if parallel else ''}",
        steps,
    )
    if parallel:
        cfd._run(case, "reconstructAdjoint", "reconstructPar -latestTime", steps)
    log = (case / "log.adjointOptimisationFoam").read_text()
    if "adjS1 solution converged in" not in log:
        raise cfd.CfdError("the adjoint did not converge, so there is no points map")
    history = residuals(log)
    report = {
        "seconds": sum(s.seconds for s in steps),
        "iterations": len(history.get("Uax", [])),
        # Largest value ever over the mean of the last 50: how many times smaller the residual got.
        "residual_drop": {
            name: float(max(values) / max(np.mean(values[-50:]), 1e-300))
            for name, values in history.items()
        },
        "final_residual": {n: float(np.mean(v[-50:])) for n, v in history.items()},
    }
    (case / "adjoint.json").write_text(json.dumps(report, indent=2))
    return report


# --- reading the sensitivity ---------------------------------------------------------------


def wall_patches(case: Path, fields: tuple[str, ...]) -> dict[str, pv.PolyData]:
    """Movable car patches of the latest time with the named face fields."""
    import pyvista as pv

    from daedalus.viz import _reader

    _, car, _ = _config(case)
    groups = [g for g in car.groups if g in MOVABLE_GROUPS]
    boundary = _reader(case, groups, cell_fields=fields)["boundary"]
    if not isinstance(boundary, pv.MultiBlock):
        raise cfd.CfdError(f"{case}: unexpected OpenFOAM reader output")
    out: dict[str, pv.PolyData] = {}
    for group in groups:
        block = boundary[group]
        if block is None:
            raise cfd.CfdError(f"{case}: patch {group} is missing")
        out[group] = block.extract_surface(algorithm="dataset_surface")
    return out


def sensitivity_field(case: Path) -> str:
    """Name of the face field the solver wrote; its suffix depends on the sensitivity variant."""
    folder = case / _latest(case)
    names = sorted(p.name for p in folder.glob("faceSensNormal*") if "Vec" not in p.name)
    if len(names) != 1:
        raise cfd.CfdError(f"expected one faceSensNormal field in {folder}, found {names}")
    return names[0]


# --- checking it by moving the mesh --------------------------------------------------------


def bump(
    points: FloatArray, centre: FloatArray, normal: FloatArray, radius: float, ground_z: float
) -> FloatArray:
    """Displacement of each point per metre of bump height, mirrored about y = 0."""
    out = np.zeros_like(points)
    flip = np.array([1.0, -1.0, 1.0])
    for c, n in ((centre, normal), (centre * flip, normal * flip)):
        r2 = np.sum((points - c) ** 2, axis=1) / radius**2
        out += np.where(r2 < 1, (1 - r2) ** 2, 0.0)[:, None] * n
    fade = np.clip((points[:, 2] - ground_z) / GROUND_FADE_M, 0, 1)
    return np.asarray(out * fade[:, None])


def move_points(path: Path, displacement: FloatArray | None = None) -> FloatArray:
    """Read a binary polyMesh `points` file and, given a displacement, write the moved points."""
    data = path.read_bytes()
    match = re.search(rb"\n(\d+)\s*\n?\(", data)
    if match is None or b"scalar=64" not in data[: match.start()]:
        raise cfd.CfdError(f"{path} is not a binary double-precision points file")
    count, start = int(match.group(1)), match.end()
    end = start + count * 24
    points = np.frombuffer(data[start:end], "<f8").reshape(-1, 3)
    if displacement is not None:
        path.write_bytes(
            data[:start] + (points + displacement).astype("<f8").tobytes() + data[end:]
        )
    return np.array(points)


def displace(base: Path, case: Path, patch: dict[str, Any], amplitude_m: float) -> None:
    """Copy a solved case and move its mesh by one bump, ready to solve again."""
    cfg, car, manifest = _config(base)
    if case.exists():
        raise FileExistsError(f"{case} already exists; cases are never overwritten")
    latest = str(json.loads((base / "map/map.json").read_text())["primal_time"])
    case.mkdir(parents=True)
    for name in ("constant", "system", latest):
        shutil.copytree(base / name, case / name)
    file = case / "constant/polyMesh/points"
    points = move_points(file)
    field = bump(
        points,
        np.array(patch["centre_m"]),
        np.array(patch["normal"]),
        patch["radius_m"],
        cfg.ground_offset_m,
    )
    move_points(file, amplitude_m * field)
    solve = replace(
        cfg,
        early_stop_tolerance=None,
        max_iterations=int(latest) + CHECK_ITERATIONS,
        acceptance_mode="averaged",
    )
    (case / "system/controlDict").write_text(cfd._control_dict(solve, car, car.frontal_area_m2 / 2))
    (case / "system/fvSchemes").write_text(cfd._FV_SCHEMES)
    (case / "system/fvSolution").write_text(
        re.sub(r"    residualControl \{.*\}\n", "", cfd._FV_SOLUTION)
    )
    (case / "daedalus_manifest.json").write_text(
        json.dumps(
            {**manifest, "config": asdict(solve), "bump": {**patch, "amplitude_m": amplitude_m}},
            indent=2,
        )
    )


def solve_displaced(case: Path, n_procs: int) -> dict[str, Any]:
    """Solve a displaced case from the base solution; Cd is the mean of the last 500 iterations."""
    steps: list[cfd.StepLog] = []
    parallel = n_procs > 1
    run, flag = (f"mpirun -np {n_procs} ", " -parallel") if parallel else ("", "")
    if parallel:
        cfd._run(case, "decomposePar", "decomposePar -force -latestTime", steps)
    cfd._run(case, "checkMesh", f"{run}checkMesh -latestTime{flag}", steps)
    mesh = cfd.RunResult(case_dir=str(case), succeeded=False)
    cfd._mesh_status(case, mesh)
    cfd._run(case, "simpleFoam", f"{run}simpleFoam{flag}", steps)
    files = sorted(case.glob("postProcessing/forceCoeffs/*/coefficient*.dat"))
    names, data = cfd.read_dat(files[-1])
    mean, ci = cfd.cd_batch_statistics(data[-cfd.CD_AVERAGING_WINDOW :, names.index("Cd")])
    result = {
        "bump": json.loads((case / "daedalus_manifest.json").read_text())["bump"],
        "cd": mean,
        "cd_ci95": ci,
        "mesh_ok": mesh.mesh_ok,
        "mesh_failures": mesh.mesh_failures,
        "seconds": sum(s.seconds for s in steps),
    }
    (case / "check.json").write_text(json.dumps(result, indent=2))
    return result


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="daedalus adjoint")
    sub = p.add_subparsers(dest="action", required=True)
    solve = sub.add_parser("solve", help="primal, adjoint and points map for one design")
    solve.add_argument("design", type=Path)
    solve.add_argument("case", type=Path)
    solve.add_argument("--base-cell", type=float, default=0.02)
    solve.add_argument("--speed", type=float, default=20.0)
    solve.add_argument("--procs", type=int, default=4)
    check = sub.add_parser("check", help="move one patch of a solved map case and solve again")
    check.add_argument("base", type=Path)
    check.add_argument("case", type=Path)
    check.add_argument("--patch", type=int, required=True)
    check.add_argument("--amplitude-mm", type=float, required=True, help="negative pushes in")
    check.add_argument("--procs", type=int, default=4)
    judge = sub.add_parser("verdict", help="compare the map with the re-solved patches")
    judge.add_argument("map", type=Path, help="folder holding map.json")
    judge.add_argument("checks", type=Path, help="folder holding */check.json")
    args = p.parse_args(argv)
    from daedalus import pointsmap

    if args.action == "solve":
        cfg = cfd.CaseConfig(
            speed_m_s=args.speed,
            base_cell_m=args.base_cell,
            domain_cell_m=0.02,
            n_procs=args.procs,
            startup_iterations=150,
        )
        write_primal(args.case, args.design, cfg)
        result = cfd.run_case(args.case, args.procs)
        if not result.succeeded or result.acceptance == "rejected":
            print(json.dumps(asdict(result), indent=2))
            return 1
        primal_time = _latest(args.case)
        report = solve_adjoint(args.case, args.procs)
        print(json.dumps(report, indent=2))
        out = pointsmap.export(args.case, args.design, args.case / "map", int(primal_time))
        print(pointsmap.markdown(json.loads((out / "map.json").read_text())))
        return 0
    if args.action == "check":
        patch = json.loads((args.base / "map/map.json").read_text())["patches"][args.patch]
        displace(args.base, args.case, patch, args.amplitude_mm / 1000)
        print(json.dumps(solve_displaced(args.case, args.procs), indent=2))
        return 0
    meta = json.loads((args.map / "map.json").read_text())
    checks = [json.loads(f.read_text()) for f in sorted(args.checks.glob("*/check.json"))]
    meta["check"] = pointsmap.verdict(meta["patches"], checks)
    (args.map / "map.json").write_text(json.dumps(meta, indent=2, allow_nan=False))
    print(pointsmap.markdown(meta))
    return 0 if meta["check"]["state"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
