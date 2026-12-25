"""Real Formula 1 sessions from OpenF1, and the lap and race analysis done on them.

Everything downloaded is kept in data/f1, so a session opens offline once it has been seen. OpenF1
is an independent project (CC BY-NC-SA 4.0); its car channels arrive about four times a second, so a
speed trace is good to a few metres and a time gap inside a corner to a few hundredths.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from typing import Any, cast

import numpy as np
from numpy.typing import NDArray

from daedalus.paths import REPO_ROOT, data_root

FloatArray = NDArray[np.float64]
Rows = list[dict[str, Any]]
SOURCE = "https://api.openf1.org/v1/"
G = 9.81
POINTS = 800  # samples per lap: 5 to 9 m apart
MINI_SECTORS = 24
CORNER_HALF_M = 90.0
SETTLED = timedelta(days=1)  # results of a session this old no longer change
_one_at_a_time = threading.Lock()


class F1DataError(Exception):
    """OpenF1 could not answer and nothing was saved earlier."""


# --- download ------------------------------------------------------------------------------------


def fetch(endpoint: str, *filters: str, keep: bool = True) -> Rows:
    """Rows of one OpenF1 endpoint. `filters` are ready-made, e.g. "session_key=11322"."""
    query = "&".join(urllib.parse.quote(f, safe="=<>:.-") for f in filters)
    name = hashlib.sha256(f"{endpoint}?{query}".encode()).hexdigest()[:20]
    saved = data_root() / "f1" / f"{endpoint}-{name}.json"
    if keep and saved.is_file():
        return cast(Rows, json.loads(saved.read_text()))
    # Their free limit is a few requests a second; one at a time with a short rest stays inside it.
    with _one_at_a_time:
        for wait in (0.0, 1.5, 4.0, 8.0):
            time.sleep(wait)
            try:
                with urllib.request.urlopen(f"{SOURCE}{endpoint}?{query}", timeout=30) as reply:  # noqa: S310
                    rows: Rows = json.load(reply)
                break
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    rows = []
                    break
                if error.code != 429:
                    raise F1DataError(f"OpenF1 answered {error.code}") from error
            except OSError as error:
                raise F1DataError("OpenF1 cannot be reached, and this is not saved yet") from error
        else:
            raise F1DataError("OpenF1 is busy; try again in a minute")
        time.sleep(0.25)
    if keep and rows:
        _save(saved, rows)
    return rows


def _save(path: Path, rows: Rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(f".{threading.get_ident()}.part")
    part.write_text(json.dumps(rows, separators=(",", ":")))
    part.replace(path)


def _when(text: str) -> datetime:
    return datetime.fromisoformat(text)


def sessions(year: int) -> Rows:
    """Sessions of a year that have been run, newest first."""
    now = datetime.now(UTC)
    rows = fetch("sessions", f"year={year}", keep=year < now.year)
    done = [r for r in rows if not r.get("is_cancelled") and _when(r["date_end"]) < now]
    fields = ("session_key", "session_name", "session_type", "circuit_short_name", "country_name")
    return [
        {**{k: r[k] for k in fields}, "date": r["date_start"], "year": year}
        for r in sorted(done, key=lambda r: r["date_start"], reverse=True)
    ]


@lru_cache(maxsize=16)
def _session_row(key: int) -> dict[str, Any]:
    rows = fetch("sessions", f"session_key={key}")
    if not rows:
        raise F1DataError(f"there is no session {key}")
    return rows[0]


def _keep(key: int) -> bool:
    return _when(_session_row(key)["date_end"]) < datetime.now(UTC) - SETTLED


def session(key: int) -> dict[str, Any]:
    """Drivers in finishing or lap-time order, every timed lap, tyres and weather."""
    row, keep = _session_row(key), _keep(key)
    only = f"session_key={key}"
    people = {d["driver_number"]: d for d in fetch("drivers", only, keep=keep)}
    laps = fetch("laps", only, keep=keep)
    stints = fetch("stints", only, keep=keep)
    weather = fetch("weather", only, keep=keep)
    results = {r["driver_number"]: r for r in fetch("session_result", only, keep=keep)}
    drivers = []
    for number, person in people.items():
        own = [x for x in laps if x["driver_number"] == number]
        timed = [x for x in own if x.get("lap_duration") and x.get("date_start")]
        best = min(timed, key=lambda x: x["lap_duration"], default=None)
        drivers.append(
            {
                "number": number,
                "code": person["name_acronym"],
                "name": f"{person['first_name']} {person['last_name']}",
                "team": person["team_name"],
                "colour": f"#{person.get('team_colour') or '8a8f98'}",
                "position": (results.get(number) or {}).get("position"),
                "best_lap": best["lap_number"] if best else None,
                "best_time": best["lap_duration"] if best else None,
                "laps": [
                    {
                        "lap": x["lap_number"],
                        "time": x["lap_duration"],
                        "sectors": [x.get(f"duration_sector_{i}") for i in (1, 2, 3)],
                        "trap": x.get("st_speed"),
                        "tyre": _tyre(stints, number, x["lap_number"]),
                    }
                    for x in timed
                ],
            }
        )
    drivers.sort(key=lambda d: (d["position"] or 99, d["best_time"] or 1e9))
    return {
        "session_key": key,
        "name": row["session_name"],
        "circuit": row["circuit_short_name"],
        "country": row["country_name"],
        "year": row["year"],
        "date": row["date_start"],
        "is_race": row["session_type"] == "Race",
        "drivers": drivers,
        "weather": _weather(weather),
        "provenance": "measured",
        "source": "OpenF1 (CC BY-NC-SA 4.0)",
    }


def _tyre(stints: Rows, number: int, lap: int) -> dict[str, Any] | None:
    for s in stints:
        if s["driver_number"] == number and s["lap_start"] <= lap <= (s["lap_end"] or 999):
            return {
                "compound": (s.get("compound") or "UNKNOWN").upper(),
                "age": (s.get("tyre_age_at_start") or 0) + lap - s["lap_start"],
            }
    return None


def _weather(rows: Rows) -> dict[str, float] | None:
    if not rows:
        return None
    mean = {
        out: round(float(np.mean([r[name] for r in rows if r.get(name) is not None])), 1)
        for name, out in (
            ("air_temperature", "air_c"),
            ("track_temperature", "track_c"),
            ("wind_speed", "wind_m_s"),
            ("humidity", "humidity_pct"),
        )
    }
    return {**mean, "rain": float(any(r.get("rainfall") for r in rows))}


# --- one lap -------------------------------------------------------------------------------------


def lap_trace(key: int, driver: int, lap: int) -> dict[str, Any]:
    """Speed, pedals, gear, position and g-forces of one lap at even steps of distance."""
    row = next(
        (x for x in fetch("laps", f"session_key={key}", keep=_keep(key))
         if x["driver_number"] == driver and x["lap_number"] == lap),
        None,
    )  # fmt: skip
    if row is None or not row.get("lap_duration") or not row.get("date_start"):
        raise ValueError(f"driver {driver} has no timed lap {lap} in this session")
    start = _when(row["date_start"])
    lap_time = float(row["lap_duration"])
    window = (
        f"session_key={key}",
        f"driver_number={driver}",
        f"date>={(start - timedelta(seconds=1)).isoformat()}",
        f"date<={(start + timedelta(seconds=lap_time + 1)).isoformat()}",
    )
    car, place = fetch("car_data", *window), fetch("location", *window)
    if len(car) < 40 or len(place) < 40:
        raise ValueError("this lap has too little telemetry to draw")

    def clock(rows: Rows) -> FloatArray:
        return np.array([(_when(r["date"]) - start).total_seconds() for r in rows])

    def column(rows: Rows, name: str) -> FloatArray:
        return np.array([float(r.get(name) or 0) for r in rows])

    tc, tp = clock(car), clock(place)
    speed = column(car, "speed")
    fine = np.linspace(0, lap_time, 4000)
    metres = np.concatenate([[0], np.cumsum(np.diff(fine) * _middle(np.interp(fine, tc, speed)))])
    metres /= 3.6
    even = np.linspace(0, metres[-1], POINTS)
    t = np.interp(even, metres, fine)
    channels = {
        "speed": np.interp(t, tc, speed),
        "throttle": np.clip(np.interp(t, tc, column(car, "throttle")), 0, 100),
        # Brake is on or off in the feed, and 104 marks a missing reading.
        "brake": np.where(column(car, "brake") > 0, 100.0, 0.0)[_nearest(tc, t)],
        "gear": column(car, "n_gear")[_nearest(tc, t)],
        "rpm": np.interp(t, tc, column(car, "rpm")),
    }
    x, y, z = (np.interp(t, tp, column(place, c)) / 10 for c in "xyz")
    return _finish(even, t, channels, x, y, z) | {
        "lap_time": lap_time,
        "sectors": [row.get(f"duration_sector_{i}") for i in (1, 2, 3)],
    }


def _middle(v: FloatArray) -> FloatArray:
    return np.asarray((v[1:] + v[:-1]) / 2, dtype=np.float64)


def _nearest(times: FloatArray, at: FloatArray) -> NDArray[np.int64]:
    after = np.clip(np.searchsorted(times, at), 1, len(times) - 1)
    return np.asarray(np.where(at - times[after - 1] < times[after] - at, after - 1, after))


def _smooth(v: FloatArray, sigma: float) -> FloatArray:
    from scipy.ndimage import gaussian_filter1d

    return np.asarray(gaussian_filter1d(v, sigma, mode="nearest"), dtype=np.float64)


def _finish(
    s: FloatArray,
    t: FloatArray,
    channels: dict[str, FloatArray],
    x: FloatArray,
    y: FloatArray,
    z: FloatArray,
) -> dict[str, Any]:
    """Add g-forces, which the feed does not carry: braking from speed, cornering from the path."""
    v = _smooth(channels["speed"], 1.5) / 3.6
    ds = float(s[1] - s[0])
    channels["long_g"] = _smooth(v * np.gradient(v, ds) / G, 1.0)
    xs, ys = _smooth(x, 3.0), _smooth(y, 3.0)
    dx, dy = np.gradient(xs, ds), np.gradient(ys, ds)
    bend = (dx * np.gradient(dy, ds) - dy * np.gradient(dx, ds)) / np.maximum(
        (dx**2 + dy**2) ** 1.5, 1e-6
    )
    channels["lat_g"] = np.clip(v**2 * _smooth(bend, 2.0) / G, -7, 7)
    digits = {"speed": 1, "throttle": 0, "brake": 0, "gear": 0, "rpm": 0, "long_g": 2, "lat_g": 2}
    return {
        "s": s.round(1).tolist(),
        "t": t.round(3).tolist(),
        **{name: values.round(digits[name]).tolist() for name, values in channels.items()},
        "x": x.round(1).tolist(),
        "y": y.round(1).tolist(),
        "z": z.round(1).tolist(),
    }


def driven_trace(lap: dict[str, Any], like: dict[str, Any]) -> dict[str, Any]:
    """A lap driven in our race game, stretched onto the real lap's distance and path.

    The game follows the middle of the road and the car's own integral drifts by a per cent or so,
    so both laps are laid from line to line.
    """
    own = np.asarray(lap["s"], dtype=np.float64)
    if len(own) < 100 or np.any(np.diff(own) <= 0):
        raise ValueError("this driven lap is incomplete")
    share = own / own[-1]
    even = np.asarray(like["s"], dtype=np.float64)
    at = even / even[-1]

    def channel(name: str) -> FloatArray:
        values = np.asarray(lap[name], dtype=np.float64)
        if len(values) != len(own):
            raise ValueError("this driven lap is incomplete")
        return np.asarray(np.interp(at, share, values), dtype=np.float64)

    t = channel("t")
    t = (t - t[0]) * float(lap["lapTime"]) / (t[-1] - t[0])
    channels = {name: channel(name) for name in ("speed", "throttle", "brake")}
    channels["gear"] = np.round(channel("gear"))
    x, y, z = (np.asarray(like[c], dtype=np.float64) for c in "xyz")
    return _finish(even, t, channels, x, y, z) | {
        "lap_time": float(lap["lapTime"]),
        "sectors": [None, None, None],
    }


# --- laps against each other ---------------------------------------------------------------------


@lru_cache(maxsize=1)
def _corner_maps() -> dict[str, list[tuple[str, float, float]]]:
    maps = {}
    for path in (REPO_ROOT / "racing" / "gps").glob("*.json"):
        record = json.loads(path.read_text())
        maps[record["circuit"]] = [
            (f"{number}{letter}", x, y) for number, letter, x, y in record["corners"]
        ]
    return maps


def compare(circuit: str, traces: list[dict[str, Any]]) -> dict[str, Any]:
    """Lay laps over the first one: time gap, corner by corner, and who owns each stretch."""
    base = traces[0]
    s = np.asarray(base["s"], dtype=np.float64)
    share = s / s[-1]
    laps = []
    for trace in traces:
        own = np.asarray(trace["s"], dtype=np.float64)
        laps.append(
            {
                name: np.interp(share, own / own[-1], np.asarray(trace[name], dtype=np.float64))
                for name in ("t", "speed", "throttle", "brake", "gear", "long_g", "lat_g")
            }
        )
    deltas = [_smooth(lap["t"] - laps[0]["t"], 1.0) for lap in laps]
    x, y = (np.asarray(base[c], dtype=np.float64) for c in "xy")
    corners = []
    for name, cx, cy in _corner_maps().get(circuit, []):
        i = int(np.argmin(np.hypot(x - cx, y - cy)))
        near = np.flatnonzero(np.abs(s - s[i]) <= CORNER_HALF_M)
        rows = []
        for lap in laps:
            slow = near[int(np.argmin(lap["speed"][near]))]
            before = np.arange(max(0, slow - 45), slow + 1)
            braking = before[lap["brake"][before] > 50]
            after = np.arange(slow, min(len(s), slow + 45))
            flat = after[lap["throttle"][after] >= 98]
            rows.append(
                {
                    "min_speed": round(float(lap["speed"][slow]), 1),
                    "gear": int(lap["gear"][slow]),
                    "brake_m": round(float(s[slow] - s[braking[0]]), 0) if len(braking) else None,
                    "full_throttle_m": round(float(s[flat[0]] - s[slow]), 0) if len(flat) else None,
                    "peak_g": round(float(np.abs(lap["lat_g"][near]).max()), 1),
                    "gained_s": round(
                        float(
                            (lap["t"][near[-1]] - lap["t"][near[0]])
                            - (laps[0]["t"][near[-1]] - laps[0]["t"][near[0]])
                        ),
                        3,
                    ),
                }
            )
        corners.append({"name": name, "s": round(float(s[i]), 0), "laps": rows})
    corners.sort(key=lambda c: cast(float, c["s"]))
    edges = np.linspace(0, len(s) - 1, MINI_SECTORS + 1).round().astype(int)
    owners = [
        int(np.argmin([lap["t"][b] - lap["t"][a] for lap in laps])) for a, b in pairwise(edges)
    ]
    return {
        "s": base["s"],
        "x": base["x"],
        "y": base["y"],
        "z": base["z"],
        "delta": [d.round(3).tolist() for d in deltas],
        "corners": corners,
        "mini_sectors": {"edges": edges.tolist(), "owner": owners},
        "summary": [_summary(lap, s) for lap in laps],
    }


def _summary(lap: dict[str, FloatArray], s: FloatArray) -> dict[str, float]:
    dt = np.diff(lap["t"], prepend=0)
    whole = float(lap["t"][-1])

    def part(mask: NDArray[np.bool_]) -> float:
        return round(100 * float(dt[mask].sum()) / whole, 1)

    return {
        "top_speed": round(float(lap["speed"].max()), 0),
        "mean_speed": round(float(s[-1]) / whole * 3.6, 1),
        "slowest": round(float(lap["speed"].min()), 0),
        "full_throttle_pct": part(lap["throttle"] >= 98),
        "braking_pct": part(lap["brake"] > 50),
        "coasting_pct": part((lap["throttle"] < 5) & (lap["brake"] <= 50)),
        "peak_brake_g": round(float(-lap["long_g"].min()), 1),
        "peak_corner_g": round(float(np.abs(lap["lat_g"]).max()), 1),
        "gear_changes": int(np.count_nonzero(np.diff(lap["gear"]))),
    }


# --- a race --------------------------------------------------------------------------------------


def race(key: int) -> dict[str, Any]:
    """Positions and gaps lap by lap, stints, pit stops, tyre wear and race control."""
    info = session(key)
    if not info["is_race"]:
        raise ValueError("this session is not a race")
    keep, only = _keep(key), f"session_key={key}"
    laps = [x for x in fetch("laps", only, keep=keep) if x.get("date_start")]
    stints = fetch("stints", only, keep=keep)
    last = max(x["lap_number"] for x in laps)
    # When each driver crossed the line to end each lap: those times give the running order.
    crossed: dict[int, dict[int, float]] = {}
    zero = min(_when(x["date_start"]) for x in laps)
    for x in laps:
        begun = (_when(x["date_start"]) - zero).total_seconds()
        own = crossed.setdefault(x["driver_number"], {})
        own[x["lap_number"] - 1] = begun
        if x.get("lap_duration"):
            own.setdefault(x["lap_number"], begun + x["lap_duration"])
    lines = []
    for driver in info["drivers"]:
        number = driver["number"]
        position: list[int | None] = []
        gap: list[float | None] = []
        for lap in range(1, last + 1):
            at = crossed.get(number, {}).get(lap)
            everyone = [c[lap] for c in crossed.values() if lap in c]
            position.append(None if at is None else 1 + sum(o < at for o in everyone))
            gap.append(None if at is None else round(at - min(everyone), 3))
        lines.append(
            {
                "number": number,
                "position": position,
                "gap": gap,
                "stints": [
                    {
                        "compound": (x.get("compound") or "UNKNOWN").upper(),
                        "from": x["lap_start"],
                        "to": x["lap_end"] or last,
                        "age": x.get("tyre_age_at_start") or 0,
                    }
                    for x in stints
                    if x["driver_number"] == number
                ],
            }
        )
    control = [
        {"lap": m.get("lap_number"), "flag": m.get("flag"), "text": m["message"]}
        for m in fetch("race_control", only, keep=keep)
        if m.get("category") in ("Flag", "SafetyCar") and m.get("flag") not in ("BLUE", "CLEAR")
    ]
    pits = [
        {"number": p["driver_number"], "lap": p["lap_number"], "lane_s": p.get("lane_duration"),
         "stop_s": p.get("stop_duration")}
        for p in fetch("pit", only, keep=keep)
    ]  # fmt: skip
    return info | {
        "last_lap": last,
        "lines": lines,
        "pit_stops": pits,
        "control": control,
        "tyre_wear": tyre_wear(info["drivers"]),
    }


def tyre_wear(drivers: list[dict[str, Any]]) -> dict[str, Any]:
    """Time lost per lap of tyre age for each compound, with fuel burn and driver pace taken out.

    One straight-line fit over every clean lap: time = driver + fuel x lap + compound + wear x age.
    Laps slower than 103.5 % of the driver's median (traffic, pits, safety cars) are left out.
    """
    rows: list[tuple[int, int, str, int, float]] = []
    for driver in drivers:
        times = [x["time"] for x in driver["laps"] if x["lap"] > 2]
        if len(times) < 8:
            continue
        limit = 1.035 * float(np.median(times))
        rows += [
            (driver["number"], x["lap"], x["tyre"]["compound"], x["tyre"]["age"], x["time"])
            for x in driver["laps"]
            if x["lap"] > 2 and x["time"] < limit and x["tyre"]
        ]
    compounds = sorted({r[2] for r in rows if sum(q[2] == r[2] for q in rows) >= 25})
    rows = [r for r in rows if r[2] in compounds]
    people = sorted({r[0] for r in rows})
    if len(rows) < 60 or not compounds:
        return {"fits": [], "note": "Too few clean laps for a wear estimate."}
    k, c = len(people), len(compounds)
    a = np.zeros((len(rows), k + 1 + (c - 1) + c))
    b = np.array([r[4] for r in rows])
    for i, (number, lap, compound, age, _) in enumerate(rows):
        j = compounds.index(compound)
        a[i, people.index(number)] = 1
        a[i, k] = lap
        if j:
            a[i, k + j] = 1
        a[i, k + c + j] = age
    beta, _, rank, _ = np.linalg.lstsq(a, b, rcond=None)
    if rank < a.shape[1]:
        return {"fits": [], "note": "The stints overlap too much to separate wear from fuel."}
    rest = b - a @ beta
    spread = float(rest @ rest) / (len(rows) - rank)
    error = 1.96 * np.sqrt(np.diag(np.linalg.inv(a.T @ a)) * spread)
    fits = [
        {
            "compound": compound,
            "ms_per_lap": round(1000 * float(beta[k + c + j]), 1),
            "ms_error": round(1000 * float(error[k + c + j]), 1),
            "laps": sum(r[2] == compound for r in rows),
        }
        for j, compound in enumerate(compounds)
    ]
    return {
        "fits": fits,
        "fuel_ms_per_lap": round(1000 * float(beta[k]), 1),
        "note": "Straight-line fit on clean laps. The fuel term also holds the track gripping up.",
    }
