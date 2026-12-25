"""Garuda with narrower rear wheels, for the 34 mm rear gap of the 2026-27 rules (T7.2.2).

Takes 2 mm out of the middle of each rear wheel, so rim, chamfers and outer face stay as drawn, and
moves the inner bearings and the carrier tube out to meet it. The car keeps its width.

    uv run python scripts/narrow_rear_wheels.py data/designs/garuda_nf26_v2/source.step out.step
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np
from build123d import Compound, Keep, Location, Plane, export_step, import_step, split

from daedalus.geometry import _labelled_solids

TAKE_MM = 2.0


def shifted(solid: Any, axis: int, by: float) -> Any:
    move = [0.0, 0.0, 0.0]
    move[axis] = by
    return solid.moved(Location(tuple(move)))


def narrowed(wheel: Any, axis: int, outward: float) -> Any:
    """Cut the wheel at its middle, take a slice from the inner half and close the gap."""
    box = wheel.bounding_box()
    low, high = tuple(box.min)[axis], tuple(box.max)[axis]
    middle = (low + high) / 2
    normal = [0.0, 0.0, 0.0]
    normal[axis] = outward

    def half(at: float, outer: bool) -> Any:
        origin = [0.0, 0.0, 0.0]
        origin[axis] = at
        plane = Plane(origin=tuple(origin), z_dir=tuple(normal))
        return split(wheel, bisect_by=plane, keep=Keep.TOP if outer else Keep.BOTTOM)

    outer = half(middle, True)
    inner = shifted(half(middle - outward * TAKE_MM, False), axis, outward * TAKE_MM)
    joined = outer.fuse(inner)
    return joined.clean() if hasattr(joined, "clean") else joined


def main(source: Path, target: Path) -> None:
    solids = _labelled_solids(import_step(source))
    sizes = {name: np.array(tuple(s.bounding_box().size)) for name, s in solids}
    centres = {name: np.array(tuple(s.bounding_box().center())) for name, s in solids}
    left, right = (
        next(n for n in sizes if n.startswith(f"Wheel_rear_{x}")) for x in ("left", "right")
    )
    axis = int(np.argmax(np.abs(centres[left] - centres[right])))
    middle = (centres[left][axis] + centres[right][axis]) / 2
    along = next(
        i
        for i in range(3)
        if i != axis and abs(centres[left][i] - centres["Wheel_front_left"][i]) > 50
    )
    out = []
    for name, solid in solids:
        near = abs(centres[name][along] - centres[left][along]) < 5
        outward = float(np.sign(centres[name][axis] - middle))
        if name in (left, right):
            solid = narrowed(solid, axis, outward)
        elif near and "bearing" in name.lower():
            inner = abs(centres[name][axis] - middle) < abs(centres[left][axis] - middle)
            solid = shifted(solid, axis, outward * TAKE_MM) if inner else solid
        elif near and "carrier" in name.lower():
            solid = (
                shifted(solid, axis, TAKE_MM)
                .fuse(solid)
                .fuse(shifted(solid, axis, -TAKE_MM))
                .clean()
            )
        solid.label = name
        out.append(solid)
    export_step(Compound(label="Garuda NF26, 2026-27 rear wheels", children=out), target)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
