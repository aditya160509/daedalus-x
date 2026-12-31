"""CAD tools: wall thickness (107), manufacturing (108), extra rule checks (114)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from daedalus import offload, oracle, parametric, pointsplan, snapshots
from daedalus.lab import core
from daedalus.lab.core import Field, Report, Tool, Values, fmt, num, stat, table
from daedalus.paths import data_root, item_dir

DEFAULT_CAR = "garuda_nf26_v2"
DESIGN = Field("design", "Design", "design", "")
CUTTER = Field("cutter_mm", "Smallest cutter diameter", default=3, unit="mm", min=0.5, max=20)
SAMPLED = "Sampled points on the CAD body; a very small feature can be missed."


def design_dir(design: str) -> Path:
    path = item_dir("designs", design or DEFAULT_CAR)
    if not (path / "geometry.json").is_file():
        raise ValueError(f"design {design or DEFAULT_CAR} has no imported geometry")
    return path


def source_step(directory: Path) -> Path:
    own = directory / "source.step"
    if own.is_file():
        return own
    raise ValueError("this design has no source.step, so its solids cannot be measured")


@lru_cache(maxsize=8)
def _analyse(step: Path, stamp: int, cutter_mm: float) -> dict[str, Any]:
    result: dict[str, Any] = offload.call(
        "daedalus.lab.cad_analysis:analyse", step, step.parent / "geometry.json", cutter_mm
    )
    return result


def analysis(values: Values, cutter_mm: float = 3.0) -> dict[str, Any]:
    step = source_step(design_dir(core.text(values, "design")))
    return _analyse(step, step.stat().st_mtime_ns, cutter_mm)


def _places(title: str, places: list[list[float]], value: str) -> core.Table:
    header = ["x mm", "y mm", "z mm", value][: len(places[0]) if places else 4]
    return table(title, header, [[f"{v:g}" for v in p] for p in places])


def wall(values: Values) -> Report:
    a = analysis(values)
    thinnest = a["thinnest_mm"]
    ok = a["below_3_5_percent"] == 0
    proof = f"Rule T2.7.1: 3.5 mm minimum body thickness. Rays through the CAD body. {SAMPLED}"
    return core.report(
        "estimated",
        stats=[
            stat(
                "Body under 3.5 mm",
                fmt(a["below_3_5_percent"], 1),
                "% of surface",
                proof,
                "ok" if ok else "risk",
            ),
            stat("Thinnest found", fmt(thinnest, 2), "mm", proof),
            stat("2% of walls are under", fmt(a["typical_thin_mm"], 2), "mm", proof),
        ],
        tables=[_places("Thinnest places", a["thin_places"], "Wall mm")]
        if a["thin_places"]
        else [],
        notes=[
            "Sharp edges and ribs can read thin where the rule would not apply: check each place "
            "in CAD.",
        ],
    )


def manufacturing(values: Values) -> Report:
    a = analysis(values, num(values, "cutter_mm"))
    proof = f"Straight-tool visibility test on the CAD body. {SAMPLED}"
    tables = []
    if a["unreachable_places"]:
        tables.append(_places("Places no side reaches", a["unreachable_places"], ""))
    if a["narrow_places"]:
        tables.append(_places("Slots narrower than the cutter", a["narrow_places"], "Gap mm"))
    return core.report(
        "estimated",
        stats=[
            stat(
                "Missed cutting from left and right",
                fmt(a["unreachable_two_sides_percent"], 1),
                "% of surface",
                proof,
            ),
            stat(
                "Missed even with top and bottom",
                fmt(a["unreachable_four_sides_percent"], 1),
                "% of surface",
                proof,
                "ok" if a["unreachable_four_sides_percent"] < 0.5 else "risk",
            ),
            stat("Slots too narrow", fmt(a["narrow_percent"], 1), "% of surface", proof),
        ],
        tables=tables,
        notes=[
            "Covers the body block only; printed parts are not machined.",
            "The cartridge chamber is drilled, so it is left out. Tool length and holders are not "
            "checked.",
        ],
    )


def extra_rules(values: Values) -> Report:
    a = analysis(values)
    rows: list[list[str]] = []

    def check(
        rule: str, what: str, value: float | None, low: float | None, high: float | None, unit: str
    ) -> None:
        if value is None:
            rows.append([rule, what, "not found", "", "check by hand"])
            return
        passed = (low is None or value >= low - 0.005) and (high is None or value <= high + 0.005)
        limit = " to ".join(f"{v:g}" for v in (low, high) if v is not None)
        if low is None or high is None:
            limit = f"{'at least' if high is None else 'at most'} {limit}"
        rows.append(
            [
                rule,
                what,
                f"{value:.2f} {unit}",
                f"{limit} {unit}",
                "pass in CAD" if passed else "FAIL",
            ]
        )

    chamber = a["chamber"] or {}
    check("T5.1", "Chamber diameter", chamber.get("diameter_mm"), 18.0, 18.5, "mm")
    check("T5.3", "Chamber depth", chamber.get("depth_mm"), 45.0, 58.0, "mm")
    check("T5.4", "Chamber angle", chamber.get("angle_deg"), None, 3.0, "deg")
    check("T5.5", "Chamber wall", a["chamber_wall_mm"], 3.5, None, "mm")
    for group, rule in (("front_wing", "T8.6.2"), ("rear_wing", "T9.5.2")):
        low, high = a["wing_chords_mm"].get(group, (None, None))
        name = group.replace("_", " ").capitalize()
        check(rule, f"{name} shortest chord", low, 15.0, 25.0, "mm")
        check(rule, f"{name} longest chord", high, 15.0, 25.0, "mm")
    check("App. ix", "Halo bottom above track", a["halo_bottom_mm"], 23.5, 24.5, "mm")
    failed = sum(r[4] == "FAIL" for r in rows)
    return core.report(
        "estimated",
        stats=[
            stat(
                "Failed in CAD",
                str(failed),
                "checks",
                "Measured on the CAD solids, not the built car.",
                "risk" if failed else "ok",
            )
        ],
        tables=[
            table("Extra rule checks", ["Rule", "Check", "CAD value", "Limit", "Result"], rows)
        ],
        notes=[
            "Wing chord is sliced between 35% and 92% of the half span, away from supports.",
            "The halo must also be the official part, unchanged: check by hand.",
        ],
    )


# 113 Design snapshots
def snapshot_list(values: Values) -> Report:
    found = snapshots.listing(data_root())
    if not found:
        return core.empty("No snapshots yet. Pick a design and press Save to keep one.")
    return core.report(
        "estimated",
        stats=[stat("Snapshots", str(len(found)), proof="Hashed copies in the evidence store.")],
        tables=[
            table(
                "Saved designs",
                ["When (UTC)", "Design", "Why", "Hash"],
                [[s["when"], s["design"], s["reason"], s["hash"]] for s in found],
            )
        ],
        notes=["A snapshot is also taken whenever a CFD run of a design is queued."],
    )


def take_snapshot(values: Values) -> None:
    design = design_dir(core.text(values, "design")).name
    snapshots.take(data_root(), design, core.text(values, "reason") or "saved by hand")


# 111 Live shape sliders
def _profile(unit: tuple[float, ...]) -> core.Series:
    """Side outline of the study car's body."""
    _, _, nose, chord = oracle.to_physical(np.array(unit)).tolist()
    d = parametric.STUDY_DIMENSIONS
    x = [0, 20, 85, d.length_mm, d.length_mm, 85, 20, 0, 0]
    z = [5, 3 + nose, d.height_mm, d.height_mm, 3, 3, 3, 3, 5]
    return core.series(f"body (rear wing {chord:.0f} mm chord)", x, z)


