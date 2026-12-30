"""Garuda v3 candidates, built from v2 (all parts stay separate bodies).

v3a: v2 with wheels at the World Finals minimum contact widths
     front 12.0 mm (was 13.9), rear 15.0 mm (was 17.9). Inner faces move inward->outward,
     outer faces unchanged, so total width is unchanged and both inner gaps grow
     (front 42.1 mm >= 38, rear 36.1 mm >= 34). Inner bearings and axle carriers follow.
v3b: v3a + a thin front-wheel deflector in front of each front wheel, joined to the front
     wing (inspired by Hydron AUS and Sonic Boom GER: turn the air away from the rotating
     wheel face). It stays 6 mm ahead of the wheel (T7.9.1 needs 5 mm) and below 20 mm from
     the track (T7.11 front-view limit), and at least 2 mm above the track.
Usage: fcpy build_v3.py v3a v3b
"""
import os
import sys
import FreeCAD as App
import Part

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import export_surfaces as ec

R_OUT, R_IN = 2.5, 1.53


def narrow(solids, wheels, bearings_in, carrier, axle_x, old_inner, new_inner):
    s = solids
    d = new_inner - old_inner
    for i in wheels:
        bb = s[i].BoundBox
        sign = 1 if bb.YMin > 0 else -1
        y0 = old_inner if sign > 0 else -new_inner
        box = Part.makeBox(40, d, 40, App.Vector(axle_x - 20, y0, -5))
        s[i] = s[i].cut(box).Solids[0]
    for i in bearings_in:
        sign = 1 if s[i].BoundBox.YMin > 0 else -1
        s[i].translate(App.Vector(0, sign * d, 0))
    tube = s[carrier]
    for sign in (1, -1):
        y0 = old_inner if sign > 0 else -new_inner
        ext = Part.makeCylinder(R_OUT, d, App.Vector(axle_x, y0, 14.15), App.Vector(0, 1, 0)).cut(
            Part.makeCylinder(R_IN, d, App.Vector(axle_x, y0, 14.15), App.Vector(0, 1, 0)))
        tube = tube.fuse(ext)
    tube = tube.removeSplitter()
    s[carrier] = tube.Solids[0] if len(tube.Solids) == 1 else tube
    return s


def v3a(src):
    s = [x.copy() for x in Part.read(src).Solids]
    s = narrow(s, [11, 12], [16, 19], 7, 0.0, 19.15, 21.05)      # front 12.0 mm
    s = narrow(s, [13, 14], [20, 23], 8, 121.0, 15.15, 18.05)    # rear 15.0 mm
    return s


def deflector(sign, y_in=21.05, y_out=33.6, x_front=-46.0, x_back=-20.15, z0=2.0, z1=19.8, t=1.2):
    """A vertical plate in plan view running from inboard-front to outboard-rear."""
    p = [App.Vector(x_front, sign * y_in, z0), App.Vector(x_back, sign * y_out, z0)]
    dx, dy = p[1].x - p[0].x, p[1].y - p[0].y
    L = (dx * dx + dy * dy) ** 0.5
    nx, ny = sign * dy / L * t, -sign * dx / L * t     # thickness toward the inboard, rear side
    pts = [p[0], p[1], App.Vector(p[1].x + nx, p[1].y + ny, z0), App.Vector(p[0].x + nx, p[0].y + ny, z0), p[0]]
    face = Part.Face(Part.makePolygon(pts))
    return face.extrude(App.Vector(0, 0, z1 - z0))


def v3b(src):
    s = v3a(src)
    nose = s[1]
    for sign in (1, -1):
        nose = nose.fuse(deflector(sign))
    nose = nose.removeSplitter()
    s[1] = nose.Solids[0] if len(nose.Solids) == 1 else nose
    return s


if __name__ == "__main__":
    out = {}
    for name in sys.argv[1:]:
        s = {"v3a": v3a, "v3b": v3b}[name](ec.V2)
        for i in (1, 7, 8, 11, 13):
            b = s[i].BoundBox
            print(name, i, "valid", s[i].isValid(), "vol %.1f" % s[i].Volume,
                  "y[%.2f,%.2f] x[%.2f,%.2f] z[%.2f,%.2f]" % (b.YMin, b.YMax, b.XMin, b.XMax, b.ZMin, b.ZMax), flush=True)
        Part.makeCompound(s).exportStep(f"step/Garuda_NF26_{name}_assembly.step")
        ec.write_case(name, s, ec.V2_BODY, ec.V2_WF, ec.V2_WR)
