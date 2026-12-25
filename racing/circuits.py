"""Real F1 circuits for the race game, from open data.

    uv run python racing/circuits.py            # writes apps/race/src/track/real-circuits.json

Shape: the surveyed centreline and widths of TUMFTM/racetrack-database where it has today's layout,
else the path of four fast qualifying laps (OpenF1) at an assumed width. Height: always those laps.
Corner numbers: MultiViewer's circuit maps. What stands beside the road is made up by the game.
"""

from __future__ import annotations

import csv
import json
import sys
import time
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

HERE = Path(__file__).parent
GPS = HERE / "gps"
OPENF1 = "https://api.openf1.org/v1/"
TUM = "https://raw.githubusercontent.com/TUMFTM/racetrack-database/master/tracks/"
STEP_M = 2.0
ASSUMED_WIDTH_M = 12.5
OUTDATED_M = 14.0  # a survey further than this from where the cars drive is not today's layout

# Our id: (OpenF1 circuit name, TUM file or None, name, city, country, turns, night race)
CIRCUITS: dict[str, tuple[str, str | None, str, str, str, int, bool]] = {
    "Melbourne": ("Melbourne", "Melbourne", "Albert Park", "Melbourne", "Australia", 14, False),
    "Shanghai": ("Shanghai", "Shanghai", "Shanghai International", "Shanghai", "China", 16, False),
    "Suzuka": ("Suzuka", "Suzuka", "Suzuka", "Suzuka", "Japan", 18, False),
    "Sakhir": ("Sakhir", "Sakhir", "Bahrain International", "Sakhir", "Bahrain", 15, True),
    "Jeddah": ("Jeddah", None, "Jeddah Corniche", "Jeddah", "Saudi Arabia", 27, True),
    "Miami": ("Miami", None, "Miami International", "Miami", "United States", 19, False),
    "Imola": ("Imola", None, "Imola", "Imola", "Italy", 19, False),
    "Monaco": ("Monte Carlo", None, "Monaco", "Monte Carlo", "Monaco", 19, False),
    "Catalunya": ("Catalunya", "Catalunya", "Barcelona-Catalunya", "Barcelona", "Spain", 14, False),
    "Montreal": ("Montreal", "Montreal", "Gilles Villeneuve", "Montreal", "Canada", 14, False),
    "Spielberg": ("Spielberg", "Spielberg", "Spielberg", "Spielberg", "Austria", 10, False),
    "Silverstone": (
        "Silverstone",
        "Silverstone",
        "Silverstone",
        "Silverstone",
        "United Kingdom",
        18,
        False,
    ),
    "Spa": ("Spa-Francorchamps", "Spa", "Spa-Francorchamps", "Stavelot", "Belgium", 19, False),
    "Budapest": ("Hungaroring", "Budapest", "Hungaroring", "Budapest", "Hungary", 14, False),
    "Zandvoort": ("Zandvoort", "Zandvoort", "Zandvoort", "Zandvoort", "Netherlands", 14, False),
    "Monza": ("Monza", "Monza", "Monza", "Monza", "Italy", 11, False),
    "Madring": ("Madring", None, "Madring", "Madrid", "Spain", 22, False),
    "Baku": ("Baku", None, "Baku City", "Baku", "Azerbaijan", 20, False),
    "Singapore": ("Singapore", None, "Marina Bay", "Singapore", "Singapore", 19, True),
    "Austin": ("Austin", "Austin", "Circuit of the Americas", "Austin", "United States", 20, False),
    "MexicoCity": (
        "Mexico City",
        "MexicoCity",
        "Hermanos Rodriguez",
        "Mexico City",
        "Mexico",
        17,
        False,
    ),
    "SaoPaulo": ("Interlagos", "SaoPaulo", "Interlagos", "Sao Paulo", "Brazil", 15, False),
    "LasVegas": ("Las Vegas", None, "Las Vegas Strip", "Las Vegas", "United States", 17, True),
    "Lusail": ("Lusail", None, "Lusail International", "Lusail", "Qatar", 16, True),
    "YasMarina": ("Yas Marina Circuit", "YasMarina", "Yas Marina", "Abu Dhabi", "UAE", 16, True),
}

Array = np.ndarray[Any, np.dtype[np.float64]]


# --- data ----------------------------------------------------------------------------------------


