"""Real F1 circuits for the driving game, modelled in Blender from open data.

    uv run --no-project -p 3.13 --with bpy --with scipy python racing/circuits.py Silverstone out/
    uv run python racing/circuits.py --fetch      # refresh racing/gps

Shape: the surveyed centreline and widths of TUMFTM/racetrack-database where it has today's layout,
else the path of four fast qualifying laps (OpenF1) at an assumed width. Height: always those laps.
What is beside the road (kerbs, run-off, grass, barriers, stands, trees) is modelled, not surveyed.

The meshes are named the way LibreCorsa's scripts/tracks/build_blender_track.py reads them, and the
band-along-a-centreline method follows its scripts/tracks/example_circuit.py (AGPL-3.0-or-later).
"""

from __future__ import annotations

import csv
import json
import math
import sys
import time
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d

HERE = Path(__file__).parent
GPS = HERE / "gps"
OPENF1 = "https://api.openf1.org/v1/"
TUM = "https://raw.githubusercontent.com/TUMFTM/racetrack-database/master/tracks/"
STEP_M = 2.0
KERB_M = 1.2
RUNOFF_M = 9.0
ASSUMED_WIDTH_M = 12.5
OUTDATED_M = 14.0  # a survey further than this from where the cars drive is not today's layout
SCENERY_SEED = 7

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
        record = {"year": session["year"], "session_key": session["session_key"], "laps": paths}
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


def _laps(key: str) -> Array:
    """The mean path of the saved laps, from the start line. Outlying laps are dropped."""
    record = json.loads((GPS / f"{key}.json").read_text())
    laps = [_loop(np.asarray(p, dtype=np.float64), 3000) for p in record["laps"] if len(p) > 150]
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
    from scipy.spatial import cKDTree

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
    loop[:, :2] = gaussian_filter1d(loop[:, :2], 2.5, axis=0, mode="wrap")
    from scipy.spatial import cKDTree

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


# --- model ---------------------------------------------------------------------------------------


