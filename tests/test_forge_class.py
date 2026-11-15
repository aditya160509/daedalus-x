"""Class-aware FORGE: class totals, rectification, multiplicity, guard band and eligibility.

Checks and geometry here are synthetic; they exercise the scoring logic, not the real car.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from scipy.stats import norm

from daedalus import forge
from daedalus.api import app
from daedalus.forge_class import (
    DEFAULT_GUARD_BAND,
    ForgeClassError,
    class_risk,
    class_summary,
    guarded_state,
)

BOOK_PATH = Path(__file__).resolve().parents[1] / "rulebooks" / "stem-racing-india-nf-2025-26.yaml"
NO_GUARD = {"mm": 0.0}
# Technical Regulations T2.5.2: the rules with proportional penalties
PROPORTIONAL = {
    "T3.4",
    "T3.5",
    "T3.6",
    "T3.7",
    "T5.2",
    "T5.6",
    "T7.2.1",
    "T7.2.2",
    "T7.3",
    "T7.4.1",
    "T7.4.2",
    "T7.5-F",
    "T7.5-R",
    "T7.11",
    "T8.6.1",
    "T8.6.2",
    "T8.6.3",
    "T9.5.1",
    "T9.5.2",
    "T9.5.3",
    "T9.5.4",
}


def check(
    rule_id: str,
    value: float | None,
    *,
    lo: float | None = None,
    hi: float | None = None,
    penalty: str = "10 pts",
    rule_class: forge.RuleClass = "general",
    rectify: bool = False,
    count: int = 1,
    one_wheel_general: bool = False,
) -> forge.Check:
    margin = None
    state: forge.State = "manual_review"
    if value is not None:
        margin = min(
            value - lo if lo is not None else float("inf"),
            hi - value if hi is not None else float("inf"),
        )
        state = "fail_cad" if margin < 0 else "at_risk" if margin < 1.0 else "pass_cad_only"
    return forge.Check(
        rule_id,
        rule_id,
        1,
        "mm",
        value,
        lo,
        hi,
        margin,
        state,
        penalty,
        (),
        "",
        rule_class=rule_class,
        rectify=rectify,
        per=forge.penalty_per(penalty),
        count=count,
        one_wheel_general=one_wheel_general,
    )


def test_rulebook_matches_the_regulation_recount() -> None:
    rules = forge.load_rulebook(BOOK_PATH)["rules"]
    assert isinstance(rules, list)
    ids = [r["id"] for r in rules]
    assert len(ids) == len(set(ids)) == 80
    classes = [r["class"] for r in rules]
    assert {c: classes.count(c) for c in set(classes)} == {
        "general": 38,
        "performance": 31,
        "safety": 11,
    }
    assert {r["id"] for r in rules if "PP" in r["penalty"]} == PROPORTIONAL


def test_rulebook_wheel_counts_and_reclassification_flags() -> None:
    rules = {r["id"]: r for r in forge.load_rulebook(BOOK_PATH)["rules"]}  # type: ignore[union-attr]
    for rule_id in ("T7.4.1", "T7.4.2", "T7.5-F", "T7.5-R"):
        assert rules[rule_id]["count"] == 2 and rules[rule_id]["one_wheel_general"] is True
    for rule_id in ("T7.6", "T7.7", "T7.8", "T7.10", "T7.13"):
        assert rules[rule_id]["count"] == 4
    assert forge.penalty_per("2.5 pts/mm per wheel PP") == "wheel"
    assert forge.penalty_per("2.5 pts/mm per axle PP") == "axle"
    assert forge.penalty_per("5 pts each") == "each"
    assert forge.penalty_per("5 pts/mm PP") == "car"


def test_run_checks_carries_class_fields_from_the_rulebook() -> None:
    geometry: dict[str, object] = {
        "parts": [
            {
                "label": "Main",
                "group": "body",
                "bbox_min_m": [0, 0, 0.003],
                "bbox_max_m": [0.2, 0.07, 0.05],
            }
        ]
    }
    by_id = {c.rule_id: c for c in forge.run_checks(forge.load_rulebook(BOOK_PATH), geometry)}
    assert by_id["T7.5-F"].rule_class == "performance" and by_id["T7.5-F"].per == "wheel"
    assert by_id["T7.5-F"].count == 2 and by_id["T7.5-F"].one_wheel_general
    assert by_id["T4.4.4"].rule_class == "safety" and by_id["T4.4.4"].rectify
    assert by_id["T3.4"].rule_class == "general" and by_id["T3.4"].per == "car"


def test_guard_band_turns_a_thin_margin_into_an_exposure() -> None:
    thin = check("A", 15.05, lo=15.0)
    assert guarded_state(thin, 0.0) == "at_risk"
    assert guarded_state(thin, 0.1) == "guard_band"
    assert guarded_state(check("B", 14.9, lo=15.0), 0.1) == "fail_cad"
    assert guarded_state(check("C", None, lo=15.0), 0.1) == "manual_review"
    summary = class_summary([thin])
    assert summary.rows[0].guarded_margin == pytest.approx(-0.05)
    assert summary.failing_points == 0.0 and summary.exposed_points == 20.0
    assert summary.guard_band == DEFAULT_GUARD_BAND and summary.guard_band_source == "estimated"


def test_failure_is_charged_per_wheel_and_per_car() -> None:
    wheel = check(
        "T7.5-F",
        26.4,
        lo=28.0,
        hi=32.0,
        penalty="2.5 pts/mm per wheel PP",
        rule_class="performance",
        count=2,
        one_wheel_general=True,
    )
    summary = class_summary([wheel], guard_band=NO_GUARD)
    # 1.6 mm under rounds up to 2 mm: 2.5 x 2 mm x 2 wheels x 2 cars
    assert summary.failing_points == 20.0
    assert class_summary([wheel], guard_band=NO_GUARD, cars=1).failing_points == 10.0
    assert summary.points_kept == 80.0


def test_rectified_safety_fault_costs_half() -> None:
    safety = check(
        "T4.4.4", 36.0, lo=33.0, hi=35.0, penalty="5 pts", rule_class="safety", rectify=True
    )
    general = check("T3.4", 86.5, lo=65.0, hi=85.0, penalty="5 pts/mm PP")
    summary = class_summary([safety, general], guard_band=NO_GUARD)
    assert summary.failing_points == 10.0 + 20.0
    assert summary.failing_points_if_rectified == 5.0 + 20.0
    assert summary.rectifiable_failures == ("T4.4.4",) and summary.safety_failures == ("T4.4.4",)
    by_class = {total.rule_class: total for total in summary.classes}
    assert by_class["safety"].failing_points_if_rectified == 5.0
    assert by_class["general"].failing == 1 and by_class["performance"].rules == 0


def test_performance_failure_removes_award_eligibility() -> None:
    legal = check(
        "T7.3", 130.0, lo=120.0, hi=140.0, penalty="5 pts/mm PP", rule_class="performance"
    )
    unverified = check("T4.2", None, penalty="25 pts", rule_class="performance")
    clean = class_summary([legal, unverified])
    assert clean.award_eligibility == "no_cad_failure"
    assert clean.performance_rules_unverified == 1 and not clean.knockout_round_one_only

    short = check(
        "T7.3", 118.5, lo=120.0, hi=140.0, penalty="5 pts/mm PP", rule_class="performance"
    )
    failed = class_summary([short, unverified])
    assert failed.award_eligibility == "ineligible"
    assert failed.performance_failures == ("T7.3",) and failed.knockout_round_one_only
    assert not class_summary([short], cars=1).knockout_round_one_only


def test_unstated_and_each_penalties_are_flagged_not_invented() -> None:
    unstated = check("T2.7.1-L", 206.0, hi=205.0, penalty="not stated in the text")
    each = check("T8.2", 41.0, hi=40.0, penalty="5 pts each")
    summary = class_summary([unstated, each], guard_band=NO_GUARD)
    rows = {row.rule_id: row for row in summary.rows}
    assert rows["T2.7.1-L"].points is None and summary.unquantified_rules == ("T2.7.1-L",)
    assert rows["T8.2"].count_is_minimum and rows["T8.2"].points == 10.0


def test_risk_matches_the_normal_distribution() -> None:
    risk = class_risk(
        [check("A", 15.0, lo=15.0, penalty="10 pts")], sigma_mm=0.2, guard_band=NO_GUARD, cars=1
    )
    assert risk.car_legal_probability == pytest.approx(0.5)
    assert risk.expected_points == pytest.approx(5.0)
    proportional = class_risk(
        [check("A", 0.0, lo=0.0, penalty="2 pts/mm PP")], sigma_mm=0.5, guard_band=NO_GUARD, cars=1
    )
    expected = 2.0 * sum(norm.cdf(-k / 0.5) for k in range(10))
    assert proportional.expected_points == pytest.approx(expected)
    assert proportional.expected_points == pytest.approx(1.046, abs=0.002)


def test_guard_band_and_extra_cars_lower_the_legal_probability() -> None:
    rule = [check("A", 15.3, lo=15.0, penalty="10 pts")]
    loose = class_risk(rule, sigma_mm=0.1, guard_band=NO_GUARD, cars=1)
    guarded = class_risk(rule, sigma_mm=0.1, guard_band={"mm": 0.1}, cars=1)
    assert guarded.car_legal_probability < loose.car_legal_probability
    assert guarded.car_legal_probability == pytest.approx(float(norm.cdf(2.0)))
    team = class_risk(rule, sigma_mm=0.1, guard_band=NO_GUARD)
    assert team.team_legal_probability == pytest.approx(loose.car_legal_probability**2)
    assert team.expected_points == pytest.approx(2 * loose.expected_points)


def test_one_wheel_outside_stays_general_in_the_risk_model() -> None:
    wheel = check(
        "T7.5-F",
        28.0,
        lo=28.0,
        penalty="2.5 pts per wheel",
        rule_class="performance",
        count=2,
        one_wheel_general=True,
    )
    risk = class_risk([wheel], sigma_mm=0.1, guard_band=NO_GUARD, cars=2)
    # each wheel fails half the time; only both wheels failing is the Performance failure
    assert risk.car_legal_probability == pytest.approx(0.25)
    assert risk.car_performance_compliant_probability == pytest.approx(0.75)
    assert risk.knockout_round_one_only_probability == pytest.approx(0.25**2)
    assert risk.expected_points == pytest.approx(2.5 * 0.5 * 2 * 2)
    strict = class_risk(
        [check("T7.3", 120.0, lo=120.0, rule_class="performance")],
        sigma_mm=0.1,
        guard_band=NO_GUARD,
        cars=1,
    )
    assert strict.car_performance_compliant_probability == pytest.approx(0.5)


def test_values_override_scores_a_variant_and_rectification_halves_it() -> None:
    rule = check(
        "T5.6", 8.0, lo=5.0, penalty="10 pts/mm PP", rule_class="performance", rectify=True
    )
    base = class_risk([rule], sigma_mm=0.2, cars=1)
    moved = class_risk([rule], sigma_mm=0.2, cars=1, values={"T5.6": 5.0})
    assert base.expected_points < 1e-6
    assert moved.expected_points > 4.0
    assert moved.expected_points_if_rectified == pytest.approx(moved.expected_points / 2)
    assert moved.expected_points_by_class["performance"] == pytest.approx(moved.expected_points)


def test_excluded_rules_and_bad_inputs() -> None:
    checks = [check("A", 15.5, lo=15.0), check("MANUAL", None, lo=1.0)]
    risk = class_risk(checks, sigma_mm=0.1)
    assert risk.excluded_rules == 1 and [r.rule_id for r in risk.rules] == ["A"]
    assert risk.to_mapping()["rules"]
    with pytest.raises(ForgeClassError, match="unknown rule"):
        class_risk(checks, sigma_mm=0.1, values={"B": 1.0})
    with pytest.raises(ForgeClassError, match="sigma_mm"):
        class_risk(checks, sigma_mm=0.0)
    with pytest.raises(ForgeClassError, match="no rule"):
        class_risk([check("MANUAL", None, lo=1.0)], sigma_mm=0.1)
    with pytest.raises(ForgeClassError, match="guard band"):
        class_summary(checks, guard_band={"mm": -1.0})
    with pytest.raises(ForgeClassError, match="cars"):
        class_summary(checks, cars=3)


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("DAEDALUS_DATA", str(tmp_path))
    design = tmp_path / "designs/car_a"
    design.mkdir(parents=True)
    (design / "geometry.json").write_text(
        json.dumps(
            {
                "source_file": "car.step",
                "source_sha256": "sha256:" + "0" * 64,
                "parts": [
                    {
                        "label": "Main",
                        "group": "body",
                        "bbox_min_m": [0.0, 0.0, 0.003],
                        "bbox_max_m": [0.2, 0.0865, 0.05],
                    }
                ],
                "groups": {"body": ["Main"]},
            }
        )
    )
    return TestClient(app)


def test_api_returns_class_summary_and_risk(client: TestClient) -> None:
    response = client.get("/v1/forge/classes", params={"design": "car_a", "guard_mm": 0.2})
    assert response.status_code == 200
    body = response.json()
    assert body["provenance"] == "estimated"
    summary = body["summary"]
    assert summary["guard_band"]["mm"] == 0.2 and summary["cars"] == 2
    rows = {row["rule_id"]: row for row in summary["rows"]}
    # 86.5 mm wide is 1.5 mm over T3.4: 5 pts x 2 mm x 2 cars
    assert rows["T3.4"]["state"] == "fail_cad" and rows["T3.4"]["points"] == 20.0
    assert summary["award_eligibility"] == "no_cad_failure"
    assert summary["performance_rules_unverified"] > 20
    assert body["risk"]["expected_points_by_class"]["general"] > 0
    assert client.get("/v1/forge/classes", params={"design": "car_a", "cars": 3}).status_code == 422
    assert client.get("/v1/forge/classes", params={"design": "nope"}).status_code == 404
