from daedalus.lab import TOOLS, core


def run(tool: str, **inputs: float | str) -> core.Report:
    return TOOLS[tool].run(core.parse(TOOLS[tool], inputs))


def value(report: core.Report, label: str) -> str:
    return next(s["value"] for s in report["stats"] if s["label"] == label)


def test_automatic_launch_ignores_reaction() -> None:
    fast = run("points", launch="automatic", reaction_ms=150)
    slow = run("points", launch="automatic", reaction_ms=600)
    assert value(fast, "Expected points") == value(slow, "Expected points")


def test_faster_matches_the_research_run_count() -> None:
    # 10 ms at 35 ms spread needs about 190 runs per car (docs/RESEARCH.md).
    assert 185 <= int(value(run("faster"), "Runs per car needed")) <= 200


def test_thrust_below_the_centre_of_mass_lifts_no_rear_wheel() -> None:
    low = run("launch", thrust_height_mm=26, com_height_mm=26, thrust_offset_mm=0)
    assert value(low, "Rear wheels off the track") == "0"
    high = run("launch", thrust_height_mm=40)
    assert float(value(high, "Rear wheels off the track")) > 0


def test_pisim_benchmark_covers_every_car() -> None:
    report = run("pisim")
    assert len(report["tables"][1]["rows"]) == 7
    assert value(report, "PiSim mean error") == "34.0"


def test_bad_car_label_is_refused() -> None:
    try:
        run("advisor", runs="car,time_s\nC,1.1")
    except ValueError as exc:
        assert "A or B" in str(exc)
    else:
        raise AssertionError("expected a refusal")
