"""3D-viewer VTK export endpoint against the solved reference run (skipped when absent)."""

import os
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
import pyvista as pv
from fastapi.testclient import TestClient

from daedalus.api import app

RUN = "orbit_baseline_20ms"
_HERE = Path(__file__).resolve()
# Worktrees keep run data in the main checkout, so look there too.
_CANDIDATES = [
    Path(os.environ.get("DAEDALUS_REF_DATA", _HERE.parents[1] / "data")) / "runs" / RUN,
    *(p / "data/runs" / RUN for p in _HERE.parents if (p / "data/runs" / RUN).exists()),
]
SOURCE = next((p for p in _CANDIDATES if (p / "daedalus_manifest.json").exists()), None)


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestClient]:
    if SOURCE is None:
        pytest.skip("reference run not available")
    root = tmp_path_factory.mktemp("data")
    run = root / "runs" / RUN
    run.mkdir(parents=True)
    for entry in SOURCE.iterdir():  # symlink the case so the cache lands in tmp, not real data
        if entry.name not in {"viz", "case.foam"}:
            (run / entry.name).symlink_to(entry)
    mp = pytest.MonkeyPatch()
    mp.setenv("DAEDALUS_DATA", str(root))
    yield TestClient(app)
    mp.undo()


@pytest.mark.parametrize(
    ("name", "kind", "array"),
    [
        ("surface.vtp", "PolyData", "Cp"),
        ("streamlines.vtp", "PolyData", "U_Uinf"),
        ("volume.vti", "ImageData", "Ux_Uinf"),
    ],
)
def test_vtk_layer(client: TestClient, name: str, kind: str, array: str) -> None:
    r = client.get(f"/v1/cfd/runs/{RUN}/vtk/{name}")
    assert r.status_code == 200, r.text
    tree = ET.fromstring(r.content)  # noqa: S314 - our own server output
    assert tree.get("type") == kind
    assert tree.get("compressor") == "vtkZLibDataCompressor"
    assert array in {a.get("Name") for a in tree.iter("DataArray")}
    assert len(r.content) < 20 * 1024 * 1024
    if kind == "ImageData":
        image = tree.find("ImageData")
        assert image is not None
        extent = [int(v) for v in image.get("WholeExtent", "").split()]
        assert max(extent[1::2]) == 63
    cached = Path(os.environ["DAEDALUS_DATA"]) / "runs" / RUN / "viz/vtk" / name
    assert cached.exists()
    assert client.get(f"/v1/cfd/runs/{RUN}/vtk/{name}").content == r.content


def test_vtk_layer_rejects_unknown(client: TestClient) -> None:
    assert client.get(f"/v1/cfd/runs/{RUN}/vtk/surface.vti").status_code == 404
    assert client.get(f"/v1/cfd/runs/{RUN}/vtk/mesh.vtp").status_code == 404


def test_velocity_texture_matches_its_metadata(client: TestClient) -> None:
    meta_response = client.get(f"/v1/cfd/runs/{RUN}/vtk/velocity.json")
    assert meta_response.status_code == 200, meta_response.text
    meta = meta_response.json()
    assert meta["format"] == "float16-le"
    assert meta["components"] == ["u_over_uinf", "v_over_uinf", "w_over_uinf", "valid"]
    dims = meta["dims"]
    assert len(dims) == 3 and max(dims) <= 300
    assert len(meta["origin_m"]) == 3 and len(meta["spacing_m"]) == 3
    assert meta["provenance"] == "simulated"
    assert 0.0 < meta["valid_fraction"] <= 1.0

    response = client.get(f"/v1/cfd/runs/{RUN}/vtk/velocity.bin")
    assert response.status_code == 200, response.text
    assert len(response.content) == meta["bytes"]
    texture = np.frombuffer(response.content, dtype="<f2")
    points = dims[0] * dims[1] * dims[2]
    assert texture.size == points * 5 and meta["cp_offset"] == points * 4
    texels = texture[: points * 4].reshape((*tuple(reversed(dims)), 4))
    cp = texture[points * 4 :].reshape(tuple(reversed(dims)))
    assert np.isfinite(cp).all()
    # Air far ahead of the car has lost no energy: total pressure Cp + (U/U∞)² is 1.
    ahead = cp[5, dims[1] // 2, 2] + (texels[5, dims[1] // 2, 2, :3] ** 2).sum()
    assert float(ahead) == pytest.approx(1.0, abs=0.1)
    assert np.isfinite(texels).all()
    valid = texels[..., 3]
    assert set(np.unique(valid)) <= {0.0, 1.0}
    assert 0.0 < float(valid.mean()) <= 1.0
    # The inlet column is upstream of the car (x = -0.06 m at 20 m/s).
    assert float(np.abs(texels[..., 0]).max()) > 0.5
    cached = Path(os.environ["DAEDALUS_DATA"]) / "runs" / RUN / "viz/vtk/velocity.bin"
    assert cached.read_bytes() == response.content


def test_cp_probe_mirrors_half_model_and_keeps_invalid_points() -> None:
    from daedalus.viz.vtkexport import probe_cp

    grid = pv.ImageData(dimensions=(2, 2, 2))
    grid.point_data["p"] = 2.0 * grid.points[:, 1]
    samples = probe_cp(grid, [0.5, -1.5, 0.5], [0.5, 1.5, 0.5], 2.0)
    assert samples[0] == (0.0, None)
    assert samples[-1] == (3.0, None)
    assert samples[50] == pytest.approx((1.5, 0.0))
    assert samples[25][1] == pytest.approx(samples[75][1])
