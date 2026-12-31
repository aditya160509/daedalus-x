"""The film's own car, straight from the CAD: fine triangles with the true direction of the surface.

uv run python apps/team/cinema/mesh.py <source.step> <out.npz>

A mesh usually guesses its normals from its triangles, and polished metal shows every wrong guess.
Here each point asks the exact surface it lies on. Units and axes stay those of the CAD: millimetres,
x towards the tail, y to the left, z up.
"""

import re
import sys

import numpy as np
import trimesh
from build123d import import_step
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopAbs import TopAbs_REVERSED
from OCP.TopLoc import TopLoc_Location

from daedalus.geometry import _tessellate

NAMES = (
    ("bearing", "bearing"),
    ("wheel", "wheel"),
    ("carrier", "tube"),
    ("axle", "axle"),
    ("tether", "tether"),
    ("tungsten", "ballast"),
    ("halo", "halo"),
    ("rear_wing", "rearwing"),
    ("nose", "nose"),
    ("body", "body"),
)
# How far a triangle may stray from the true surface, and how much it may turn: mm and radians.
STRAY = {"body": 0.01, "nose": 0.01, "rearwing": 0.01, "halo": 0.015, "wheel": 0.01}


Surface = tuple[np.ndarray, np.ndarray, np.ndarray]


def short(label: str, taken: dict) -> str | None:
    label = label.lower()
    if "helmet" in label:
        return None
    kind = next(name for key, name in NAMES if key in label)
    end = re.search(r"front|rear", label) if kind in ("wheel", "tube", "axle", "tether") else None
    side = re.search(r"left|right", label) if kind == "wheel" else None
    name = "_".join([kind, *(m.group() for m in (end, side) if m)])
    return f"{name}_{sum(t.startswith(name) for t in taken) + 1}" if name == "bearing" else name


def triangles(solid, stray: float) -> Surface | None:
    BRepMesh_IncrementalMesh(solid.wrapped, stray, False, 0.12, True)
    points, normals, faces, start = [], [], [], 0
    for face in solid.faces():
        place = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face.wrapped, place)
        if mesh is None:
            return None
        move, back = place.Transformation(), face.wrapped.Orientation() == TopAbs_REVERSED
        asked = BRepLProp_SLProps(BRepAdaptor_Surface(face.wrapped), 1, 1e-9)
        p = np.empty((mesh.NbNodes(), 3))
        n = np.zeros_like(p)
        for i in range(len(p)):
            q = mesh.Node(i + 1).Transformed(move)
            p[i] = q.X(), q.Y(), q.Z()
            uv = mesh.UVNode(i + 1)
            asked.SetParameters(uv.X(), uv.Y())
            if asked.IsNormalDefined():
                d = asked.Normal()
                n[i] = d.X(), d.Y(), d.Z()
        t = np.array([mesh.Triangle(i + 1).Get() for i in range(mesh.NbTriangles())]) - 1
        if back:
            n, t = -n, t[:, ::-1]
        # At a pole or a seam there is no exact answer; the triangles around it are close enough.
        flat = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
        lost = np.linalg.norm(n, axis=1) < 0.5
        if lost.any():
            guess = np.zeros_like(p)
            for k in range(3):
                np.add.at(guess, t[:, k], flat)
            n[lost] = guess[lost]
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        keep = np.linalg.norm(flat, axis=1) > 1e-10
        points.append(p)
        normals.append(n)
        faces.append(t[keep] + start)
        start += len(p)
    return np.vstack(points), np.vstack(normals), np.vstack(faces)


def sturdy(solid) -> Surface:
    """For a part whose CAD holds a face that cannot be meshed on its own: normals from the triangles."""
    mesh = trimesh.graph.smooth_shade(_tessellate(solid, 0.01, 0.12), angle=0.5)
    return mesh.vertices, mesh.vertex_normals, mesh.faces


def main(source: str, out: str) -> None:
    parts: dict[str, np.ndarray] = {}
    for part in import_step(source).leaves:
        name = short(part.label, {k.split("/")[0]: 0 for k in parts})
        if name is None:
            continue
        stray = STRAY.get(name.split("_")[0], 0.01)
        p, n, t = triangles(part, stray) or sturdy(part)
        flat = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
        flat /= np.linalg.norm(flat, axis=1, keepdims=True)
        agree = np.einsum("ij,ij->i", flat, n[t].mean(axis=1))
        print(
            f"{name:18} {len(t):8} triangles, {(agree < 0.5).mean():.4%} turned the wrong way",
            flush=True,
        )
        parts |= {
            f"{name}/p": p.astype("f4"),
            f"{name}/n": n.astype("f4"),
            f"{name}/t": t.astype("i4"),
        }
    np.savez_compressed(out, **parts)


main(*sys.argv[1:])
