"""Small helpers shared by API blueprints: item lookups and channel thinning."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator

from daedalus import forge
from daedalus.dynamics import ThrustCurve
from daedalus.paths import item_dir


class ThrustColumns(BaseModel):
    """A thrust curve as two matched columns, as every measured-data request sends it."""

    thrust_t_s: list[float] = Field(min_length=2, max_length=20_000)
    thrust_force_n: list[float] = Field(min_length=2, max_length=20_000)

    @model_validator(mode="after")
    def matched(self) -> ThrustColumns:
        if len(self.thrust_t_s) != len(self.thrust_force_n):
            raise ValueError("thrust_t_s and thrust_force_n must have the same length")
        return self

    def curve(self) -> ThrustCurve:
        return ThrustCurve(
            np.asarray(self.thrust_t_s, dtype=float), np.asarray(self.thrust_force_n, dtype=float)
        )


def safe_dir(kind: str, item_id: str) -> Path:
    """Turn a path parameter into an existing item directory, or the matching HTTP error."""
    try:
        path = item_dir(kind, item_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if not path.is_dir():
        raise HTTPException(404, f"{kind[:-1]} {item_id!r} not found")
    return path


def downsample(n: int, cap: int) -> np.ndarray:
    """Evenly spaced row indices, at most `cap` of them."""
    if n <= cap:
        return np.arange(n)
    return np.unique(np.linspace(0, n - 1, cap).round().astype(int))


@lru_cache(maxsize=8)
def _checks(directory: Path, stamps: tuple[int, ...]) -> tuple[forge.Check, ...]:
    return tuple(forge.check_design(directory, forge.RULEBOOK))


def design_checks(design: str) -> tuple[forge.Check, ...]:
    """Rule checks of a design, cached until its geometry files change (used by live sliders)."""
    directory = safe_dir("designs", design)
    files = [directory / name for name in ("geometry.json", "forge-features.json")]
    if not files[0].is_file():
        raise HTTPException(404, f"design {design!r} has no geometry")
    return _checks(directory, tuple(f.stat().st_mtime_ns for f in files if f.is_file()))
