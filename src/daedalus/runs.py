"""A finished CFD case directory, read back as evidence."""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from daedalus import geometry
from daedalus.cfd import CaseConfig, variants


@dataclass(frozen=True)
class AcceptedRun:
    """An accepted solved case: the drag area it proves and the surfaces it solved."""

    case: Path
    manifest: dict[str, Any]
    result: dict[str, Any]

    @property
    def speed_m_s(self) -> float:
        return float(self.manifest["reference"]["U_m_s"])

    @property
    def area_m2(self) -> float:
        return float(self.manifest["reference"]["Aref_full_m2"])

    @property
    def cd(self) -> float:
        mean = self.result.get("cd_mean")
        return float(mean if mean is not None else self.result["cd"])

    @property
    def cda_m2(self) -> float:
        return self.cd * self.area_m2

    @property
    def surface_hashes(self) -> dict[str, str]:
        folder = self.case / "constant/triSurface"
        return {p.name: geometry.sha256_file(p) for p in folder.glob("*.stl")}

    def solved_for(self, design_dir: Path) -> bool:
        """True when this case solved exactly the surfaces the design folder produced."""
        source = {p.name: geometry.sha256_file(p) for p in (design_dir / "cfd").glob("*.stl")}
        return bool(source) and source == self.surface_hashes


def accepted_run(case: Path) -> AcceptedRun:
    """Read a case that passed the acceptance gate, or explain why it is not evidence."""
    try:
        result = json.loads((case / "daedalus_result.json").read_text())
        manifest = json.loads((case / "daedalus_manifest.json").read_text())
    except (OSError, ValueError) as exc:
        raise ValueError(f"{case.name} has no readable CFD result") from exc
    if not result.get("succeeded") or result.get("acceptance") != "accepted":
        raise ValueError(f"{case.name} is not an accepted completed CFD run")
    run = AcceptedRun(case=case, manifest=manifest, result=result)
    if not (run.area_m2 > 0 and run.cd > 0 and math.isfinite(run.cda_m2)):
        raise ValueError(f"{case.name} has no positive accepted drag area")
    return run


def accept(case: Path, reviewer: str, note: str) -> AcceptedRun:
    """Record an engineer's sign-off, the only way a run becomes evidence.

    The solver's own gates stop at `pending_review`; a person decides the rest.
    """
    if not reviewer.strip() or not note.strip():
        raise ValueError("acceptance needs a reviewer and a note saying what was checked")
    path = case / "daedalus_result.json"
    try:
        result = json.loads(path.read_text())
        config = json.loads((case / "daedalus_manifest.json").read_text())["config"]
    except (OSError, ValueError, KeyError) as exc:
        raise ValueError(f"{case.name} has no readable CFD result") from exc
    if not result.get("succeeded") or result.get("acceptance") != "pending_review":
        raise ValueError(f"{case.name} did not pass the solver gates, so it cannot be accepted")
    if found := variants(config):
        raise ValueError(f"{case.name} is a study variant ({', '.join(found)}), not a baseline")
    final = CaseConfig()
    if (
        config["base_cell_m"] > final.base_cell_m
        or tuple(config["surface_level"]) < final.surface_level
        or tuple(config["wing_level"]) < final.wing_level
    ):
        raise ValueError(f"{case.name} used a screening mesh; accept a final-fidelity run")
    result |= {"acceptance": "accepted", "reviewer": reviewer.strip(), "review_note": note.strip()}
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(result, indent=2))
    os.replace(temporary, path)
    return accepted_run(case)
