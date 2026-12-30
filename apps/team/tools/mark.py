# ruff: noqa: E501
"""The GARUDA wordmark, drawn from straight strokes and one corner radius. Not a font.

python mark.py            prints the letters as JSON (y points up, capitals are 100 tall)
"""

import json
import math

S = 25.0  # stroke
R = 30.0  # outer corner
GAP = 8.5


def path(points: list[tuple[float, float, float]]) -> str:
    """A closed outline; each point carries the radius of its corner."""
    out = []
    n = len(points)
    for i, (x, y, r) in enumerate(points):
        px, py, _ = points[i - 1]
        nx, ny, _ = points[(i + 1) % n]
        a, b = math.hypot(px - x, py - y), math.hypot(nx - x, ny - y)
        ka, kb = min(r, a / 2) / a, min(r, b / 2) / b
        ax, ay = x + (px - x) * ka, y + (py - y) * ka
        bx, by = x + (nx - x) * kb, y + (ny - y) * kb
        out.append(f"{'L' if out else 'M'}{ax:.2f} {ay:.2f}")
        if r:
            # a little fuller than a circle, so corners do not look pinched
            c = 0.62
            out.append(
                f"C{ax + (x - ax) * c:.2f} {ay + (y - ay) * c:.2f} "
                f"{bx + (x - bx) * c:.2f} {by + (y - by) * c:.2f} {bx:.2f} {by:.2f}"
            )
    return "".join(out) + "Z"


r = R - S * 0.62  # inner corner


def letters() -> list[tuple[str, float, str]]:
    g = path([
        (0, 100, R), (104, 100, 0), (104, 100 - S, 0), (S, 100 - S, r), (S, S, r), (104 - S, S, 0),
        (104 - S, 38, 0), (54, 38, 0), (54, 61, 0), (104, 61, 0), (104, 0, 0), (0, 0, R),
    ])  # fmt: skip
    # The A is a wing: two feathers that meet at the top, and the bird's beak between them.
    a = path([
        (0, 0, 0), (40, 100, 0), (74, 100, 0), (114, 0, 0), (86, 0, 0), (57, 74, 0), (28, 0, 0),
    ]) + path([(41, 0, 0), (57, 41, 0), (73, 0, 0)])  # fmt: skip
    rr = path([
        (0, 0, 0), (0, 100, 0), (100, 100, R), (100, 33, R), (69, 33, 0), (101, 0, 0), (68, 0, 0),
        (37, 33, 0), (S, 33, 0), (S, 0, 0),
    ]) + path([(S, 100 - S, 0), (S, 57, 0), (100 - S, 57, r * 0.6), (100 - S, 100 - S, r * 0.6)])  # fmt: skip
    u = path([
        (0, 100, 0), (S, 100, 0), (S, S, r), (104 - S, S, r), (104 - S, 100, 0), (104, 100, 0),
        (104, 0, R), (0, 0, R),
    ])  # fmt: skip
    d = path([(0, 0, 0), (0, 100, 0), (104, 100, R), (104, 0, R)]) + path([
        (S, 100 - S, 0), (S, S, 0), (104 - S, S, r), (104 - S, 100 - S, r),
    ])  # fmt: skip
    return [
        ("G", 104, g),
        ("A", 114, a),
        ("R", 102, rr),
        ("U", 104, u),
        ("D", 104, d),
        ("A", 114, a),
    ]


# Pairs that touch a slope sit closer.
KERN = {"GA": -2.0, "AR": -1.0, "DA": -5.0}


def mark() -> dict:
    x, out, last = 0.0, [], ""
    for c, wide, d in letters():
        x += KERN.get(last + c, 0) if last else 0
        out.append({"c": c, "x": round(x, 2), "d": d})
        x += wide + GAP
        last = c
    return {"width": round(x - GAP, 2), "height": 100, "letters": out}


if __name__ == "__main__":
    print(json.dumps(mark()))
