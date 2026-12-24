import numpy as np
import trimesh

from daedalus.lab.cad_analysis import unreachable, wall_thickness


def test_wall_of_a_hollow_box_and_a_sealed_cavity() -> None:
    outer = trimesh.creation.box((20, 20, 20))
    inner = trimesh.creation.box((16, 16, 16))
    inner.invert()
    mesh = trimesh.util.concatenate([outer, inner])
    points, faces = trimesh.sample.sample_surface(mesh, 400, seed=0)
    points, faces = np.asarray(points), np.asarray(faces)
    thickness = wall_thickness(mesh, points, faces)
    assert np.isclose(np.percentile(thickness[np.isfinite(thickness)], 50), 2.0, atol=0.01)
    hidden = unreachable(mesh, points, faces, ("left", "right", "top", "bottom"))
    # Every point of the cavity is unreachable; the flat outer faces mostly are not.
    assert hidden[np.abs(points).max(axis=1) < 9].all()