def shape(values: Values) -> Report:
    unit = tuple((num(values, v.name) - v.low) / (v.high - v.low) for v in oracle.VARIABLES)
    legal = bool(parametric.feasible(np.array(unit))[0])
    observations = oracle.Campaign(data_root()).load()
    gp = oracle.GP(
        np.array([o.params for o in observations]), np.array([o.cda_m2 for o in observations])
    )
    mean, sd = gp.predict(np.array([unit]))
    cda, spread = max(float(mean[0]), 1e-5), float(sd[0])
    time_s = float(pointsplan.nominal_times(np.full(1, cda), pointsplan.no_noise(1))[0])
    volume = float(parametric.shaped_volume_mm3(np.array(unit))[0])
    synthetic = observations[0].provenance == "synthetic"
    proof = "Drag model trained on " + (
        "synthetic practice data: not a real result." if synthetic else "accepted CFD."
    )
    return core.report(
        "synthetic" if synthetic else "predicted",
        stats=[
            stat(
                "Rules",
                "inside limits" if legal else "outside limits",
                proof="Study-family limits; rear wing chord must be 15 to 25 mm.",
                tone="ok" if legal else "risk",
            ),
            stat("Drag area", f"{cda * 1e4:.1f} ± {spread * 1e4:.1f}", "cm²", proof),
            stat("Race time", fmt(time_s), "s", proof),
            stat("Shaped volume", fmt(volume / 1000, 1), "cm³"),
        ],
        charts=[core.chart("Side outline", "x mm", "z mm", _profile(unit))],
        notes=[
            "This changes the simple study car, not Garuda. Build it to get real CAD and rules."
        ],
        build_unit=[float(u) for u in unit] if legal else None,
    )


