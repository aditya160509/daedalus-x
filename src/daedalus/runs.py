"""A finished CFD case directory, read back as evidence."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from daedalus import geometry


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