class Model:
    """Bands of road, kerb, run-off, grass and barrier along one centreline."""

    def __init__(self, key: str) -> None:
        self.key = key
        self.p, self.left, self.right, self.source = centreline(key)
        n = len(self.p)
        self.n = n
        self.s = np.arange(n) * STEP_M
        t = np.roll(self.p, -1, 0)[:, :2] - np.roll(self.p, 1, 0)[:, :2]
        self.t = t / np.linalg.norm(t, axis=1)[:, None]
        self.across = np.column_stack([self.t[:, 1], -self.t[:, 0]])  # to the right
        nxt = np.roll(self.t, -1, 0)
        turn = (self.t[:, 0] * nxt[:, 1] - self.t[:, 1] * nxt[:, 0]) / STEP_M
        self.k = gaussian_filter1d(turn, 2.5, mode="wrap")  # left turns positive
        self.bank = np.clip(gaussian_filter1d(self.k, 12, mode="wrap") * 3.0, -0.07, 0.07)
        if key == "Zandvoort":  # Hugenholtz and the last corner are banked by 18 and 19 degrees
            corners = {0.147: 0.32, 0.945: 0.33}
            for at, slope in corners.items():
                away = np.abs((np.arange(n) / n - at + 0.5) % 1 - 0.5) * n * STEP_M
                side = np.sign(self.k[int(at * n)])
                self.bank += side * slope * np.exp(-((away / 65) ** 4))
        self.corner = (
            gaussian_filter1d((np.abs(self.k) > 1 / 260).astype(float), 6, mode="wrap") > 0.05
        )
        self.room = self._room()
        self.pit_side = self._pit_side()

    def _room(self) -> Array:
        """Distance to the nearest other part of the lap."""
        sub = np.arange(0, self.n, 4)
        q = self.p[sub, :2]
        d = np.linalg.norm(q[:, None] - q[None], axis=2)
        lap = np.abs(self.s[sub, None] - self.s[None, sub])
        d[np.minimum(lap, self.n * STEP_M - lap) < 90] = np.inf
        near = np.minimum(d.min(axis=1), 400.0)
        return np.asarray(np.interp(self.s, self.s[sub], near, period=self.n * STEP_M))

    def _pit_side(self) -> int:
        """Pits go inside the lap: +1 right, -1 left."""
        x, y = self.p[:, 0], self.p[:, 1]
        area = np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
        return -1 if area > 0 else 1

    def pit(self, i: int) -> float | None:
        """Middle of the pit lane from the centreline at sample i."""
        at = ((i * STEP_M + self.n * STEP_M / 2) % (self.n * STEP_M)) - self.n * STEP_M / 2
        half = (self.right if self.pit_side > 0 else self.left)[i]
        near, far = half + 3.0, half + 15.0
        e0, e1, x0, x1 = -230.0, -170.0, 110.0, 170.0

        def ramp(u: float) -> float:
            return near + (far - near) * (3 * u * u - 2 * u**3)

        if e0 <= at < e1:
            return ramp((at - e0) / (e1 - e0))
        if e1 <= at <= x0:
            return far
        if x0 < at <= x1:
            return ramp(1 - (at - x0) / (x1 - x0))
        return None

    def edges(self, side: int) -> tuple[Array, Array, Array, Array]:
        """Outer edges of road, kerb, run-off and barrier on one side."""
        half = self.right if side > 0 else self.left
        wide = gaussian_filter1d(self.k, 12, mode="wrap")
        inside = side * wide < 0
        radius = 1 / np.maximum(np.abs(self.k), 1e-6)
        limit = np.minimum(self.room / 2, np.where(inside, 0.85 * radius, np.inf)) - 0.5
        street = self.key in (
            "Monaco",
            "Singapore",
            "Baku",
            "Jeddah",
            "LasVegas",
            "Miami",
            "Madring",
        )
        if street:
            want = half + np.where(self.corner & ~inside, 7.0, 3.0)
        else:
            want = half + np.where(self.corner & ~inside, 32.0, np.where(self.corner, 12.0, 15.0))
        if side == self.pit_side:
            lane = np.array([self.pit(i) or 0.0 for i in range(self.n)])
            want = np.maximum(want, np.where(lane > 0, half + 24.0, 0.0))
        wall = np.minimum(gaussian_filter1d(want, 8, mode="wrap"), limit)
        wall = np.maximum(wall, half + 1.2)
        kerb = np.minimum(half + np.where(self.corner, KERB_M, 0.0), wall - 0.8)
        out = gaussian_filter1d((self.corner & ~inside).astype(float), 5, mode="wrap") > 0.3
        paved = np.where(out, RUNOFF_M, 0.0) if not street else np.full(self.n, 30.0)
        runoff = np.clip(kerb + paved, kerb, wall - 0.6)
        return half, kerb, runoff, wall

    def height(self, i: int, side: int, offset: float, edge: float) -> float:
        """The banked road plane out to `edge`, then 2 % down for drainage."""
        inner = min(offset, edge)
        return float(self.p[i, 2] + side * inner * self.bank[i] - 0.02 * max(offset - edge, 0))

    def at(self, i: int, offset: float) -> tuple[float, float]:
        x, y = self.p[i, :2] + self.across[i] * offset
        return float(x), float(y)