def _get(path: str) -> Any:
    for wait in (2, 4, 8, 16):
        try:
            with urllib.request.urlopen(OPENF1 + path, timeout=60) as reply:
                return json.load(reply)
        except OSError:
            time.sleep(wait)
    raise SystemExit(f"OpenF1 did not answer: {path}")


def fetch() -> None:
    """Save four fast laps (x, y, z in metres) of the newest qualifying at every circuit."""
    GPS.mkdir(exist_ok=True)
    wanted = {row[0]: key for key, row in CIRCUITS.items()}
    sessions = [s for y in (2026, 2025) for s in _get(f"sessions?year={y}&session_name=Qualifying")]
    done: set[str] = set()
    for session in sessions:
        key = wanted.get(session["circuit_short_name"])
        if key is None or key in done or session["is_cancelled"]:
            continue
        laps = [x for x in _get(f"laps?session_key={session['session_key']}") if x["lap_duration"]]
        paths = []
        for lap in sorted(laps, key=lambda x: float(x["lap_duration"]))[:4]:
            start = datetime.fromisoformat(lap["date_start"])
            end = start + timedelta(seconds=lap["lap_duration"])
            rows = _get(
                f"location?session_key={session['session_key']}&driver_number={lap['driver_number']}"
                f"&date>={start:%Y-%m-%dT%H:%M:%S.%f}&date<={end:%Y-%m-%dT%H:%M:%S.%f}"
            )
            paths.append([[p["x"] / 10, p["y"] / 10, p["z"] / 10] for p in rows])
            time.sleep(0.5)
        best = min(laps, key=lambda x: float(x["lap_duration"]))
        old = GPS / f"{key}.json"
        record = {
            "year": session["year"],
            "session_key": session["session_key"],
            "circuit": session["circuit_short_name"],
            "driver": best["driver_number"],
            "lap_s": best["lap_duration"],
            "laps": paths,
            "corners": json.loads(old.read_text())["corners"] if old.exists() else [],
        }
        (GPS / f"{key}.json").write_text(json.dumps(record))
        done.add(key)
        print(key, session["year"], [len(p) for p in paths])


def _loop(points: Array, count: int) -> Array:
    """A closed path resampled to `count` points at equal spacing."""
    closed = np.vstack([points, points[:1]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(closed[:, :2], axis=0), axis=1))])
    keep = np.concatenate([[True], np.diff(s) > 1e-6])
    spline = CubicSpline(s[keep], closed[keep], bc_type="periodic" if keep.all() else "not-a-knot")
    return np.asarray(spline(np.linspace(0, s[-1], count, endpoint=False)), dtype=np.float64)


def _one_lap(path: Array) -> Array:
    """Cut what was driven past the finish line, or the loop would double back on itself there."""
    ahead = path[3, :2] - path[0, :2]
    ahead /= np.linalg.norm(ahead)
    past = (path[:, :2] - path[0, :2]) @ ahead
    near = np.linalg.norm(path[:, :2] - path[0, :2], axis=1) < 250
    end = len(path)
    while end > len(path) // 2 and near[end - 1] and past[end - 1] > -8:
        end -= 1
    return path[:end]


def _laps(key: str) -> Array:
    """The mean path of the saved laps, from the start line. Outlying laps are dropped."""
    record = json.loads((GPS / f"{key}.json").read_text())
    laps = [
        _loop(_one_lap(np.asarray(p, dtype=np.float64)), 3000)
        for p in record["laps"]
        if len(p) > 150
    ]
    middle = np.median(laps, axis=0)
    good = [p for p in laps if np.linalg.norm(p - middle, axis=1).mean() < 15] or laps[:1]
    mean = np.mean(good, axis=0)
    return np.asarray(gaussian_filter1d(mean, 4, axis=0, mode="wrap"), dtype=np.float64)


def _surveyed(name: str) -> Array:
    """x, y, width to the right, width to the left (m) of a TUM circuit."""
    with urllib.request.urlopen(f"{TUM}{name}.csv", timeout=60) as reply:
        rows = csv.reader(line for line in reply.read().decode().splitlines() if line[0] != "#")
        return np.array([[float(v) for v in row] for row in rows])


