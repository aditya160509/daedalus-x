"""Temporary: try stabilisation settings on one saved case."""

import json
import sys
from pathlib import Path

from daedalus import adjoint, cfd

VARIANTS = {
    "stop": [],
    "slow": [("pa 0.3;", "pa 0.15;"), ("Ua 0.4; ka 0.4; wa 0.4;", "Ua 0.2; ka 0.2; wa 0.2;")],
    "simple": [
        ("ADJ consistent yes", "consistent no"),
        ("Ua 0.4;", "Ua 0.6;"),
        ("pa 0.3;", "pa 0.2;"),
    ],
    "smooth": [("nSmooth 0;", "nSmooth 10;")],
    "extra": [("extraConvection 0;", "extraConvection 1;")],
    "uagradu": [("ATCModel standard;", "ATCModel UaGradU;")],
    "slow_smooth_extra": [
        ("pa 0.3;", "pa 0.15;"),
        ("Ua 0.4; ka 0.4; wa 0.4;", "Ua 0.2; ka 0.2; wa 0.2;"),
        ("nSmooth 0;", "nSmooth 5;"),
        ("extraConvection 0;", "extraConvection 1;"),
    ],
}
case, name = Path(sys.argv[1]), sys.argv[2]
original = adjoint.write_adjoint


def patched(folder: Path) -> dict[str, str]:
    fields = original(folder)
    for file in ("optimisationDict", "fvSolution", "../constant/adjointRASProperties"):
        path = folder / "system" / file
        text = path.read_text()
        head, sep, tail = text.partition("adjointManagers")
        tail = tail.replace("consistent yes", "ADJ consistent yes")
        text = head + sep + tail
        for a, b in VARIANTS[name]:
            text = text.replace(a, b)
        path.write_text(text.replace("ADJ consistent", "consistent"))
    return fields


adjoint.write_adjoint = patched
cfd._run(case, "decomposeLab", "decomposePar -force -latestTime", [])
print(json.dumps(adjoint.solve_adjoint(case, 4), indent=1))
