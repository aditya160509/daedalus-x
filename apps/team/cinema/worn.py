"""What use did to things: the wear of NVIDIA's Rally (`kit/fitout/wear.py`, Apache 2.0, unchanged), asked from here in our words.

Scratches in the light, edges rubbed bare, dirt that collects above the floor, traces of water, dust. All of it on materials that
exist already; each call only says how much, and how old.
"""

import sys
from pathlib import Path

KIT = Path(__file__).parent / "nvidia" / "rally" / "scene" / "kit"


def theirs():
    for p in (str(KIT / "fitout"), str(KIT)):
        if p not in sys.path:
            sys.path.insert(0, p)
    import wear

    return wear


def old(objects, years: float, care="working", floor=None, **much) -> None:
    """A thing that has stood and worked for years."""
    objects = [o for o in objects if o and o.type == "MESH" and len(o.data.materials)]
    if objects:
        theirs().age(objects, years=years, care=care, floor=floor, **much)


def raced(objects, hard: float, floor=0.0) -> None:
    """A racing car after some laps in the rain: grey water up to its belly, traces that the wind drew, stones on its nose."""
    objects = [o for o in objects if o and o.type == "MESH" and len(o.data.materials)]
    w = theirs()
    w.grime(objects, 0.30 * hard, seed=3, color=(0.050, 0.045, 0.038), floor=floor, height=0.24, reach=0.05)
    w.runs(objects, 0.22 * hard, seed=5, color=(0.055, 0.050, 0.042), length=0.22, width=0.008)
    w.scratches(objects, 0.06 * hard, seed=7, direction_deg=0.0, spread=0.35)
