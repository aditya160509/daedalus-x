"""Overnight design factory (item 175): propose reshaped Garudas, solve them in parallel, report.

The loop: `plan` picks a batch of shapes, `.github/workflows/factory.yml` builds, checks and solves
them, `report` ranks what came back, `install` files it, and an engineer accepts runs one at a time
with `daedalus cfd accept`. Only accepted runs teach the next batch. Nothing here ever accepts one.

Every batch also solves the unchanged car twice, on two slightly different meshes. Their difference
is how much Cd moves for no reason at all, and no variant is called better by less than twice that.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from daedalus import oracle, pointsmap, reshape, runs

FloatArray = NDArray[np.float64]

MAX_VARIANTS = 18  # a workflow matrix runs 20 jobs at once, and two are the unchanged car
CONTROLS = ("original", "original_remeshed")
MIN_NOISE = 0.01  # never claim Cd differences below 1 %: the mesh study scatters by more
CLEAR_SIGNALS = 2.0
MIN_LEGAL_SHARE = 0.8  # go-or-stop: at least 4 of 5 must be legal and mesh


@dataclass(frozen=True)
class Batch:
    units: list[tuple[float, ...]]
    source: str  # "spread" or "oracle"
    accepted_runs: int


def evidence(root: Path, baseline: str) -> tuple[FloatArray, FloatArray]:
    """Knobs and CdA of every accepted run of a car this factory reshaped from `baseline`."""
    units: list[list[float]] = []
    cda: list[float] = []
    for case in sorted((root / "runs").glob("*/daedalus_result.json")):
        design = _design_of(root, case.parent)
        if design is None or design["baseline"] != baseline or design["version"] != reshape.VERSION:
            continue
        try:
            solved = runs.accepted_run(case.parent)
        except ValueError:
            continue
        if solved.solved_for(root / "designs" / case.parent.name):
            units.append(design["unit"])
            cda.append(solved.cda_m2)
    return np.array(units).reshape(-1, len(reshape.KNOBS)), np.array(cda)


def _design_of(root: Path, case: Path) -> dict[str, Any] | None:
    """A factory run and the design it solved share one name."""
    path = root / "designs" / case.name / "factory.json"
    if not path.is_file():
        return None
    design: dict[str, Any] = json.loads(path.read_text())
    return design


def plan(root: Path, baseline: str, count: int, seed: int = 0) -> Batch:
    """The next batch: evenly spread until enough runs are accepted, then chosen by ORACLE."""
    if not 1 <= count <= MAX_VARIANTS:
        raise ValueError(f"a batch holds 1 to {MAX_VARIANTS} variants")
    dim = len(reshape.KNOBS)
    from scipy.stats import qmc

    x, y = evidence(root, baseline)
    if len(y) < dim + 1:
        spread = qmc.LatinHypercube(d=dim, seed=seed).random(count)
        return Batch([tuple(np.round(u, 4).tolist()) for u in spread], "spread", len(y))
    picked: list[tuple[float, ...]] = []
    pool = qmc.LatinHypercube(d=dim, seed=seed).random(2000)
    for _ in range(count):
        gp = oracle.GP(x, y, reshape.KNOBS)
        best = pool[int(np.argmax(oracle.expected_improvement(gp, pool, float(y.min()))))]
        picked.append(tuple(np.round(best, 4).tolist()))
        # Believe the model's own guess for this one, so the next pick looks elsewhere.
        x, y = np.vstack([x, best]), np.append(y, gp.predict(best)[0])
    return Batch(picked, "oracle", len(y) - count)


def build(baseline: Path, units: list[tuple[float, ...]], prefix: str, out: Path) -> dict[str, Any]:
    """Write every legal variant and the unchanged car as design folders; explain the rest."""
    car = reshape.Car.load(baseline)
    shapes = {name: reshape.UNCHANGED for name in CONTROLS}
    shapes |= {f"v{i:02d}": unit for i, unit in enumerate(units, 1)}
    variants = []
    for name, unit in shapes.items():
        design = f"{prefix}_{name}"
        problems = reshape.reshape(car, unit, out / design)
        if problems:
            if name in CONTROLS:
                raise ValueError("the unchanged car fails its own checks: " + "; ".join(problems))
            shutil.rmtree(out / design)  # our own output; the reasons stay in the batch
        variants.append({"design": design, "unit": list(unit), "problems": problems})
    return {"baseline": baseline.name, "prefix": prefix, "variants": variants}


def _solved(folder: Path) -> dict[str, Any] | None:
    try:
        result = json.loads((folder / "daedalus_result.json").read_text())
        manifest = json.loads((folder / "daedalus_manifest.json").read_text())
    except (OSError, ValueError):
        return None
    area = float(manifest["reference"]["Aref_full_m2"])
    usable = result.get("succeeded") and result.get("acceptance") in ("pending_review", "accepted")
    return {
        "mesh_ok": bool(result.get("mesh_ok")),
        "cells": result.get("cells"),
        "acceptance": result.get("acceptance"),
        "reasons": result.get("reasons", []),
        "speed_m_s": manifest["config"]["speed_m_s"],
        "cda_m2": result["cd_mean"] * area if usable and result.get("cd_mean") else None,
    }


def report(batch: dict[str, Any], folder: Path) -> dict[str, Any]:
    """Rank a solved batch by drag area against the unchanged car, honest about mesh scatter."""
    rows: list[dict[str, Any]] = []
    for item in batch["variants"]:
        case = _solved(folder / item["design"])
        rows.append(
            {
                "design": item["design"],
                "name": item["design"].removeprefix(batch["prefix"] + "_"),
                "knobs": {
                    knob.name: value
                    for knob, value in zip(
                        reshape.KNOBS,
                        reshape.to_physical(np.array(item["unit"])).tolist(),
                        strict=True,
                    )
                },
                "legal": not item["problems"],
                "problems": item["problems"],
                **(case or {"mesh_ok": False, "cda_m2": None, "acceptance": "not_run"}),
                "change": None,
                "verdict": "not solved",
            }
        )
    controls = [r["cda_m2"] for r in rows if r["name"] in CONTROLS]
    solved = [c for c in controls if c is not None]
    base = float(np.mean(solved)) if solved else None
    noise = max(abs(solved[0] - solved[1]) / base, MIN_NOISE) if len(solved) == 2 and base else None
    ms, points = pointsmap.race_slopes(base) if base else (math.nan, math.nan)
    for row in rows:
        if row["problems"]:
            row["verdict"] = "illegal, not solved"
        elif row["cda_m2"] is None:
            row["verdict"] = "failed the solver checks" if row["mesh_ok"] else "did not mesh"
        elif base is None or noise is None:
            row["verdict"] = "no baseline to compare with"
        else:
            change = row["cda_m2"] / base - 1
            row |= {
                "change": change,
                "saves_ms": -change * base * ms,
                "gains_points": change * base * points,
            }
            clear = abs(change) > CLEAR_SIGNALS * noise
            row["verdict"] = (
                "original"
                if row["name"] in CONTROLS
                else ("less drag" if change < 0 else "more drag")
                if clear
                else "too close to call"
            )
    variants = [r for r in rows if r["name"] not in CONTROLS]
    variants.sort(key=lambda r: (r["cda_m2"] is None, r["cda_m2"] or 0.0))
    ready = sum(r["legal"] and r["mesh_ok"] for r in variants)
    return {
        "provenance": "simulated",
        "baseline": batch["baseline"],
        "prefix": batch["prefix"],
        "baseline_cda_m2": base,
        "mesh_noise": noise,
        "variants": variants,
        "controls": [r for r in rows if r["name"] in CONTROLS],
        "ready": ready,
        "go": bool(variants) and ready >= MIN_LEGAL_SHARE * len(variants),
    }


def markdown(result: dict[str, Any]) -> str:
    """The morning report."""
    variants = result["variants"]
    noise, base = result["mesh_noise"], result["baseline_cda_m2"]
    lines = [
        f"**Go-or-stop test: {'GO' if result['go'] else 'STOP'}**, "
        f"{result['ready']} of {len(variants)} variants are legal and mesh cleanly.",
        "",
        f"Original car: {base * 1e4:.3f} cm2. " if base else "The original car did not solve. ",
        f"The same car on a second mesh sets the scatter: {noise:.1%}. Changes under "
        f"{CLEAR_SIGNALS * noise:.1%} are too close to call."
        if noise
        else "Without both controls no variant can be compared.",
        "",
        "| Variant | "
        + " | ".join(k.name.replace("_", " ") for k in reshape.KNOBS)
        + " | CdA (cm2) | Change | ms saved | Result |",
        "|---|" + "---|" * (len(reshape.KNOBS) + 4),
    ]
    for row in variants:
        cda, change = row["cda_m2"], row["change"]
        lines.append(
            f"| {row['name']} | "
            + " | ".join(f"{v:+.2f}" for v in row["knobs"].values())
            + f" | {'-' if cda is None else format(cda * 1e4, '.3f')}"
            + f" | {'-' if change is None else format(change, '+.1%')}"
            + f" | {'-' if change is None else format(row['saves_ms'], '+.1f')}"
            + f" | {row['verdict']}{': ' + '; '.join(row['problems']) if row['problems'] else ''} |"
        )
    lines += ["", "Simulated. Every run waits for an engineer: nothing here is accepted."]
    return "\n".join(lines) + "\n"


def install(source: Path, root: Path) -> list[str]:
    """File downloaded designs and runs under the data folder, never overwriting anything."""
    added = []
    for kind, marker in (("designs", "factory.json"), ("runs", "daedalus_result.json")):
        for file in sorted(source.rglob(marker)):
            target = root / kind / file.parent.name
            if target.exists():
                continue
            shutil.copytree(file.parent, target)
            added.append(f"{kind}/{target.name}")
    for file in sorted(source.rglob("morning.json")):
        prefix = json.loads(file.read_text())["prefix"]
        target = root / "studies" / prefix
        if not target.exists():
            target.mkdir(parents=True)
            shutil.copyfile(file, target / "morning.json")
            added.append(f"studies/{prefix}")
    return added


def latest(root: Path) -> dict[str, Any] | None:
    """The newest installed morning report, with today's sign-off state of each run."""
    files = sorted((root / "studies").glob("*/morning.json"), key=lambda p: p.stat().st_mtime)
    if not files:
        return None
    result: dict[str, Any] = json.loads(files[-1].read_text())
    for row in result["variants"]:
        case = _solved(root / "runs" / row["design"])
        if case is not None:
            row["acceptance"] = case["acceptance"]
    return result


