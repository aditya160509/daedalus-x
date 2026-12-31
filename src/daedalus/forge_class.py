"""Class-aware FORGE: rule class, rectification, multiplicity and a gauge guard band.

The India NF regulations sort every technical rule into General, Safety or Performance (T2.4).
The class decides what a failure costs beyond the points: a Performance failure makes the car
ineligible for Fastest Car and Best Engineered Car (T2.4.2, C3.6.2), and a listed Safety failure
fixed in the 10-minute service session costs half the penalty (C4.5). Both cars are judged and a
penalty applies once per infringement per car (T2.5.1); wheel rules charge per wheel or per axle.

The guard band is the declared error of the measuring tool. A CAD margin smaller than the guard
band is not a pass: a gauge or caliper reading could land on the wrong side of the limit.
Everything here is CAD-only and nominal until the built cars are measured.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

import numpy as np
from scipy.stats import norm

from daedalus.forge import Check, RuleClass, penalty_points, penalty_terms

CARS_JUDGED = 2  # T2.5.1: Car A and Car B are both assessed at specification judging
RECTIFIED_FACTOR = 0.5  # C4.5: half the penalty when fixed in the service session
SPEC_ALLOCATION_POINTS = 100.0  # C4.4: specification judging starts from 100 points
# Declared tool error per unit. ESTIMATED, not from the regulations: T2.7.2 names gauges and
# vernier calipers but states no accuracy. Replace with the instrument's own figure.
DEFAULT_GUARD_BAND = {"mm": 0.1, "g": 0.1}
CLASSES: tuple[RuleClass, ...] = ("general", "safety", "performance")
MAX_UNITS = 200  # proportional penalties are summed over at most this many whole units

GuardedState = Literal["pass_cad_only", "at_risk", "guard_band", "fail_cad", "manual_review"]
Eligibility = Literal["ineligible", "no_cad_failure"]


class ForgeClassError(ValueError):
    """Raised for invalid class-aware FORGE inputs."""


@dataclass(frozen=True)
class ClassRow:
    """One rule with its class, guarded state and the points it costs across the judged cars."""

    rule_id: str
    name: str
    page: int
    rule_class: RuleClass
    state: GuardedState
    unit: str
    margin: float | None
    guard_band: float
    guarded_margin: float | None  # margin left after the tool error is taken off
    per: str
    count: int
    count_is_minimum: bool
    rectify: bool
    points: float | None  # all judged cars, as designed; None when the text states no points
    points_if_rectified: float | None


@dataclass(frozen=True)
class ClassTotals:
    rule_class: RuleClass
    rules: int
    failing: int
    inside_guard_band: int
    at_risk: int
    manual_review: int
    failing_points: float
    failing_points_if_rectified: float
    exposed_points: float  # inside the guard band or within the CAD at-risk distance


@dataclass(frozen=True)
class ClassSummary:
    cars: int
    guard_band: dict[str, float]
    guard_band_source: str
    rows: tuple[ClassRow, ...]
    classes: tuple[ClassTotals, ...]
    failing_points: float
    failing_points_if_rectified: float
    exposed_points: float
    allocation_points: float
    points_kept: float
    points_kept_if_rectified: float
    award_eligibility: Eligibility
    performance_failures: tuple[str, ...]
    performance_rules_unverified: int
    knockout_round_one_only: bool
    safety_failures: tuple[str, ...]
    rectifiable_failures: tuple[str, ...]
    unquantified_rules: tuple[str, ...]
    assumptions: tuple[str, ...]

    def to_mapping(self) -> dict[str, object]:
        return {
            **{name: getattr(self, name) for name in self.__dataclass_fields__},
            "rows": [vars(row) for row in self.rows],
            "classes": [vars(total) for total in self.classes],
        }


def _guards(guard_band: Mapping[str, float] | None) -> dict[str, float]:
    guards = dict(DEFAULT_GUARD_BAND if guard_band is None else guard_band)
    for unit, value in guards.items():
        if not math.isfinite(value) or not 0 <= value <= 5:
            raise ForgeClassError(f"guard band for {unit} must be between 0 and 5")
    return guards


def _cars(cars: int) -> int:
    if not 1 <= cars <= CARS_JUDGED:
        raise ForgeClassError(f"cars must be 1 or {CARS_JUDGED}")
    return cars


def guarded_state(check: Check, guard: float) -> GuardedState:
    """The CAD state once the tool error is taken off the margin."""
    if check.state == "manual_review" or check.margin is None:
        return "manual_review"
    if check.margin < 0:
        return "fail_cad"
    if check.margin < guard:
        return "guard_band"
    return check.state


def _row(check: Check, guard: float, cars: int) -> ClassRow:
    state = guarded_state(check, guard)
    points: float | None = None
    if state in ("fail_cad", "guard_band", "at_risk"):
        # Inside the guard band or the at-risk distance the exposure is one whole unit over.
        margin = check.margin if state == "fail_cad" else -1.0
        single = penalty_points(check.penalty, margin)
        points = None if single is None else single * check.count * cars
    rectified = points
    if points is not None and check.rectify:
        rectified = points * RECTIFIED_FACTOR
    return ClassRow(
        rule_id=check.rule_id,
        name=check.name,
        page=check.page,
        rule_class=check.rule_class,
        state=state,
        unit=check.unit,
        margin=check.margin,
        guard_band=guard,
        guarded_margin=None if check.margin is None else round(check.margin - guard, 3),
        per=check.per,
        count=check.count,
        count_is_minimum=check.per == "each",
        rectify=check.rectify,
        points=points,
        points_if_rectified=rectified,
    )


def _totals(rule_class: RuleClass, rows: list[ClassRow]) -> ClassTotals:
    mine = [row for row in rows if row.rule_class == rule_class]
    failing = [row for row in mine if row.state == "fail_cad"]
    exposed = [row for row in mine if row.state in ("guard_band", "at_risk")]
    return ClassTotals(
        rule_class=rule_class,
        rules=len(mine),
        failing=len(failing),
        inside_guard_band=sum(row.state == "guard_band" for row in mine),
        at_risk=sum(row.state == "at_risk" for row in mine),
        manual_review=sum(row.state == "manual_review" for row in mine),
        failing_points=sum(row.points or 0.0 for row in failing),
        failing_points_if_rectified=sum(row.points_if_rectified or 0.0 for row in failing),
        exposed_points=sum(row.points or 0.0 for row in exposed),
    )


def class_summary(
    checks: list[Check],
    *,
    guard_band: Mapping[str, float] | None = None,
    cars: int = CARS_JUDGED,
) -> ClassSummary:
    """Sort the CAD checks by class and state what each failure costs across the judged cars.

    A failing CAD dimension is charged on every instance the rule covers and on every car,
    because both cars are built from the same geometry (T3.1.4).
    """
    guards = _guards(guard_band)
    cars = _cars(cars)
    rows = [_row(check, guards.get(check.unit, 0.0), cars) for check in checks]
    totals = tuple(_totals(rule_class, rows) for rule_class in CLASSES)
    failing = [row for row in rows if row.state == "fail_cad"]
    performance = tuple(row.rule_id for row in failing if row.rule_class == "performance")
    lost = sum(total.failing_points for total in totals)
    lost_rectified = sum(total.failing_points_if_rectified for total in totals)
    return ClassSummary(
        cars=cars,
        guard_band=guards,
        guard_band_source="estimated",
        rows=tuple(rows),
        classes=totals,
        failing_points=lost,
        failing_points_if_rectified=lost_rectified,
        exposed_points=sum(total.exposed_points for total in totals),
        allocation_points=SPEC_ALLOCATION_POINTS,
        points_kept=max(0.0, SPEC_ALLOCATION_POINTS - lost),
        points_kept_if_rectified=max(0.0, SPEC_ALLOCATION_POINTS - lost_rectified),
        award_eligibility="ineligible" if performance else "no_cad_failure",
        performance_failures=performance,
        performance_rules_unverified=sum(
            row.rule_class == "performance" and row.state == "manual_review" for row in rows
        ),
        knockout_round_one_only=bool(performance) and cars == CARS_JUDGED,
        safety_failures=tuple(row.rule_id for row in failing if row.rule_class == "safety"),
        rectifiable_failures=tuple(row.rule_id for row in failing if row.rectify),
        unquantified_rules=tuple(
            row.rule_id
            for row in rows
            if row.points is None and row.state in ("fail_cad", "guard_band", "at_risk")
        ),
        assumptions=(
            "CAD values are nominal; nothing here is a measured pass.",
            f"Both cars share one geometry (T3.1.4), so a CAD failure is charged on {cars} "
            "car(s) and on every wheel or axle the rule entry covers (T2.5.1).",
            "Penalties marked 'each' or 'per component' have no fixed count; one instance is "
            "charged, so those totals are a minimum.",
            "The guard band is a declared tool error (estimated, not in the regulations); a "
            "margin inside it is treated as exposed, not as a pass.",
            "Rectified totals assume every listed Safety fault is fixed in the service "
            "session (C4.5).",
            f"Points kept are floored at zero from the {SPEC_ALLOCATION_POINTS:.0f}-point "
            "allocation (C4.4); the floor is an assumption, the text does not state one.",
            "A Performance failure on both cars limits a top-16 team to round one of the "
            "knock-out (C3.6.2).",
        ),
    )


@dataclass(frozen=True)
class RuleExposure:
    rule_id: str
    rule_class: RuleClass
    sigma: float
    instance_pass_probability: float  # one wheel, axle or car feature
    car_pass_probability: float  # every instance on one car
    performance_failure_probability: float  # per car, after the one-wheel reclassification
    expected_points: float | None  # all judged cars
    expected_points_if_rectified: float | None


@dataclass(frozen=True)
class ClassRisk:
    """Analytic manufacturing risk by class. Independent Normal errors, declared sigma."""

    sigma_mm: float
    cars: int
    guard_band: dict[str, float]
    rules: tuple[RuleExposure, ...]
    car_legal_probability: float
    team_legal_probability: float  # every judged car passes every modelled rule
    car_performance_compliant_probability: float
    knockout_round_one_only_probability: float  # every judged car fails a Performance rule
    expected_points: float
    expected_points_if_rectified: float
    expected_points_by_class: dict[str, float]
    excluded_rules: int
    unquantified_rules: tuple[str, ...]
    assumptions: tuple[str, ...]

    def to_mapping(self) -> dict[str, object]:
        return {
            **{name: getattr(self, name) for name in self.__dataclass_fields__},
            "rules": [vars(rule) for rule in self.rules],
        }


def _instance_terms(
    check: Check, value: float, sigma: float, guard: float
) -> tuple[float, float | None]:
    """P(one instance fails) and its expected points under a Normal error and the guard band."""
    below = above = 0.0
    units = 0.0
    steps = np.arange(MAX_UNITS, dtype=np.float64)
    if check.min is not None:
        low = check.min + guard
        below = float(norm.cdf((low - value) / sigma))
        units += float(np.sum(norm.cdf((low - steps - value) / sigma)))
    if check.max is not None:
        high = check.max - guard
        above = float(norm.sf((high - value) / sigma))
        units += float(np.sum(norm.sf((high + steps - value) / sigma)))
    fail = min(1.0, below + above)
    terms = penalty_terms(check.penalty)
    if terms is None:
        return fail, None
    rate, basis = terms
    return fail, rate * (fail if basis is None else units)


def class_risk(
    checks: list[Check],
    *,
    sigma_mm: float,
    rule_sigmas: Mapping[str, float] | None = None,
    guard_band: Mapping[str, float] | None = None,
    cars: int = CARS_JUDGED,
    values: Mapping[str, float] | None = None,
) -> ClassRisk:
    """Expected penalty and legality by class under a declared manufacturing spread.

    Each wheel, axle and car is an independent Normal draw about the CAD value, and limits are
    tightened by the guard band. `values` replaces the CAD value of named rules, which lets a
    caller score a design variant without rebuilding its CAD. Rules with no value, no limit or
    no applicable sigma are excluded and counted, never assumed to pass.
    """
    if not math.isfinite(sigma_mm) or not 0 < sigma_mm <= 10:
        raise ForgeClassError("sigma_mm must be greater than 0 and at most 10")
    guards = _guards(guard_band)
    cars = _cars(cars)
    overrides = dict(rule_sigmas or {})
    replaced = dict(values or {})
    known = {check.rule_id for check in checks}
    unknown = sorted((set(overrides) | set(replaced)) - known)
    if unknown:
        raise ForgeClassError(f"unknown rule(s): {', '.join(unknown)}")
    if any(not math.isfinite(s) or not 0 < s <= 100 for s in overrides.values()):
        raise ForgeClassError("rule sigmas must be greater than 0 and at most 100")

    rows: list[RuleExposure] = []
    unquantified: list[str] = []
    excluded = 0
    car_legal = car_compliant = 1.0
    by_class = dict.fromkeys(CLASSES, 0.0)
    total = total_rectified = 0.0
    for check in checks:
        sigma = overrides.get(check.rule_id, sigma_mm if check.unit == "mm" else None)
        value = replaced.get(check.rule_id, check.value)
        if value is None or sigma is None or (check.min is None and check.max is None):
            excluded += 1
            continue
        fail, points = _instance_terms(check, value, sigma, guards.get(check.unit, 0.0))
        car_pass = (1.0 - fail) ** check.count
        # T7.4, T7.5: one wheel outside keeps the points but is General; the whole axle
        # outside is the Performance failure.
        performance_fail = 0.0
        if check.rule_class == "performance":
            performance_fail = fail**check.count if check.one_wheel_general else 1.0 - car_pass
        car_legal *= car_pass
        car_compliant *= 1.0 - performance_fail
        expected = rectified = None
        if points is None:
            unquantified.append(check.rule_id)
        else:
            expected = points * check.count * cars
            rectified = expected * (RECTIFIED_FACTOR if check.rectify else 1.0)
            by_class[check.rule_class] += expected
            total += expected
            total_rectified += rectified
        rows.append(
            RuleExposure(
                rule_id=check.rule_id,
                rule_class=check.rule_class,
                sigma=sigma,
                instance_pass_probability=1.0 - fail,
                car_pass_probability=car_pass,
                performance_failure_probability=performance_fail,
                expected_points=expected,
                expected_points_if_rectified=rectified,
            )
        )
    if not rows:
        raise ForgeClassError("no rule has a CAD value, a limit and an applicable sigma")
    return ClassRisk(
        sigma_mm=sigma_mm,
        cars=cars,
        guard_band=guards,
        rules=tuple(rows),
        car_legal_probability=car_legal,
        team_legal_probability=car_legal**cars,
        car_performance_compliant_probability=car_compliant,
        knockout_round_one_only_probability=(1.0 - car_compliant) ** cars,
        expected_points=total,
        expected_points_if_rectified=total_rectified,
        expected_points_by_class={str(name): value for name, value in by_class.items()},
        excluded_rules=excluded,
        unquantified_rules=tuple(unquantified),
        assumptions=(
            "CAD dimensions are nominal; each wheel, axle and car gets an independent Normal "
            "manufacturing error with the declared sigma.",
            "Limits are tightened by the guard band, so a part inside the tool error of a "
            "limit counts as failing.",
            "Only rules with a CAD value, a limit and an applicable sigma are modelled; the "
            "rest are excluded, not assumed to pass.",
            "Proportional penalties charge every whole unit outside the limit, rounded up "
            "(T2.5.2); expected points are not capped at the 100-point allocation.",
            "One wheel outside T7.4 or T7.5 keeps its points but is General; both wheels on "
            "an axle make it a Performance failure.",
            "This is a process estimate from an assumed sigma, not a measured capability.",
        ),
    )
