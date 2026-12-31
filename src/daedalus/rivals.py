"""Published rival field: STEM Racing World Finals 2026 results as percentile tables only.

No team is identified. A FieldModel sampled from these tables is an estimate: the published
marginals are real, but who meets whom in the knock-out is assumed.
"""

from __future__ import annotations

from typing import Literal

import numpy as np

from daedalus.outcome import KNOCKOUT_ROUNDS, FieldModel, FloatArray

FieldName = Literal["world_finals_2026"]
WORLD_FINALS_2026: FieldName = "world_finals_2026"
SOURCE_URL = "https://offthetrack.net/event/2026-world-finals/leaderboard/"
DATE_READ = "2026-12-23"
TEAMS = 91
DEFAULT_RIVALS = 30

BEST_TOTAL_BY_RANK = {
    1: 1.141,
    5: 1.191,
    10: 1.205,
    20: 1.219,
    30: 1.230,
    40: 1.242,
    46: 1.249,
    50: 1.252,
    60: 1.271,
    70: 1.287,
    80: 1.319,
    85: 1.363,
    88: 1.443,
    91: 1.552,
}
BEST_CAR_QUANTILES = {
    0.0: 1.023,
    0.10: 1.033,
    0.25: 1.050,
    0.50: 1.068,
    0.75: 1.092,
    0.90: 1.119,
    0.95: 1.187,
    1.0: 1.362,
}
CAVEAT = (
    "This is the World Finals, a stronger field than an India national final: points against it "
    "are likely to be lower than at a national event."
)
ASSUMPTIONS = (
    f"Rivals are sampled from published best times of the {TEAMS} teams at the World Finals 2026, "
    "interpolated between percentiles.",
    CAVEAT,
    "Best total and best car time are sampled independently; the published link between them is "
    "not modelled.",
    "Knock-out opponents are assumed: the 16, 8, 4 and 2 fastest sampled rivals in rounds 1 to 4, "
    "each racing at its best total, which makes them a little too strong.",
)


def sample_field(rivals: int = DEFAULT_RIVALS, seed: int = 0) -> FieldModel:
    """A field of `rivals` other teams drawn from the World Finals percentiles."""
    if rivals < 3:
        raise ValueError("the points formula needs at least 3 rivals")
    rng = np.random.default_rng(seed)
    ranks = np.array(list(BEST_TOTAL_BY_RANK), dtype=np.float64)
    levels = np.array(list(BEST_CAR_QUANTILES), dtype=np.float64)
    total: FloatArray = np.sort(
        np.interp(rng.random(rivals), (ranks - 1) / (TEAMS - 1), list(BEST_TOTAL_BY_RANK.values()))
    )
    car: FloatArray = np.interp(rng.random(rivals), levels, list(BEST_CAR_QUANTILES.values()))
    rounds = tuple(total[: 2 ** (KNOCKOUT_ROUNDS - r)] for r in range(KNOCKOUT_ROUNDS))
    return FieldModel(total, car, rounds, "estimated")


def describe() -> dict[str, object]:
    return {
        "id": WORLD_FINALS_2026,
        "event": "STEM Racing World Finals 2026",
        "teams": TEAMS,
        "best_total_s": [{"rank": r, "time_s": t} for r, t in BEST_TOTAL_BY_RANK.items()],
        "best_car_s": [{"quantile": q, "time_s": t} for q, t in BEST_CAR_QUANTILES.items()],
        "source_url": SOURCE_URL,
        "date_read": DATE_READ,
        "caveat": CAVEAT,
        "provenance": "measured",
        "assumptions": [
            "Times are published event results transcribed by hand; car-time quantiles are "
            "approximate.",
            *ASSUMPTIONS,
        ],
    }