def build(key: str, out: Path) -> None:
    import bpy

    m = Model(key)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials: dict[str, Any] = {}

    def material(
        name: str, rgb: tuple[float, float, float], rough: float, metal: float = 0
    ) -> None:
        mat = bpy.data.materials.new(name)
        if mat.node_tree is None:
            mat.use_nodes = True
        node = next(x for x in mat.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        for ident, value in (("Base Color", (*rgb, 1)), ("Roughness", rough), ("Metallic", metal)):
            next(x for x in node.inputs if x.identifier == ident).default_value = value
        materials[name] = mat

    for name, rgb, rough, metal in (
        ("Asphalt", (0.055, 0.055, 0.06), 0.9, 0.0),
        ("KerbRed", (0.62, 0.03, 0.03), 0.7, 0.0),
        ("KerbWhite", (0.85, 0.85, 0.85), 0.7, 0.0),
        ("Runoff", (0.2, 0.2, 0.21), 0.9, 0.0),
        ("Grass", (0.075, 0.19, 0.04), 1.0, 0.0),
        ("Armco steel", (0.55, 0.57, 0.6), 0.45, 0.6),
        ("Paint", (0.9, 0.9, 0.9), 0.6, 0.0),
        ("Stand", (0.09, 0.13, 0.22), 0.7, 0.0),
        ("Seats", (0.05, 0.42, 0.42), 0.7, 0.0),
        ("Building", (0.75, 0.77, 0.8), 0.6, 0.0),
        ("Glass", (0.04, 0.07, 0.1), 0.15, 0.0),
        ("Ground", (0.06, 0.15, 0.035), 1.0, 0.0),
        ("Leaves", (0.035, 0.11, 0.025), 1.0, 0.0),
        ("Bark", (0.1, 0.07, 0.045), 1.0, 0.0),
        ("Teal", (0.0, 0.3, 0.32), 0.5, 0.0),
    ):
        material(name, rgb, rough, metal)

    def mesh(
        name: str, verts: Any, faces: Any, mats: list[str], pick: Any = None, uv: Any = None
    ) -> None:
        verts, faces = np.asarray(verts, float), np.asarray(faces, int)
        if not len(faces):
            return
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts.tolist(), [], faces.tolist())
        for mat in mats:
            me.materials.append(materials[mat])
        if pick is not None:
            me.polygons.foreach_set("material_index", np.asarray(pick, np.int32))
        if uv is not None:
            layer = me.uv_layers.new(name="UVMap")
            index = np.zeros(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", index)
            layer.data.foreach_set("uv", np.asarray(uv, np.float32)[index].ravel())
        me.update()
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, me))

    everywhere = list(range(m.n))

    def band(
        name: str,
        index: list[int],
        side: int,
        inner: Array,
        outer: Array,
        z: Callable[[int, float], float],
        mats: list[str],
        lat: int = 1,
        pick: Callable[[int], int] | None = None,
        scale: float = 5.0,
    ) -> None:
        verts, uv = [], []
        for i in index:
            for q in range(lat + 1):
                o = inner[i] + (outer[i] - inner[i]) * q / lat
                verts.append((*m.at(i, side * o), z(i, o)))
                uv.append((o / (12.0 if name.startswith("Road") else 5.0), m.s[i] / scale))
        faces, picked = [], []
        closed = len(index) == m.n
        w = lat + 1
        for a in range(len(index) if closed else len(index) - 1):
            b = (a + 1) % len(index)
            if min(outer[index[a]] - inner[index[a]], outer[index[b]] - inner[index[b]]) < 0.05:
                continue
            for q in range(lat):
                quad = (a * w + q, a * w + q + 1, b * w + q + 1, b * w + q)
                faces.append(quad if side < 0 else quad[::-1])
                picked.append(pick(index[a]) if pick else 0)
        faces = [f[::-1] for f in faces]
        flat = np.asarray(verts)
        fixed = []
        for f in faces:  # every surface faces up
            u, v = flat[f[1]] - flat[f[0]], flat[f[3]] - flat[f[0]]
            fixed.append(f if u[0] * v[1] - u[1] * v[0] > 0 else f[::-1])
        mesh(name, verts, fixed, mats, picked if pick else None, uv)

    band(
        "Road",
        everywhere,
        1,
        -m.left,
        m.right,
        lambda i, o: float(m.p[i, 2] + o * m.bank[i]),
        ["Asphalt"],
        lat=6,
        scale=12.0,
    )
    # White lines at both edges of the road
    for side, half in ((-1, m.left), (1, m.right)):
        band(
            f"Line_{side}",
            everywhere,
            side,
            half - 0.35,
            half - 0.2,
            lambda i, o, side=side: float(m.p[i, 2] + side * o * m.bank[i]) + 0.006,
            ["Paint"],
        )
    walls: dict[int, Array] = {}
    for side, tag in ((-1, "L"), (1, "R")):
        half, kerb, runoff, wall = m.edges(side)
        walls[side] = wall
        band(
            f"Kerb_{tag}",
            everywhere,
            side,
            half,
            kerb,
            lambda i, o, side=side, half=half: m.height(i, side, o, half[i] + KERB_M) + 0.012,
            ["KerbRed", "KerbWhite"],
            pick=lambda i: int(m.s[i] // 4) % 2,
        )

        def ground(i: int, o: float, side: int = side, kerb: Array = kerb) -> float:
            return m.height(i, side, o, kerb[i])

        band(f"Runoff_{tag}", everywhere, side, kerb, runoff, ground, ["Runoff"], lat=2)
        band(f"Grass_{tag}", everywhere, side, runoff, wall, ground, ["Grass"], lat=3)
        verts, faces = [], []
        for i in everywhere:
            g = ground(i, wall[i])
            for o, z in ((0, -0.3), (0, 1.05), (0.3, 1.05), (0.3, -0.3)):
                verts.append((*m.at(i, side * (wall[i] + o)), g + z))
            j = (i + 1) % m.n
            for q in range(3):
                faces.append((4 * i + q, 4 * i + q + 1, 4 * j + q + 1, 4 * j + q))
        mesh(f"Wall_{tag}", verts, faces, ["Armco steel"])
        # A verge outside the barrier, falling away to the ground below
        limit = np.maximum(np.minimum(m.room / 2 - 0.5, wall + 60), wall + 0.4)
        band(
            f"Verge_{tag}",
            everywhere,
            side,
            wall + 0.3,
            limit,
            lambda i, o, side=side, wall=wall: ground(i, wall[i], side) - 0.12 * (o - wall[i]),
            ["Ground"],
            lat=2,
        )
        if side == m.pit_side:
            lane = [i for i in np.roll(everywhere, 200) if m.pit(int(i)) is not None]
            lane = sorted((int(i) for i in lane), key=lambda i: (i + m.n // 2) % m.n)
            middle = np.array([m.pit(i) or 0.0 for i in everywhere])
            band(
                "PitLane",
                lane,
                side,
                middle - 3.6,
                middle + 3.6,
                lambda i, o, ground=ground: ground(i, o) + 0.012,
                ["Asphalt"],
                lat=2,
                scale=12.0,
            )
            line = [(*m.at(i, side * middle[i]), ground(i, middle[i]) + 0.3) for i in lane]
            _loose(bpy, "Track_PitLane", line, closed=False)
            _garages(m, mesh, lane, side, middle, ground)
    _stands(m, mesh, walls)
    _trees(m, mesh, walls)
    _gantry(m, mesh, walls)
    band(
        "StartLine",
        [0, 1],
        1,
        -m.left,
        m.right,
        lambda i, o: float(m.p[i, 2] + o * m.bank[i]) + 0.008,
        ["Paint"],
    )
    low, high = m.p[:, :2].min(0) - 900, m.p[:, :2].max(0) + 900
    # Terrain that follows the lap, so hills like Spa's do not leave the road on a cliff
    _terrain(m, mesh, low, high)
    _loose(bpy, "Track_Centreline", [(x, y, z + 0.5) for x, y, z in m.p], closed=True)
    arrow = bpy.data.objects.new("Track_Start", None)
    arrow.location = (*m.p[0, :2], m.p[0, 2] + 1)
    arrow.rotation_euler = (0, math.pi / 2, math.atan2(m.t[0, 1], m.t[0, 0]))
    bpy.context.scene.collection.objects.link(arrow)

    out.mkdir(parents=True, exist_ok=True)
    ident = key.lower()
    bpy.ops.export_scene.gltf(
        filepath=str(out / f"{ident}.glb"), export_format="GLB", use_mesh_edges=True
    )
    _, _, name, city, country, _, night = CIRCUITS[key]
    data = "TUMFTM racetrack-database (LGPL-3.0) and " if m.source["width"] == "surveyed" else ""
    settings = {
        "name": name,
        "layout": "Grand Prix",
        "country": country,
        "city": city,
        "baseAltitudeM": 2200 if key == "MexicoCity" else 0,
        "pitboxes": 20,
        "description": f"Real shape and hills from {data}OpenF1 qualifying laps. "
        "Kerbs, run-off and scenery are modelled, not surveyed.",
        "credit": {
            "title": name,
            "author": "Daedalus X",
            "url": "https://github.com/aditya160509/daedalus-x",
            "short": None,
            "license": "AGPL-3.0",
            "licenseUrl": "https://www.gnu.org/licenses/agpl-3.0.html",
        },
        "minWidthM": 8.5,
        "crestMinRadiusM": 150,
        **({"defaultTimeOfDay": "night"} if night else {}),
    }
    (out / f"{ident}.json").write_text(json.dumps(settings, indent=2))
    print(json.dumps({"circuit": key, **m.source}))


def _loose(bpy: Any, name: str, points: list[Any], closed: bool) -> None:
    n = len(points)
    me = bpy.data.meshes.new(name)
    edges = [(i, (i + 1) % n) for i in range(n if closed else n - 1)]
    me.from_pydata([tuple(map(float, p)) for p in points], edges, [])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, me))


def _box(verts: list[Any], faces: list[Any], corners: Array, low: float, high: float) -> None:
    """An upright block on four ground corners (counter-clockwise from above)."""
    b = len(verts)
    verts += [(*c, low) for c in corners] + [(*c, high) for c in corners]
    faces += [(b + 4, b + 5, b + 6, b + 7)]
    faces += [(b + q, b + (q + 1) % 4, b + 4 + (q + 1) % 4, b + 4 + q) for q in range(4)]


def _block(m: Model, i: int, j: int, near: float, far: float) -> Array:
    c = np.array([m.at(i, near), m.at(j, near), m.at(j, far), m.at(i, far)])
    area = np.sum(c[:, 0] * np.roll(c[:, 1], -1) - np.roll(c[:, 0], -1) * c[:, 1])
    return c if area > 0 else c[::-1]


def _garages(m: Model, mesh: Any, lane: list[int], side: int, middle: Array, ground: Any) -> None:
    walls: tuple[list[Any], list[Any]] = ([], [])
    glass: tuple[list[Any], list[Any]] = ([], [])
    straight = [i for i in lane if abs(((i + m.n // 2) % m.n - m.n // 2) * STEP_M + 30) < 130]
    for a, b in zip(straight[::4], straight[4::4], strict=False):
        if m.room[a] < 2 * (middle[a] + 26):
            continue
        near = middle[a] + 9.5
        z = ground(a, near)
        _box(*walls, _block(m, a, b, side * near, side * (near + 14)), z - 1, z + 4.2)
        _box(*glass, _block(m, a, b, side * (near + 1.2), side * (near + 13)), z + 4.2, z + 7.4)
        _box(*walls, _block(m, a, b, side * (near - 0.8), side * (near + 14)), z + 7.4, z + 7.9)
    mesh("Garages", *walls, ["Building"])
    mesh("Hospitality", *glass, ["Glass"])


def _stands(m: Model, mesh: Any, walls: dict[int, Array]) -> None:
    """Stepped grandstands opposite the pits and outside the slowest corners."""
    frame: tuple[list[Any], list[Any]] = ([], [])
    seats: tuple[list[Any], list[Any]] = ([], [])
    spots = [(int(o / STEP_M) % m.n, -m.pit_side) for o in range(-160, 120, 44)]
    slow = np.abs(gaussian_filter1d(m.k, 10, mode="wrap"))
    for _ in range(6):
        i = int(np.argmax(slow))
        spots += [((i + d) % m.n, 1 if m.k[i] > 0 else -1) for d in (-22, 0, 22)]
        slow[np.arange(i - 180, i + 180) % m.n] = 0
    for i, side in spots:
        j = (i + 19) % m.n
        base = walls[side][[i, j]].max() + 6
        if min(m.room[i], m.room[j]) < 2 * (base + 20):
            continue
        z = m.p[i, 2] - 1
        for row in range(9):
            near = base + row * 1.6
            top = z + 2.4 + row * 0.9
            _box(*frame, _block(m, i, j, side * near, side * (near + 1.6)), z - 6, top)
            _box(*seats, _block(m, i, j, side * (near + 0.7), side * (near + 1.3)), top, top + 0.45)
        _box(*frame, _block(m, i, j, side * (base + 4), side * (base + 16)), z + 15, z + 15.4)
        for k in (i, j):
            _box(
                *frame,
                _block(m, k, (k + 1) % m.n, side * (base + 14), side * (base + 14.5)),
                z,
                z + 15,
            )
    mesh("Grandstands", *frame, ["Stand"])
    mesh("Seats", *seats, ["Seats"])


def _trees(m: Model, mesh: Any, walls: dict[int, Array], count: int = 1400) -> None:
    from scipy.spatial import cKDTree

    dice = np.random.default_rng(SCENERY_SEED)
    tree = cKDTree(m.p[:, :2])
    leaves: tuple[list[Any], list[Any]] = ([], [])
    bark: tuple[list[Any], list[Any]] = ([], [])
    for _ in range(count):
        i = int(dice.integers(m.n))
        side = int(dice.choice([-1, 1]))
        away = walls[side][i] + 14 + dice.exponential(35)
        x, y = m.at(i, side * away)
        gap, near = tree.query([x, y])
        if gap < 45 or away > 220:
            continue
        z = m.p[int(near), 2] - 0.12 * min(gap - 15, 60) - 1
        tall, wide = dice.uniform(7, 15), dice.uniform(2.2, 4.2)
        ring = np.linspace(0, 2 * math.pi, 7)[:-1] + dice.uniform(0, 1)
        trunk = np.array(
            [[x - 0.25, y - 0.25], [x + 0.25, y - 0.25], [x + 0.25, y + 0.25], [x - 0.25, y + 0.25]]
        )
        _box(*bark, trunk, z - 2, z + tall * 0.35)
        for low, top, r in ((0.22, 0.7, 1.0), (0.45, 1.0, 0.7)):
            b = len(leaves[0])
            for a in ring:
                leaves[0].append(
                    (x + wide * r * math.cos(a), y + wide * r * math.sin(a), z + tall * low)
                )
            leaves[0].append((x, y, z + tall * top))
            leaves[1].extend((b + q, b + (q + 1) % 6, b + 6, b + 6) for q in range(6))
    tri = [f[:3] for f in leaves[1]]
    mesh("Tree_leaves", leaves[0], tri, ["Leaves"])
    mesh("Tree_trunks", *bark, ["Bark"])


def _gantry(m: Model, mesh: Any, walls: dict[int, Array]) -> None:
    posts: tuple[list[Any], list[Any]] = ([], [])
    board: tuple[list[Any], list[Any]] = ([], [])
    i, j = 4, 5
    z = float(m.p[i, 2])
    reach = {s: m.right[i] + 2.0 if s > 0 else m.left[i] + 2.0 for s in (-1, 1)}
    for s in (-1, 1):
        _box(*posts, _block(m, i, j, s * reach[s], s * (reach[s] + 0.5)), z - 1, z + 8)
    _box(*board, _block(m, i, j, -reach[-1], reach[1]), z + 6.2, z + 8)
    mesh("Gantry_posts", *posts, ["Armco steel"])
    mesh("Gantry_board", *board, ["Teal"])


def _terrain(m: Model, mesh: Any, low: Array, high: Array, cell: float = 40.0) -> None:
    from scipy.spatial import cKDTree

    tree = cKDTree(m.p[:, :2])
    nx, ny = (np.ceil((high - low) / cell)).astype(int) + 1
    gx, gy = np.meshgrid(
        low[0] + np.arange(nx) * cell, low[1] + np.arange(ny) * cell, indexing="ij"
    )
    flat = np.column_stack([gx.ravel(), gy.ravel()])
    gap, near = tree.query(flat, k=12)
    weight = 1 / np.maximum(gap, 20) ** 2
    z = (m.p[near, 2] * weight).sum(1) / weight.sum(1)
    # Under the road the ground stays clear of it; further out it levels off
    z = np.minimum(z, m.p[near, 2].min(1)) - 1.5 - 0.12 * np.clip(gap[:, 0], 0, 60)
    index = np.arange(nx * ny).reshape(nx, ny)
    a, b, c, d = index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]
    faces = np.stack([a, b, c, d], axis=-1).reshape(-1, 4)
    mesh("Ground", np.column_stack([flat, z]), faces, ["Ground"])


if __name__ == "__main__":
    if sys.argv[1:] == ["--fetch"]:
        fetch()
    elif len(sys.argv) == 3 and sys.argv[1] in CIRCUITS:
        build(sys.argv[1], Path(sys.argv[2]))
    else:
        raise SystemExit(f"{__doc__}\nCircuits: {', '.join(CIRCUITS)}")
