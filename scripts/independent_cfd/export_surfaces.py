"""Export CFD surfaces (body / wheelsF / wheelsR) from a Garuda assembly STEP.

Run with the FreeCAD python:  fcpy export_surfaces.py <assembly.step> <case_name>
Each case folder gets constant/triSurface/{body,wheelsF,wheelsR}.stl (metres) and geom.json.
Wheels sit 0.4 mm into the track, as in the 21 Dec independent runs.
"""
import json
import os

import FreeCAD as App
import Mesh
import MeshPart
import Part

UP = os.environ.get("GARUDA_STEP_DIR", "cad/")
OUT = os.environ.get("GARUDA_OUT", ".")
V2 = UP + "Garuda_NF26_v2_assembly.step"
V2B = UP + "Garuda_NF26_v2B_sidepods_assembly.step"
ANSHUL = UP + "Anshul_car_draft_2.step"

# v2 / v2B solid index map (checked against bounding boxes)
V2_BODY = [0, 1, 2, 3, 4, 5, 6, 7, 8]       # body, nose module, rear wing, halo, helmet, 2 tether guides, 2 axle carriers
V2_WF, V2_WR = [11, 12], [13, 14]
V2_INTERNAL = [9, 10, 15] + list(range(16, 24))  # axles, tungsten, bearings (hidden inside)
A_BODY, A_WF, A_WR = [0, 5, 6], [1, 3], [2, 4]


def narrow_rear(solids, inner_y=17.0):
    """Cut the inner slab of both rear wheels so the inner faces sit at +/-inner_y.

    Moves the two inner rear bearings outward by the same amount and lengthens the rear
    axle carrier tube to meet the wheels, so the assembly stays connected.
    """
    s = [x.copy() for x in solids]
    old = 15.15
    d = inner_y - old
    for i, sign in ((13, 1), (14, -1)):
        y0 = old if sign > 0 else -inner_y
        box = Part.makeBox(40, d, 40, App.Vector(100, y0, -5))
        s[i] = s[i].cut(box).Solids[0]
    s[20].translate(App.Vector(0, d, 0))
    s[23].translate(App.Vector(0, -d, 0))
    tube = s[8]
    r_out, r_in = 2.5, 1.53
    for sign in (1, -1):
        y0 = old if sign > 0 else -inner_y
        ext = Part.makeCylinder(r_out, d, App.Vector(121, y0, 14.15), App.Vector(0, 1, 0)).cut(
            Part.makeCylinder(r_in, d, App.Vector(121, y0, 14.15), App.Vector(0, 1, 0)))
        tube = tube.fuse(ext)
    s[8] = tube.removeSplitter().Solids[0] if len(tube.removeSplitter().Solids) == 1 else tube
    return s


def write_case(name, solids, body, wf, wr):
    case = f"{OUT}/cases/{name}"
    os.makedirs(f"{case}/constant/triSurface", exist_ok=True)
    groups = {"body": body, "wheelsF": wf, "wheelsR": wr}
    zmin = min(solids[i].BoundBox.ZMin for i in wf + wr)
    info = {}
    for g, idx in groups.items():
        shapes = [solids[i] for i in idx]
        shp = shapes[0].multiFuse(shapes[1:]).removeSplitter() if len(shapes) > 1 else shapes[0]
        if g == "body":
            # the body must not reach into the wheels' patch: remove any overlap with the wheels
            for i in wf + wr:
                shp = shp.cut(solids[i])
        shp = shp.copy()
        shp.translate(App.Vector(0, 0, -zmin - 0.4))
        shp.scale(0.001)
        m = MeshPart.meshFromShape(Shape=shp, LinearDeflection=0.00004, AngularDeflection=0.2)
        m.write(f"{case}/constant/triSurface/{g}.stl")
        b = shp.BoundBox
        info[g] = [b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax]
    # frontal area from a projection of every exposed part onto the y-z plane (raster, 0.1 mm)
    allshape = Part.makeCompound([solids[i] for i in body + wf + wr])
    json.dump(info, open(f"{case}/geom.json", "w"), indent=1)
    print(name, json.dumps(info))


def frontal_area(shape, step=0.25):
    """Projected area on the y-z plane (mm^2 -> m^2), by casting x-direction rays on a grid."""
    m = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.05, AngularDeflection=0.3)
    import numpy as np
    pts = np.array([[p.y, p.z] for p in m.Points])
    tris = np.array([f.PointIndices for f in m.Facets])
    b = shape.BoundBox
    ys = np.arange(b.YMin, b.YMax, step) + step / 2
    zs = np.arange(b.ZMin, b.ZMax, step) + step / 2
    grid = np.zeros((len(ys), len(zs)), bool)
    for t in tris:
        a, bb, c = pts[t]
        y0, y1 = min(a[0], bb[0], c[0]), max(a[0], bb[0], c[0])
        z0, z1 = min(a[1], bb[1], c[1]), max(a[1], bb[1], c[1])
        iy = np.where((ys >= y0) & (ys <= y1))[0]
        iz = np.where((zs >= z0) & (zs <= z1))[0]
        if len(iy) == 0 or len(iz) == 0:
            continue
        Y, Z = np.meshgrid(ys[iy], zs[iz], indexing="ij")
        d = (bb[1] - c[1]) * (a[0] - c[0]) + (c[0] - bb[0]) * (a[1] - c[1])
        if abs(d) < 1e-12:
            continue
        l1 = ((bb[1] - c[1]) * (Y - c[0]) + (c[0] - bb[0]) * (Z - c[1])) / d
        l2 = ((c[1] - a[1]) * (Y - c[0]) + (a[0] - c[0]) * (Z - c[1])) / d
        inside = (l1 >= -1e-9) & (l2 >= -1e-9) & (1 - l1 - l2 >= -1e-9)
        sub = grid[np.ix_(iy, iz)]
        grid[np.ix_(iy, iz)] = sub | inside
    return float(grid.sum() * step * step * 1e-6)


def export_step(path, solids):
    Part.makeCompound(solids).exportStep(path)


if __name__ == "__main__":
    # fcpy export_surfaces.py <assembly.step> <case_name>   (Garuda v2-family part order)
    import sys
    solids = Part.read(sys.argv[1]).Solids
    write_case(sys.argv[2], solids, V2_BODY, V2_WF, V2_WR)
