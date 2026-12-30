"""The real numbers behind the film: the race run, the solved air, the lettering and the side line.

    uv run --no-project --with numpy --with fonttools --with brotli --with shapely --with trimesh \
        python data.py <published site folder> <Anybody woff2> <car-raw.glb> <out folder>
"""

import json
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
import trimesh
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from shapely import unary_union
from shapely.geometry import Polygon

SITE, FONT, CAR, OUT = (Path(a) for a in sys.argv[1:5])
RUN = "garuda_10mm_settled"


def race() -> dict:
    answers = json.loads((SITE / "public/hosted/answers.json").read_text())
    for key, value in answers.items():
        if "race/simulate" not in key or '"cda_m2":0.0015' not in key:
            continue
        if isinstance(value, str):
            value = json.loads((SITE / "public" / value.lstrip("/")).read_text())
        t = np.array(value["time_axis"]["values"])
        ch = {c["name"]: np.array(c["values"]) for c in value["channels"]}
        at = np.linspace(0, t[-1], 160)
        return {
            "time_s": value["time_s"],
            "peak_m_s": value["peak_speed_m_s"],
            "t": at.round(5).tolist(),
            "x": np.interp(at, t, ch["position"]).round(4).tolist(),
            "v": np.interp(at, t, ch["velocity"]).round(3).tolist(),
        }
    raise SystemExit("no race run in the published answers")


def air(points: int = 56, most: int = 150) -> bytes:
    """The air lines nearest the car, all cut to the same number of points: x, y, z, speed."""
    meta = json.loads((SITE / f"data/runs/{RUN}/viz/viz.json").read_text())["layers"]["streamlines"]
    raw = (SITE / f"public/hosted/cfd/runs/{RUN}/viz.bin").read_bytes()

    def read(ref: dict, kind: str) -> np.ndarray:
        return np.frombuffer(raw, kind, ref["length"], ref["offset"])

    xyz = read(meta["positions"], "<f4").reshape(-1, 3) * 10
    speed, ends = read(meta["scalar"], "<f4"), read(meta["offsets"], "<u4")
    rng = np.random.default_rng(4)
    lines = []
    for a, b in pairwise(ends):
        p, s = xyz[a:b], speed[a:b]
        keep = (p[:, 0] > -0.3) & (p[:, 0] < 4.6)
        p, s = p[keep], s[keep]
        if len(p) < 30 or p[-1, 0] < 1.2:
            continue
        near = p[np.abs(p[:, 0] - 0.9).argmin()]
        if (abs(near[1]) < 0.36 and near[2] < 0.64) or rng.random() < 0.08:
            lines.append((abs(near[1]) + near[2] * 0.3 + rng.random() * 0.25, p, s))
    lines.sort(key=lambda item: item[0])
    out = []
    for _, p, s in lines[:most]:
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        at = np.linspace(0, d[-1], points)
        x, y, z = (np.interp(at, d, p[:, i]) for i in range(3))
        # web axes: y up, z towards the viewer
        out.append(np.c_[x, z, -y, np.interp(at, d, s)])
    print("air lines", len(out))
    return np.round(np.array(out) * 4096).astype("<i2").tobytes()


def letters(word: str) -> dict:
    font = TTFont(FONT)
    top = {a.axisTag: a.maxValue for a in font["fvar"].axes if a.axisTag in ("wdth", "wght")}
    instancer.instantiateVariableFont(font, top, inplace=True)
    glyphs, cmap, x, out = font.getGlyphSet(), font.getBestCmap(), 0, []
    for c in word:
        name, pen = cmap[ord(c)], SVGPathPen(glyphs)
        glyphs[name].draw(pen)
        out.append({"c": c, "x": x, "d": pen.getCommands()})
        x += glyphs[name].width
    return {"width": x, "height": font["OS/2"].sCapHeight, "letters": out}


def profile() -> str:
    """The car's outline from the side, as one SVG line, 0 to 2043 wide."""
    scene = trimesh.load(CAR)
    shapes = []
    for node in scene.graph.nodes_geometry:
        turn, name = scene.graph[node]
        m = scene.geometry[name].copy().apply_transform(turn)
        for tri in m.triangles[:, :, :2]:
            p = Polygon(tri)
            if p.area > 1e-7:
                shapes.append(p)
    whole = unary_union(shapes).buffer(0.004).buffer(-0.004)
    if whole.geom_type != "Polygon":
        whole = max(whole.geoms, key=lambda g: g.area)
    line = whole.simplify(0.0012).exterior.coords
    return "M" + "L".join(f"{x * 1000:.0f} {600 - y * 1000:.0f}" for x, y in line) + "Z"


OUT.mkdir(parents=True, exist_ok=True)
(OUT / "air.bin").write_bytes(air())
(OUT / "film.json").write_text(
    json.dumps(
        {"race": race(), "word": letters("GARUDA"), "profile": profile()}, separators=(",", ":")
    )
)
for f in ("air.bin", "film.json"):
    print(f, (OUT / f).stat().st_size)
