"""Cuts the crest, the name and the number into the car, as an engraver would: real slopes, not paint.

For each of them the smooth surface of the car is measured on a fine grid, and how deep the cut goes
there. `shoot.py` turns that into a patch of metal that takes the place of the uncut surface.

blender/bin/python apps/team/cinema/cuts.py <car.npz> <art folder> <cuts.npz>      (needs scipy, pillow)
"""

import sys
from pathlib import Path

import bpy  # noqa: F401  (first: it brings bmesh and mathutils)
import bmesh  # isort: skip
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates

STEP, COARSE, RIM, MIDDLE = 0.02, 0.25, 0.7, 53.9  # mm
# Name: centre (along the car, then up or across), width, slope, depth at most, seen from.
CUTS = {
    "crest": ((33.0, 29.5), 19.0, 1.1, 0.16, "side"),
    "mark": ((64.0, 35.0), 34.0, 1.0, 0.30, "side"),
    "number": ((56.0, 0.0), 26.2, 1.0, 0.36, "top"),
}


def number() -> np.ndarray:
    """26 in the shapes of the wordmark: strokes a quarter of the height, corners round outside."""
    k, half, bend, edge = 10, 12.5, 17.5, 30

    def pen(*corners) -> list[tuple[float, float]]:
        """The middle of the stroke, with every corner between the two ends rounded."""
        line = [corners[0]]
        for before, corner, after in zip(corners, corners[1:], corners[2:], strict=False):
            p, q, r = (np.array(v, float) for v in (before, corner, after))
            start = q + (p - q) / np.linalg.norm(p - q) * bend
            end = q + (r - q) / np.linalg.norm(r - q) * bend
            middle = start + end - q
            for u in np.linspace(0, np.pi / 2, 12):
                line.append(tuple(middle + (start - middle) * np.cos(u) + (end - middle) * np.sin(u)))
        return [*line, corners[-1]]

    two = pen((-20, 12.5), (91.5, 12.5), (91.5, 50), (12.5, 50), (12.5, 87.5), (124, 87.5))
    six = pen((124, 12.5), (12.5, 12.5), (12.5, 87.5), (91.5, 87.5), (91.5, 50), (0, 50))
    plate = np.zeros(((100 + 2 * edge) * k, (218 + 2 * edge) * k), bool)
    for line, x0 in ((two, 0), (six, 114)):
        dense = np.concatenate(
            [np.linspace(p, q, max(2, int(np.hypot(*np.subtract(p, q)) * 2))) for p, q in zip(line, line[1:], strict=False)]
        )
        pixels = np.ones((104 * k + 500, 104 * k + 500), bool)
        for x, y in np.round(dense * k).astype(int) + 200:
            pixels[y, x] = False
        near = distance_transform_edt(pixels)[200 : 200 + 100 * k, 200 : 200 + 104 * k] <= half * k
        plate[edge * k : (edge + 100) * k, (edge + x0) * k : (edge + x0 + 104) * k] = near
    return plate


def opened(points, normals, faces, saved) -> dict:
    """The body with a hole under each patch. The patch reaches 0.08 mm over the edge of its hole."""
    shape = bmesh.new()
    way = shape.verts.layers.float_vector.new("n")
    corners = []
    for p, n in zip(points.tolist(), normals.tolist(), strict=True):
        corner = shape.verts.new(p)
        corner[way] = n
        corners.append(corner)
    for a, b, c in faces.tolist():
        if len({a, b, c}) == 3:
            shape.faces.new((corners[a], corners[b], corners[c]))
    shape.normal_update()
    for name, (*_, seen) in CUTS.items():
        a, b = saved[f"{name}/a"], saved[f"{name}/b"]
        low = (a[4] + MIDDLE, b[4])
        high = (a[-5] + MIDDLE, b[-5])
        up = 2 if seen == "side" else 1

        def here(face, slack, low=low, high=high, up=up, seen=seen):
            p, n = face.calc_center_median(), face.normal
            if not (n.y < -0.2 and p.y < 0 if seen == "side" else n.z > 0.5 and p.z > 30):
                return False
            if slack:  # any corner side of it may reach in
                x, z = [v.co.x for v in face.verts], [v.co[up] for v in face.verts]
                return max(x) > low[0] and min(x) < high[0] and max(z) > low[1] and min(z) < high[1]
            return low[0] < p.x < high[0] and low[1] < p[up] < high[1]

        for axis, level in ((0, low[0]), (0, high[0]), (up, low[1]), (up, high[1])):
            near = [q for q in shape.faces if here(q, True)]
            geometry = near + list({e for q in near for e in q.edges}) + list({v for q in near for v in q.verts})
            place, plane = [0.0] * 3, [0.0] * 3
            place[axis], plane[axis] = float(level), 1.0
            bmesh.ops.bisect_plane(shape, geom=geometry, plane_co=place, plane_no=plane)
        shape.normal_update()
        gone = [q for q in shape.faces if here(q, False)]
        bmesh.ops.delete(shape, geom=gone, context="FACES")
        print(name, len(gone), "faces taken out")
    bmesh.ops.triangulate(shape, faces=shape.faces)
    bmesh.ops.delete(shape, geom=[v for v in shape.verts if not v.link_faces], context="VERTS")
    shape.verts.index_update()
    n = np.array([v[way][:] for v in shape.verts], np.float32)
    return {
        "body/p": np.array([v.co[:] for v in shape.verts], np.float32),
        "body/n": n / np.linalg.norm(n, axis=1, keepdims=True),
        "body/t": np.array([[v.index for v in q.verts] for q in shape.faces], np.int32),
    }