def _fit(track: Array, path: Array) -> tuple[Array, float]:
    """Lay the driven path on the surveyed loop. Returns the survey re-ordered to start at the line
    and run the way the cars go, moved into the path's frame, and how far apart the two are at worst
    (98th percentile, m)."""
    n = 600
    target = _loop(path, n)[:, :2]
    best: tuple[float, Array] | None = None
    for sign in (1, -1):
        loop = _loop(track, n)[::sign]
        a = loop[:, 0] + 1j * loop[:, 1]
        b = target[:, 0] + 1j * target[:, 1]
        a, b = a - a.mean(), b - b.mean()
        # Every start offset at once: circular cross-correlation gives the best turn for each.
        match = np.fft.ifft(np.fft.fft(b) * np.conj(np.fft.fft(a)))
        shift = int(np.argmax(np.abs(match)))
        turn = match[shift] / abs(match[shift])
        moved = np.roll(a, shift) * turn
        error = float(np.sqrt(np.mean(np.abs(moved - b) ** 2)))
        if best is None or error < best[0]:
            full = track[::sign].copy()
            if sign < 0:
                full[:, [2, 3]] = full[:, [3, 2]]
            z = (full[:, 0] + 1j * full[:, 1] - complex(*loop[:, :2].mean(axis=0))) * turn
            z += complex(*target.mean(axis=0))
            full[:, 0], full[:, 1] = z.real, z.imag
            # Refine the start: the survey point nearest the line itself.
            first = int(np.argmin(np.abs(z - complex(*target[0]))))
            best = error, np.roll(full, -first, axis=0)
    if best is None:
        raise ValueError("empty track")
    full = best[1]
    # Spacing along a racing line differs from the middle of the road, so finish on nearest points.
    dense = _loop(path, 4000)[:, :2]
    tree = cKDTree(dense)
    for _ in range(60):
        near = dense[tree.query(full[:, :2])[1]]
        a = full[:, 0] + 1j * full[:, 1]
        b = near[:, 0] + 1j * near[:, 1]
        turn = np.vdot(a - a.mean(), b - b.mean())
        z = (a - a.mean()) * turn / abs(turn) + b.mean()
        full[:, 0], full[:, 1] = z.real, z.imag
    gap = tree.query(full[:, :2])[0]
    first = int(np.argmin(np.linalg.norm(full[:, :2] - dense[0], axis=1)))
    return np.roll(full, -first, axis=0), float(np.percentile(gap, 98))


def centreline(key: str) -> tuple[Array, Array, Array, dict[str, object]]:
    """Points (x, y, z) every STEP_M from the start line, half widths left and right, sources."""
    path = _laps(key)
    survey = CIRCUITS[key][1]
    error = 0.0
    if survey:
        track, error = _fit(_surveyed(survey), path)
        if error > OUTDATED_M:  # the circuit has been rebuilt since it was surveyed
            survey = None
    if not survey:
        widths = np.full((len(path), 2), ASSUMED_WIDTH_M / 2)
        track = np.column_stack([path[:, :2], widths])
    length = np.linalg.norm(np.diff(np.vstack([track, track[:1]])[:, :2], axis=0), axis=1).sum()
    loop = _loop(track, round(length / STEP_M))
    if survey:
        # The game's cars steer by the middle of the road, which bends more sharply than the line
        # real drivers take across it. Move the middle most of the way to that line.
        dense = _loop(path, 6000)[:, :2]
        loop[:, :2] += 0.7 * (dense[cKDTree(dense).query(loop[:, :2])[1]] - loop[:, :2])
    loop[:, :2] = gaussian_filter1d(loop[:, :2], 6, axis=0, mode="wrap")

    # Height from the nearest driven point, but only from the same part of the lap: roads cross at
    # Suzuka, and hairpin legs lie side by side.
    z = np.empty(len(loop))
    share = np.arange(len(path)) / len(path)
    tree = cKDTree(path[:, :2])
    for i, p in enumerate(loop[:, :2]):
        near = np.asarray(tree.query(p, k=40)[1])
        apart = np.abs(share[near] - i / len(loop))
        same = near[np.minimum(apart, 1 - apart) < 0.03]
        z[i] = path[same[:4] if len(same) else near[:1], 2].mean()
    z = gaussian_filter1d(z, 14, mode="wrap")
    points = np.column_stack([loop[:, :2], z - z.min() + 5])
    source: dict[str, object] = {
        "length_m": round(float(length), 1),
        "shape": "TUMFTM/racetrack-database survey" if survey else "OpenF1 qualifying laps",
        "width": "surveyed" if survey else f"assumed {ASSUMED_WIDTH_M} m",
        "survey_gap_m": round(error, 1),
        "climb_m": round(float(np.ptp(z)), 1),
    }
    return points, np.clip(loop[:, 3], 4.5, 9), np.clip(loop[:, 2], 4.5, 9), source


