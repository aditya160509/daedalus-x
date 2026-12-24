"""Synthetic data only: each tool must recover what was put into it."""

import numpy as np

from daedalus.lab import TOOLS, core


def run(tool: str, **inputs: float | str) -> core.Report:
    return TOOLS[tool].run(core.parse(TOOLS[tool], inputs))


def value(report: core.Report, label: str) -> str:
    return next(s["value"] for s in report["stats"] if s["label"] == label)


def table(header: str, rows: list[tuple[object, ...]]) -> str:
    return "\n".join([header, *(",".join(map(str, r)) for r in rows)])


def test_every_measurement_tool_starts_empty() -> None:
    for tool in (
        "camera",
        "cartridges",
        "spindown",
        "twins",
        "correlation",
        "race-wall",
        "canister",
        "sim-error",
        "drivers",
        "finishing",
    ):
        assert run(tool)["empty"], tool


def test_camera_recovers_speed_and_nose_dive() -> None:
    frames = [
        (i / 240, 10000 * i / 240, 20, 10000 * i / 240 - 200, 20 + (i > 6) * 200 * np.tan(0.035))
        for i in range(20)
    ]
    report = run("camera", track=table("t_s,nose_x_mm,nose_y_mm,rear_x_mm,rear_y_mm", frames))
    assert value(report, "Peak speed") == "10.00"
    assert abs(float(value(report, "Largest nose dive")) - 2.0) < 0.05


def test_cartridge_fit_recovers_the_temperature_effect() -> None:
    shots = [
        (i, 29.5 + 0.1 * (i % 3), 21.5, 18 + i, 4 + 0.3 * 0.1 * (i % 3) + 0.01 * (18 + i))
        for i in range(8)
    ]
    report = run("cartridges", shots=table("id,full_g,empty_g,temp_c,impulse_ns", shots))
    assert value(report, "Impulse per °C").startswith("0.0100")
    assert value(report, "Impulse per extra gram of CO2").startswith("0.300")


def test_spindown_recovers_constant_friction() -> None:
    # theta = w0 t - a t^2 / 2 with a = 5 rad/s^2; solve for the time of each full turn.
    every = [("FL", (200 - np.sqrt(200**2 - 2 * 5 * 2 * np.pi * k)) / 5) for k in range(40)]
    report = run("spindown", turns=table("wheel,time_s", every))
    assert abs(float(report["tables"][0]["rows"][0][1]) - 5) < 0.2


def test_lucky_canister_is_removed_from_the_gap() -> None:
    # Car B is no faster; it just got heavier cartridges.
    rows = [("A", 1.2 - 0.05 * d + 0.001 * (i % 2), 29.5 + d) for i, d in enumerate((0, 0.1, 0.2))]
    rows += [
        ("B", 1.2 - 0.05 * d + 0.001 * (i % 2), 29.5 + d) for i, d in enumerate((0.2, 0.3, 0.4))
    ]
    report = run("canister", runs=table("car,time_s,full_g", rows))
    assert value(report, "Verdict") == "not proven"


def test_correlation_score_and_simulator_bias() -> None:
    drag = run("correlation", drag="speed_m_s,cfd_n,tunnel_n,track_n\n20,0.5,0.5,\n25,0.8,,0.8")
    assert value(drag, "Trust score") == "100"
    sim = run("sim-error", pairs="run,predicted_s,measured_s\n1,1.1,1.12\n2,1.1,1.121\n3,1.2,1.219")
    assert value(sim, "Simulator reads wrong by") == "+20.0"


def test_track_tools_give_advice() -> None:
    runs = "car,time_s,reaction_ms\nA,1.10,240\nA,1.11,250\nB,1.20,230\nB,1.21,\n"
    assert value(run("race-wall", runs=runs), "Race next") == "car A"
    attempts = table(
        "driver,reaction_ms",
        [("Ana", m) for m in (200, 205, 210)] + [("Bo", m) for m in (300, 305, 310)],
    )
    assert value(run("drivers", attempts=attempts), "Pick") == "Ana"
    log = "finished,cause\n1,\n1,\n0,axle\n1,"
    assert float(value(run("finishing", runs=log), "Points this risk costs")) >= 0
    assert run("twins", parts="car,mass_g\nA,55\nB,56")["tables"]