def main(argv: list[str]) -> int:
    from daedalus.paths import data_root

    p = argparse.ArgumentParser(prog="daedalus factory")
    sub = p.add_subparsers(dest="action", required=True)
    planner = sub.add_parser("plan", help="print the next batch as JSON for the workflow")
    planner.add_argument("--baseline", required=True)
    planner.add_argument("--count", type=int, default=MAX_VARIANTS)
    planner.add_argument("--seed", type=int, default=0)
    builder = sub.add_parser("build", help="write a batch of design folders")
    builder.add_argument("baseline", type=Path, help="design folder of the original car")
    builder.add_argument("out", type=Path)
    builder.add_argument("--units", required=True, help="JSON list of knob lists, from `plan`")
    builder.add_argument("--prefix", required=True)
    morning = sub.add_parser("report", help="rank a solved batch")
    morning.add_argument("batch", type=Path, help="batch.json from `build`")
    morning.add_argument("runs", type=Path)
    morning.add_argument("--out", type=Path, required=True)
    filing = sub.add_parser("install", help="file a downloaded batch under the data folder")
    filing.add_argument("folder", type=Path)
    args = p.parse_args(argv)
    if args.action == "plan":
        print(json.dumps(plan(data_root(), args.baseline, args.count, args.seed).units))
    elif args.action == "build":
        units = [tuple(float(v) for v in unit) for unit in json.loads(args.units)]
        if not 1 <= len(units) <= MAX_VARIANTS:
            p.error(f"a batch holds 1 to {MAX_VARIANTS} variants")
        batch = build(args.baseline, units, args.prefix, args.out)
        (args.out / "batch.json").write_text(json.dumps(batch, indent=2))
        print(json.dumps([v for v in batch["variants"] if not v["problems"]], indent=2))
    elif args.action == "report":
        result = report(json.loads(args.batch.read_text()), args.runs)
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "morning.json").write_text(json.dumps(result, indent=2, allow_nan=False))
        (args.out / "morning.md").write_text(markdown(result))
        return 0 if result["go"] else 1
    else:
        for name in install(args.folder, data_root()):
            print(f"added {name}")
    return 0