# --- export --------------------------------------------------------------------------------------

STREET = ("Monaco", "Singapore", "Baku", "Jeddah", "LasVegas", "Miami", "Madring")
DESERT = ("Sakhir", "Lusail", "YasMarina")
FOREST = ("Spa", "Spielberg", "Monza", "Suzuka", "Budapest", "Imola")
COAST = ("Zandvoort", "Melbourne", "Montreal")
HOURS = {"Sakhir": 20.5, "Jeddah": 21, "Singapore": 21, "LasVegas": 22, "Lusail": 20.5}
HOURS |= {"YasMarina": 18.4, "Zandvoort": 16.5, "Monza": 15.5, "Monaco": 15, "Austin": 15}
PIT_BEFORE_M, PIT_AFTER_M = 330.0, 260.0
SPACING_M = 12.0
START_WIDTH_M = 15.0  # the pit wall stands close to the road here, as on the real ones


def _theme(key: str) -> str:
    for name, keys in (("street", STREET), ("desert", DESERT), ("forest", FOREST)):
        if key in keys:
            return name
    return "coastal" if key in COAST else "permanent"


def _pick(count: int, marks: list[int]) -> list[int]:
    """Control points at even spacing: uneven ones make the game's curve wobble between them."""
    even = np.linspace(0, count, round(count * STEP_M / SPACING_M), endpoint=False)
    chosen = {round(i) for i in even}
    for mark in marks:  # move the nearest point onto each mark
        near = min(chosen - {0}, key=lambda i: abs(i - mark))
        if near not in marks:
            chosen.remove(near)
        chosen.add(mark % count)
    return sorted(chosen)