# 122 3D stress (solved on GitHub Actions)
def stress_results(values: Values) -> Report:
    design = design_dir(core.text(values, "design")).name
    path = data_root() / "stress" / design / "stress.json"
    if not path.is_file():
        return core.empty(
            f"No stress run for {design} yet. Start the 'stress' workflow on GitHub, then "
            f"download its result into data/stress/{design}/."
        )
    run = json.loads(path.read_text())
    proof = (
        f"CalculiX, {run['elements']} elements of {run['element_mm']} mm. Loads are assumed, and "
        f"foam stiffness is assumed at {run['youngs_mpa']} MPa: movement scales with it."
    )
    cases = run["cases"]
    return core.report(
        "simulated",
        stats=[
            stat("Largest movement", fmt(max(c["max_move_mm"] for c in cases), 3), "mm", proof),
            stat(
                "High stress",
                fmt(max(c["stress_p99_mpa"] for c in cases), 3),
                "MPa",
                "99 in 100 points are below this. " + proof,
            ),
        ],
        tables=[
            table(
                "Load cases",
                ["Case", "Movement mm", "Stress MPa (99%)", "Peak MPa"],
                [
                    [
                        c["name"],
                        fmt(c["max_move_mm"], 3),
                        fmt(c["stress_p99_mpa"], 3),
                        fmt(c["stress_max_mpa"], 3),
                    ]
                    for c in cases
                ],
            )
        ],
        notes=[
            "Peak stress sits at supports and load points and is not reliable.",
            "Every part in the body group, halo and ballast too, is treated as foam.",
        ],
    )


TOOLS = (
    Tool(
        "wall",
        "Car design",
        "Wall thickness",
        "The 3.5 mm body minimum, checked in CAD.",
        wall,
        (DESIGN,),
    ),
    Tool(
        "machining",
        "Car design",
        "Manufacturing",
        "Places the CNC cutter cannot reach or fit.",
        manufacturing,
        (DESIGN, CUTTER),
    ),
    Tool(
        "rules",
        "Car design",
        "Extra rule checks",
        "Cartridge chamber, wing chords and halo.",
        extra_rules,
        (DESIGN,),
    ),
    Tool(
        "shape",
        "Car design",
        "Shape sliders",
        "Change the study car and see drag, time and limits at once.",
        shape,
        tuple(
            Field(
                v.name,
                v.name.replace("_", " ").capitalize(),
                "slider",
                round((v.low + v.high) / 2, 2),
                v.unit,
                v.low,
                v.high,
            )
            for v in oracle.VARIABLES
        ),
    ),
    Tool(
        "snapshots",
        "Car design",
        "Design snapshots",
        "Keep a hashed copy of a design before testing it.",
        snapshot_list,
        (DESIGN, Field("reason", "Why this one", "text", "")),
        on_save=take_snapshot,
    ),
    Tool(
        "stress",
        "Car design",
        "3D stress",
        "CalculiX results for the body under handling loads.",
        stress_results,
        (DESIGN,),
    ),
)