def main(car: str, art: Path, out: Path) -> None:
    data = np.load(car)
    points, faces, exact = data["body/p"], data["body/t"], data["body/n"]
    tree = BVHTree.FromPolygons([Vector(p) for p in points.tolist()], faces.tolist())
    saved = {}
    for name, (centre, wide, slope, deep, seen) in CUTS.items():
        if name == "number":
            drawing, dot = number(), wide / 2180  # 218 units of ten dots; its rim is empty
        else:
            drawing = np.asarray(Image.open(art / f"{name}.png")).astype(float)
            drawing = drawing > drawing.max() / 2
            dot = wide / drawing.shape[1]
        high = drawing.shape[0] * dot
        broad = drawing.shape[1] * dot
        inside = distance_transform_edt(drawing) * dot
        a = np.arange(-broad / 2 - RIM, broad / 2 + RIM, STEP) + centre[0]
        b = np.arange(-high / 2 - RIM, high / 2 + RIM, STEP) + centre[1]
        aa = np.arange(a[0] - 1, a[-1] + 1.3, COARSE)
        bb = np.arange(b[0] - 1, b[-1] + 1.3, COARSE)
        far, facing = np.full((len(bb), len(aa)), np.nan), np.zeros((len(bb), len(aa)))
        lean = np.zeros((2, len(bb), len(aa)))  # how the CAD's own surface slopes, both ways
        for j, v in enumerate(bb):
            for i, u in enumerate(aa):
                if seen == "side":
                    hit, normal, face, _ = tree.ray_cast(Vector((u + MIDDLE, -80, v)), Vector((0, 1, 0)))
                    k, n = 1, 1
                else:
                    hit, normal, face, _ = tree.ray_cast(Vector((u + MIDDLE, v, 90)), Vector((0, 0, -1)))
                    k, n = 2, 2
                if hit:
                    far[j, i], facing[j, i] = hit[k], abs(normal[n])
                    three = faces[face]
                    share = poly_3d_calc([Vector(points[q].tolist()) for q in three], hit)
                    true = np.array(share) @ exact[three]
                    lean[:, j, i] = true[0] / max(0.2, abs(true[n])), true[3 - k] / max(0.2, abs(true[n]))
        good = np.isfinite(far) & (facing > 0.32)
        nearest = distance_transform_edt(~np.isfinite(far), return_distances=False, return_indices=True)
        # The CAD's triangles are flat; the real surface is not. A little smoothing takes the facets away.
        smooth = gaussian_filter(far[tuple(nearest)], 1.2)
        rows, columns = np.meshgrid((b - bb[0]) / COARSE, (a - aa[0]) / COARSE, indexing="ij")
        surface = map_coordinates(smooth, (rows, columns), order=3)
        slopes = [map_coordinates(gaussian_filter(v[tuple(nearest)], 0.8), (rows, columns), order=3) for v in lean]
        solid = map_coordinates(gaussian_filter(good.astype(float), 1.0), (rows, columns), order=1) > 0.93
        up = (centre[1] + high / 2 - b) / dot
        along = (a - centre[0] + broad / 2) / dot
        rows, columns = np.meshgrid(up, along, indexing="ij")
        edge = map_coordinates(inside, (rows, columns), order=1, mode="constant")
        depth = gaussian_filter(np.minimum(edge * slope, deep), {"crest": 0.8}.get(name, 1.5))
        saved |= {
            f"{name}/a": a.astype(np.float32),
            f"{name}/b": b.astype(np.float32),
            f"{name}/surface": surface.astype(np.float32),
            f"{name}/lean_a": slopes[0].astype(np.float16),
            f"{name}/lean_b": slopes[1].astype(np.float16),
            f"{name}/depth": np.round(depth * 1e5).astype(np.uint16),
            f"{name}/solid": solid,
        }
        print(name, surface.shape, f"deepest {depth.max():.3f} mm, {solid.mean():.0%} of it on the surface")
    saved |= opened(points, data["body/n"], faces, saved)
    np.savez_compressed(out, **saved)


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
