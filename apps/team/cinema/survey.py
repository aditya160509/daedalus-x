"""Makes `silverstone.npz` once: the real place, in metres, in the frame of the build book (x east, y north).

python apps/team/cinema/survey.py <formula-racing folder> <real-circuits.json> <TUM Silverstone.csv> <out.npz>      (numpy, scipy, pyproj)

The line and its heights come from formula-racing by Berkay Orhan (MIT), who sampled the 1 m laser survey of the Environment
Agency (Open Government Licence 3); woods, hedges, stands, buildings, roads and gravel from OpenStreetMap (ODbL), the widths
from the racetrack database of TUM (LGPL).
"""

import csv
import json
import sys
import xml.etree.ElementTree as Xml
from pathlib import Path

import numpy as np
from pyproj import Transformer
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

STEP = 0.5  # metres between two points of the line
START = (-160.0, 139.0)  # the start line in the frame of the build book
# What a thing of the map is for us. The first rule that fits wins.
KINDS = [
    ("stand", lambda t: t.get("building") == "grandstand" or t.get("leisure") == "bleachers"),
    ("house", lambda t: "building" in t),
    ("wood", lambda t: t.get("natural") in ("wood", "scrub") or t.get("landuse") == "forest"),
    ("water", lambda t: t.get("natural") == "water"),
    ("gravel", lambda t: t.get("natural") in ("sand", "shingle") or t.get("surface") == "gravel"),
    ("runway", lambda t: t.get("aeroway") == "runway"),
    ("raceway", lambda t: t.get("highway") == "raceway"),
    ("road", lambda t: t.get("highway") in ("service", "trunk", "primary", "tertiary", "unclassified", "trunk_link", "residential")),
    ("way", lambda t: t.get("highway") in ("track", "footway", "path", "pedestrian", "cycleway", "bridleway")),
    ("hedge", lambda t: t.get("barrier") == "hedge"),
    ("fence", lambda t: t.get("barrier") in ("fence", "wall", "guard_rail")),
    ("paved", lambda t: t.get("surface") in ("asphalt", "paved") or t.get("amenity") == "parking"),
    ("field", lambda t: t.get("landuse") in ("farmland", "meadow") or t.get("natural") == "grassland"),
    ("grass", lambda t: t.get("landuse") == "grass" or t.get("surface") == "grass"),
]
TALL = {"stand": 9.0, "house": 6.0}


def even(line: np.ndarray, step: float) -> np.ndarray:
    """A closed line with points at even steps, its columns smoothed by no more than the step asks for."""
    closed = np.vstack([line, line[:1]])
    way = np.r_[0, np.cumsum(np.hypot(*np.diff(closed[:, :2], axis=0).T))]
    n = round(way[-1] / step)
    return np.stack([np.interp(np.arange(n) * way[-1] / n, way, c) for c in closed.T], 1)


def rigid(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Turn and shift that lay line `a` on line `b`: the nearest points, thirty times."""
    turn, shift, tree = np.eye(2), b.mean(0) - a.mean(0), cKDTree(b)
    for _ in range(30):
        p = a @ turn.T + shift
        q = b[tree.query(p)[1]]
        u, _, v = np.linalg.svd((a - a.mean(0)).T @ (q - q.mean(0)))
        turn = v.T @ np.diag([1, np.sign(np.linalg.det(v.T @ u.T))]) @ u.T
        shift = q.mean(0) - turn @ a.mean(0)
    return turn, shift


def main() -> None:
    racing, ours, widths, out = map(Path, sys.argv[1:])
    place = racing / "references" / "silverstone"
    route = np.array([[float(v) for v in row] for row in list(csv.reader((place / "generated/route.csv").open()))[1:]])
    route[:, 1] *= -1  # they count to the south
    origin = json.loads((place / "generated/silverstone-build.json").read_text())["origin_bng"]
    circuits = json.loads(ours.read_text())
    mine = next(c for c in (circuits.values() if isinstance(circuits, dict) else circuits) if "silverstone" in json.dumps(c)[:300].lower())
    points = next(v for v in mine.values() if isinstance(v, list) and len(v) > 50)
    book = np.array([[p[0], -p[2]] for p in points], float)
    turn, shift = rigid(route[:, :2], even(book, 2.0))
    line = even(np.c_[route[:, :2] @ turn.T + shift, route[:, 2]], STEP)
    first = np.hypot(*(line[:, :2] - START).T).argmin()
    line = np.roll(line, -first, axis=0)
    ahead = np.roll(line, -8, axis=0) - line
    if np.cos(np.arctan2(ahead[0, 0], ahead[0, 1]) - np.radians(37)) < 0:  # the book drives to the north-east here
        line = np.roll(line[::-1], 1, axis=0)
    for k, soft in ((0, 6), (1, 6), (2, 24)):  # the map has corners every few metres, a road has none
        line[:, k] = gaussian_filter1d(line[:, k], soft, mode="wrap")
    tum = np.loadtxt(widths, delimiter=",", comments="#")
    t, move = rigid(tum[:, :2], line[:, :2])
    near = cKDTree(tum[:, :2] @ t.T + move).query(line[:, :2])[1]
    wide = np.stack([gaussian_filter1d(tum[near, k], 30, mode="wrap") for k in (2, 3)], 1)

    to_grid = Transformer.from_crs(4326, 27700, always_xy=True)
    root = Xml.parse(place / "geodata/osm/silverstone.osm").getroot()
    nodes = {n.get("id"): (float(n.get("lon")), float(n.get("lat"))) for n in root.iter("node")}
    spots = dict(zip(nodes, (np.stack(to_grid.transform(*np.array(list(nodes.values())).T), 1) - origin) @ turn.T + shift, strict=True))
    names, kind, tall, closed, starts, rows = [k for k, _ in KINDS], [], [], [], [0], []
    for w in root.iter("way"):
        tags = {x.get("k"): x.get("v") for x in w.iter("tag")}
        found = next((i for i, (_, fits) in enumerate(KINDS) if fits(tags)), None)
        refs = [n.get("ref") for n in w.iter("nd") if n.get("ref") in spots]
        if found is None or len(refs) < 2:
            continue
        rows += [spots[r] for r in refs]
        starts.append(len(rows))
        kind.append(found)
        closed.append(refs[0] == refs[-1] and len(refs) > 3)
        high = tags.get("height", "").split()[0:1]
        tall.append(float(high[0]) if high and high[0].replace(".", "").isdigit() else 3.2 * float(tags.get("building:levels", 0) or 0) or TALL.get(names[found], 0))
    np.savez_compressed(out, line=line.astype(np.float32), wide=wide.astype(np.float32), points=np.array(rows, np.float32), starts=np.array(starts), kind=np.array(kind, np.int8),
                        tall=np.array(tall, np.float32), closed=np.array(closed), names=np.array(names))  # fmt: skip
    off = cKDTree(even(book, 2.0)).query(line[:, :2])[0]
    print(f"line {len(line) * STEP:.0f} m, {np.median(off):.1f} m (median) from the old one; {len(kind)} things:", {n: kind.count(i) for i, n in enumerate(names)})
    print("heights", line[:, 2].min().round(1), line[:, 2].max().round(1), "width", wide.sum(1).min().round(1), wide.sum(1).max().round(1))


if __name__ == "__main__":
    main()