def _definition(key: str) -> dict[str, object]:
    points, left, right, source = centreline(key)
    n = len(points)
    ahead = np.roll(points, -1, 0)[:, :2] - np.roll(points, 1, 0)[:, :2]
    t = ahead / np.linalg.norm(ahead, axis=1)[:, None]
    nxt = np.roll(t, -1, 0)
    bend = (t[:, 0] * nxt[:, 1] - t[:, 1] * nxt[:, 0]) / STEP_M  # left turns positive
    bend = gaussian_filter1d(bend, 2.5, mode="wrap")
    wide = gaussian_filter1d(bend, 10, mode="wrap")
    corner = gaussian_filter1d((np.abs(bend) > 1 / 300).astype(float), 5, mode="wrap") > 0.05
    lap = n * STEP_M

    # Distance to the nearest other piece of road at about the same height: Suzuka crosses itself.
    sub = np.arange(0, n, 3)
    gap = np.linalg.norm(points[sub, None, :2] - points[None, sub, :2], axis=2)
    along = np.abs(sub[:, None] - sub[None]) * STEP_M
    gap[np.minimum(along, lap - along) < 80] = np.inf
    gap[np.abs(points[sub, None, 2] - points[None, sub, 2]) > 5] = np.inf
    room = np.interp(np.arange(n), sub, np.minimum(gap.min(axis=1), 400), period=n)

    street = key in STREET
    x, y = points[:, 0], points[:, 1]
    inside = (
        1 if np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) > 0 else -1
    )  # +1: pits on the left

    from_line = (np.arange(n) * STEP_M + lap / 2) % lap - lap / 2
    pits = (from_line > -PIT_BEFORE_M - 20) & (from_line < PIT_AFTER_M + 20)
    # Ease the road out to its start-line width over 60 m
    ease = gaussian_filter1d(pits.astype(float), 15, mode="wrap")
    left, right = (h + ease * np.maximum(START_WIDTH_M / 2 - h, 0) for h in (left, right))
    walls = {}
    for side, half in ((1, left), (-1, right)):  # +1 is the driver's left
        inner = side * wide > 0
        radius = 1 / np.maximum(np.abs(bend), 1e-6)
        if street:
            want = half + np.where(corner & ~inner, 6.5, 3.2)
        else:
            want = half + np.where(corner & ~inner, 30.0, np.where(corner, 13.0, 15.0))
        limit = np.minimum(room / 2 - 0.5, np.where(inner, 0.8 * radius, np.inf))
        wall = np.minimum(gaussian_filter1d(want, 8, mode="wrap"), limit)
        wall = np.where(
            pits, np.maximum(wall, 27.0) if side == inside else np.minimum(wall, half + 6), wall
        )
        walls[side] = np.maximum(wall, half + 2.2)

    record = json.loads((GPS / f"{key}.json").read_text())
    apexes = []
    for number, letter, cx, cy in record.get("corners", []):
        i = int(np.argmin(np.hypot(points[:, 0] - cx, points[:, 1] - cy)))
        apexes.append((i, f"Turn {number}{letter}"))
    if not apexes:  # no official map yet: number the tightest points in order
        sharp = np.abs(bend)
        for i in range(n):
            window = sharp[np.arange(i - 18, i + 19) % n]
            if sharp[i] > 1 / 220 and sharp[i] == window.max():
                apexes.append((i, f"Turn {len(apexes) + 1}"))
    apexes.sort()

    entry, leave = round((lap - PIT_BEFORE_M) / STEP_M), round(PIT_AFTER_M / STEP_M)
    thirds = [round(n / 3), round(2 * n / 3)]
    zones = _straights(np.abs(bend), lap)
    marks = [entry, leave, *thirds, *(i for z in zones for i in z)]
    chosen = _pick(n, marks)
    at = {i: k for k, i in enumerate(chosen)}

    def nearest(i: int) -> int:
        return at.get(i, int(np.argmin(np.abs(np.array(chosen) - i))))

    low = points[:, 2].min()
    controls = []
    for a, b in zip(chosen, [*chosen[1:], n], strict=True):
        span = slice(a, max(b, a + 1))
        bent = bool(corner[span].any())
        # The game's plane: x east, z south, y up.
        controls.append(
            [
                round(float(points[a, 0]), 1),
                round(float(points[a, 2] - low), 2),
                round(float(-points[a, 1]), 1),
                round(float(left[a] + right[a]), 1),
                round(float(walls[1][span].min()), 1),
                round(float(walls[-1][span].min()), 1),
                int(bent),
            ]
        )
    _, _, name, city, country, _, _ = CIRCUITS[key]
    return {
        "id": key.lower(),
        "name": name,
        "city": city,
        "country": country,
        "theme": _theme(key),
        "hour": HOURS.get(key, 14),
        "points": controls,
        "pit": [nearest(entry), nearest(leave), inside],
        "sectors": [nearest(i) for i in thirds],
        "drs": [[nearest(i) for i in z] for z in zones],
        "corners": [[nearest(i), label] for i, label in apexes],
        "record": {k: record[k] for k in ("year", "session_key", "driver", "lap_s", "circuit")},
        "source": source,
    }


def _straights(bend: Array, lap: float) -> list[tuple[int, int, int]]:
    """Detection, start and end of up to three DRS zones on the longest straights."""
    n = len(bend)
    straight = bend < 1 / 900
    turn = int(np.argmin(straight))
    runs, start = [], None
    for k in range(n + 1):
        i = (turn + k) % n
        if k < n and straight[i]:
            start = k if start is None else start
        elif start is not None:
            runs.append((k - start, turn + start))
            start = None
    zones = []
    for length, first in sorted(runs, reverse=True)[:3]:
        if length * STEP_M < 420:
            continue
        begin, end = first + int(130 / STEP_M), first + length - int(110 / STEP_M)
        detect = first - int(110 / STEP_M)
        # A zone that runs over the start line is cut there: the game measures from it.
        zones.append((detect % n, begin % n, end % n))
    return sorted(zones, key=lambda z: z[1])


def export() -> None:
    circuits = []
    for key in CIRCUITS:
        circuit = _definition(key)
        circuits.append(circuit)
        print(key, len(circuit["points"]), circuit["source"])  # type: ignore[arg-type]
    out = HERE.parent / "apps/race/src/track/real-circuits.json"
    out.write_text(json.dumps(circuits, separators=(",", ":")))


if __name__ == "__main__":
    fetch() if sys.argv[1:] == ["--fetch"] else export()
