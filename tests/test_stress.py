from pathlib import Path

import numpy as np

from daedalus import stress


def test_deck_and_results(tmp_path: Path) -> None:
    points = np.arange(24, dtype=float).reshape(8, 3)
    bricks = np.arange(8).reshape(1, 8)
    case = stress.LoadCase("push", (4.0, 0.0, 0.0), np.array([0, 1]))
    stress.write_case(tmp_path / "a.inp", points, bricks, np.array([2]), [case])
    deck = (tmp_path / "a.inp").read_text()
    assert "*ELEMENT, TYPE=C3D8I" in deck
    assert "1, 1, 2\n2, 1, 2" in deck

    (tmp_path / "a.dat").write_text(
        "\n displacements (vx,vy,vz) for set NALL and time 1.0\n\n 1 3.0 4.0 0.0\n"
        "\n stresses (elem, integ.pnt.,sxx,syy,szz,sxy,sxz,syz) for set EALL and time 1.0\n\n"
        " 1 1 2.0 0.0 0.0 0.0 0.0 0.0\n"
        "\n internal energy (elem, E ) for set EALL\n\n 1 1 E\n"
    )
    result = stress.read_dat(tmp_path / "a.dat")[0]
    assert result["max_move_mm"] == 5
    assert result["stress_max_mpa"] == 2


def test_supports_fall_back_to_the_underside() -> None:
    points = np.array([[10.0, 0, 20], [10, 0, 30], [50, 0, 14]])
    assert stress.supports(points, [(10, 14), (50, 14)]).tolist() == [0, 2]


def test_voxel_mesh_keeps_the_volume(tmp_path: Path) -> None:
    import trimesh

    trimesh.creation.box((0.01, 0.006, 0.004)).export(tmp_path / "box.stl")
    points, bricks = stress.voxel_mesh(tmp_path / "box.stl", 1.0)
    assert len(bricks) == 10 * 6 * 4
    assert len(points) == 11 * 7 * 5
