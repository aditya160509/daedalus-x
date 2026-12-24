"""Which exported flow files are still current. Needs no VTK, so the API can answer by itself."""

from __future__ import annotations

import json
from pathlib import Path

LAYER_VERSION = 6
VELOCITY_VERSION = 8  # half floats on the fixed-spacing tunnel box, then static Cp


def latest_time(case: Path) -> Path | None:
    times = [d for d in case.iterdir() if d.is_dir() and _is_float(d.name) and float(d.name) > 0]
    return max(times, key=lambda d: float(d.name)) if times else None


def _is_float(s: str) -> bool:
    try:
        float(s)
    except ValueError:
        return False
    return True


def solved_key(case: Path, version: object) -> dict[str, object]:
    """Changes whenever the solved fields or the exporter do."""
    latest = latest_time(case)
    if latest is None:
        raise FileNotFoundError(f"{case} has no solved time directory")
    return {"version": version, "time": latest.name, "mtime": latest.stat().st_mtime}


def current(stamp: Path, key: dict[str, object], *files: Path) -> bool:
    return (
        stamp.exists() and all(f.exists() for f in files) and json.loads(stamp.read_text()) == key
    )


def velocity(case: Path, out_dir: Path | None = None) -> tuple[Path, Path] | None:
    """The saved velocity texture and its metadata, or None when they must be exported."""
    out_dir = out_dir or case / "viz/vtk"
    files = out_dir / "velocity.bin", out_dir / "velocity.json"
    key = solved_key(case, VELOCITY_VERSION)
    return files if current(out_dir / "velocity.stamp.json", key, *files) else None


def layer(case: Path, filename: str, out_dir: Path | None = None) -> Path | None:
    """A saved viewer layer, or None when it must be exported."""
    out_dir = out_dir or case / "viz/vtk"
    path = out_dir / filename
    key = solved_key(case, LAYER_VERSION)
    return path if current(out_dir / "stamp.json", key, path) else None
