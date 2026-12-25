"""The scrutineers' gauges on a car made of boxes, where every answer can be worked out by hand."""

from __future__ import annotations

import math

import numpy as np
import pytest

from daedalus import forge
from daedalus.forge_gauges import Car, body_gauges, clip, wheel_gauges

GROUPS = {"Body": "body", "Nose": "front_wing", "Halo": "body", "Lid": "body"}


def box(low: tuple[float, ...], high: tuple[float, ...]) -> np.ndarray:
    import trimesh

    mesh = trimesh.creation.box(bounds=[low, high])
    return np.asarray(mesh.vertices[mesh.faces], dtype=np.float64)


def car(**extra: np.ndarray) -> Car:
    wheels = {
        f"Wheel_{end}_{side}": box((x - 14, y0, 0), (x + 14, y1, 28))
        for end, x in (("front", 50.0), ("rear", 170.0))
        for side, y0, y1 in (("left", 19.0, 33.0), ("right", -33.0, -19.0))
    }
    parts = {**wheels, "Body": box((70, -25, 5), (150, 25, 40)), **extra}
    return Car(parts, GROUPS, {"front": 50.0, "rear": 170.0})


def test_wheel_blocks_measure_the_gap_less_the_slope() -> None:
    found = wheel_gauges(car())
    # The body starts 6 mm behind the front wheel and is widest 6 mm out from the wheel's inner edge
    assert found["wheel_clear_front_rear"][0] == pytest.approx(6 - 6 / math.tan(math.radians(60)))
    assert found["wheel_clear_rear_front"][0] == pytest.approx(6 - 6)
    assert "wheel_clear_rear_rear" not in found  # nothing is there to touch the gauge


def test_a_part_inside_the_wheel_track_does_not_touch_the_blocks() -> None:
    slim = car()
    slim.parts["Body"] = box((70, -18, 5), (150, 18, 40))
    assert "wheel_clear_front_rear" not in wheel_gauges(slim)


def test_nose_in_front_of_the_wheels_sets_the_obstructed_height() -> None:
    found = wheel_gauges(car(Nose=box((0, -30, 5), (28, 30, 17))))
    assert found["wheel_clear_front_front"][0] == pytest.approx(8)
    assert found["front_wheel_obstruction"] == (pytest.approx(17), ("Nose",))


def test_wheels_must_be_four_and_uncovered() -> None:
    whole = wheel_gauges(car())
    assert whole["wheel_count"][0] == whole["wheel_visible_side"][0] == 1
    covered = wheel_gauges(car(Lid=box((40, 34, 0), (60, 36, 20))))
    assert covered["wheel_visible_side"] == (0, ("Lid",))


def test_halo_may_only_be_covered_by_the_helmet() -> None:
    halo = box((90, -10, 41), (120, 10, 44))
    lid = box((95, -5, 50), (110, 5, 52))
    assert body_gauges(car(Halo=halo))["halo_visible_top"][0] == 1
    assert body_gauges(car(Halo=halo, Lid=lid))["halo_visible_top"][0] == 0
    assert body_gauges(car(Halo=halo, Helmet=lid))["halo_visible_top"][0] == 1


def test_clip_keeps_the_points_where_a_triangle_crosses_the_plane() -> None:
    triangle = np.array([[[0.0, 0.0, 0.0], [10.0, 10.0, 0.0], [10.0, 0.0, 0.0]]])
    points = clip(triangle, 1, 5.0, math.inf)
    assert points[:, 1].min() == pytest.approx(5)
    assert points[:, 0].min() == pytest.approx(5)


def test_the_new_season_is_the_old_one_with_its_changes() -> None:
    old, new = (
        {r["id"]: r for r in forge.load_rulebook(path)["rules"]}
        for path in forge.RULEBOOKS.values()
    )
    assert old.keys() - new.keys() == {"T2.7.1-L", "T2.7.1-T"}
    assert new.keys() - old.keys() == {"T4.4.6"}
    assert (old["T7.2.2"]["min"], new["T7.2.2"]["min"]) == (30.0, 34.0)
    assert new["T7.2.2"]["penalty"] == old["T7.2.2"]["penalty"]
    assert new["T7.5-F"]["page"] == 32


def test_yes_or_no_rules_pass_or_fail_without_a_margin() -> None:
    book = {
        "rules": [
            {
                "id": "T1",
                "name": "seen",
                "page": 1,
                "unit": "check",
                "measure": "seen",
                "penalty": "5 pts",
            }
        ]
    }
    parts = [
        {"label": "a", "group": "body", "bbox_min_m": [0, 0, 0], "bbox_max_m": [0.1, 0.1, 0.1]}
    ]
    for value, state in ((1.0, "pass_cad_only"), (0.0, "fail_cad")):
        gauges = {"seen": {"value": value, "parts": ["a"]}}
        (check,) = forge.run_checks(book, {"parts": parts, "forge_gauges": gauges})
        assert (check.state, check.margin) == (state, None)
