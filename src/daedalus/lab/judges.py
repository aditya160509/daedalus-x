"""For the judges: what failed (161) and a rule-based challenge built from stored evidence (162)."""

from __future__ import annotations

import json
from typing import Any

from daedalus import contracts as c
from daedalus import forge, oracle, predictions
from daedalus.lab import core
from daedalus.lab.core import Field, Report, Tool, Values, stat, table
from daedalus.lab.design import DEFAULT_CAR
from daedalus.paths import data_root
from daedalus.store import EvidenceStore


def cfd_runs() -> list[dict[str, Any]]:
    """Every saved CFD result with its run id."""
    out = []
    for path in sorted((data_root() / "runs").glob("*/daedalus_result.json")):
        try:
            out.append({"run": path.parent.name, **json.loads(path.read_text())})
        except (OSError, ValueError):
            out.append({"run": path.parent.name, "acceptance": "unreadable", "reasons": []})
    return out


def what_went_wrong(values: Values) -> Report:
    rows: list[list[str]] = []
    for run in cfd_runs():
        if run.get("acceptance") == "rejected":
            why = "; ".join(str(r).split("; see ")[0] for r in run.get("reasons", []))
            rows.append([f"CFD run {run['run']}", why or "rejected", "not used as evidence"])
    with EvidenceStore(data_root()) as store:
        for p in predictions.league(store)["predictions"]:
            if not p["inside_interval"]:
                rows.append(
                    [
                        f"Prediction for {p['design_id']}",
                        f"measured {p['measured_s']:.3f} s, outside the sealed range "
                        f"({p['error_ms']:+.0f} ms)",
                        "kept on record",
                    ]
                )
    for row in core.rows(values, "ideas"):
        rows.append([str(row["idea"]), str(row["what_happened"]), str(row["what_changed"])])
    if not rows:
        return core.empty("Nothing has failed on record yet. Add ideas the team dropped.")
    return core.report(
        "measured",
        stats=[
            stat(
                "Failures on record",
                str(len(rows)),
                proof="Rejected CFD runs, missed sealed predictions and the team's own notes.",
            )
        ],
        tables=[table("What we got wrong", ["What", "What happened", "What changed"], rows)],
    )


def status() -> dict[str, dict[str, object]]:
    """Item 110: legal, accepted CFD and calibrated, each with the reason."""
    accepted = sum(r.get("acceptance") == "accepted" for r in cfd_runs())
    with EvidenceStore(data_root()) as store:
        studies = sum(1 for _ in store.records(c.CalibrationStudy))
    failing, manual, total = legality()
    return {
        "legal": {
            "ok": total > 0 and not failing and manual == 0,
            "detail": f"{len(failing)} failing in CAD, {manual} of {total} need a manual check",
        },
        "cfd": {"ok": accepted > 0, "detail": f"{accepted} accepted CFD runs"},
        "calibrated": {"ok": studies > 0, "detail": f"{studies} saved calibrations"},
    }


def legality() -> tuple[list[str], int, int]:
    """Rules failing in CAD, rules needing a person, and all rules, for the team car."""
    car = data_root() / "designs" / DEFAULT_CAR
    if not (car / "geometry.json").is_file():
        return [], 0, 0
    checks = forge.check_design(car, forge.RULEBOOK)
    failing = [ch.rule_id for ch in checks if ch.state == "fail_cad"]
    return failing, sum(ch.state == "manual_review" for ch in checks), len(checks)


def challenge(_: Values) -> Report:
    """Fixed questions, each answered or left open by the evidence on disk. No model is used."""
    runs = cfd_runs()
    accepted = sum(r.get("acceptance") == "accepted" for r in runs)
    observations = oracle.Campaign(data_root()).load()
    synthetic = all(o.provenance == "synthetic" for o in observations)
    with EvidenceStore(data_root()) as store:
        studies = sum(1 for _ in store.records(c.CalibrationStudy))
        league = predictions.league(store)
        measured = sum(o.provenance == c.Provenance.MEASURED for o in store.records(c.Observation))
    failing, manual, total = legality()

    points = [
        (
            "Where is one accepted CFD result?",
            accepted > 0,
            f"{accepted} accepted of {len(runs)} saved runs.",
            "A final-mesh run signed off by an engineer.",
        ),
        (
            "Is your optimiser learning from real data?",
            not synthetic,
            "It trains on synthetic practice data."
            if synthetic
            else f"{len(observations)} accepted results.",
            "Accepted CFD for the designs it compares.",
        ),
        (
            "Why believe your race times?",
            studies > 0,
            f"{studies} saved calibrations.",
            "Fit drag and friction to measured track times.",
        ),
        (
            "Has a prediction ever been tested in public?",
            league["scored"] > 0,
            f"{league['scored']} sealed predictions scored, {league['awaiting_result']} waiting.",
            "Seal a time, run the car, record the result.",
        ),
        (
            "Which of your inputs did you measure?",
            measured > 0,
            f"{measured} measured readings saved.",
            "Weigh parts and enter the readings.",
        ),
        (
            "Is the car legal?",
            total > 0 and not failing and manual == 0,
            f"{len(failing)} failing in CAD, {manual} of {total} rules need a manual check.",
            "Fix failures and sign the manual checklist.",
        ),
        (
            "Can a stopwatch even see your aero gains?",
            False,
            "In our model 1% less drag is about 1.6 ms; run times vary by about 35 ms "
            "(docs/RESEARCH.md).",
            "Measure drag, thrust and friction separately, or run many paired launches.",
        ),
    ]
    open_count = sum(not p[1] for p in points)
    return core.report(
        "estimated",
        stats=[
            stat(
                "Open challenges",
                str(open_count),
                f"of {len(points)}",
                "Fixed rules read the stored evidence; no AI model is involved.",
                "risk" if open_count else "ok",
            )
        ],
        tables=[
            table(
                "The case against us",
                ["Challenge", "Status", "Evidence", "What would answer it"],
                [[q, "answered" if ok else "OPEN", why, fix] for q, ok, why, fix in points],
            )
        ],
    )


TOOLS = (
    Tool(
        "challenger",
        "For judges",
        "Challenge our decisions",
        "Hard questions, answered only by what is stored.",
        challenge,
    ),
    Tool(
        "wrong",
        "For judges",
        "What we got wrong",
        "Failed runs, missed predictions and dropped ideas.",
        what_went_wrong,
        (
            Field(
                "ideas",
                "Ideas we dropped",
                "csv",
                columns=("idea$", "what_happened$", "what_changed$"),
                help="idea,what_happened,what_changed (use quotes around commas)",
            ),
        ),
    ),
)
