"""Only a reviewed, final-fidelity run that passed the solver gates becomes evidence."""

import json
from dataclasses import asdict
from pathlib import Path

import pytest

from daedalus import runs
from daedalus.cfd import CaseConfig


def write_run(case: Path, fidelity: str = "final", **result: object) -> Path:
    case.mkdir()
    manifest = {
        "config": asdict(CaseConfig.preset(fidelity)),
        "reference": {"Aref_full_m2": 0.002, "U_m_s": 20},
    }
    (case / "daedalus_manifest.json").write_text(json.dumps(manifest))
    solved = {"succeeded": True, "acceptance": "pending_review", "cd": 0.5} | result
    (case / "daedalus_result.json").write_text(json.dumps(solved))
    return case


def test_sign_off_turns_a_gated_run_into_evidence(tmp_path: Path) -> None:
    case = write_run(tmp_path / "good")
    with pytest.raises(ValueError, match="not an accepted"):
        runs.accepted_run(case)
    assert runs.accept(case, "Krishna", "mesh study converged").cda_m2 == pytest.approx(0.001)
    saved = json.loads((case / "daedalus_result.json").read_text())
    assert (saved["reviewer"], saved["review_note"]) == ("Krishna", "mesh study converged")


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ({"acceptance": "rejected"}, "solver gates"),
        ({"succeeded": False}, "solver gates"),
        ({"fidelity": "quick"}, "screening mesh"),
    ],
)
def test_bad_runs_cannot_be_signed_off(
    tmp_path: Path, case: dict[str, object], message: str
) -> None:
    run = write_run(tmp_path / "bad", **case)
    before = (run / "daedalus_result.json").read_text()
    with pytest.raises(ValueError, match=message):
        runs.accept(run, "Krishna", "looks fine")
    assert (run / "daedalus_result.json").read_text() == before


def test_sign_off_needs_a_name_and_a_reason(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="reviewer"):
        runs.accept(write_run(tmp_path / "good"), " ", "note")
