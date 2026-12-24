from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from daedalus.api import app


def test_tools_run_and_saved_inputs_come_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DAEDALUS_DATA", str(tmp_path))
    client = TestClient(app)
    assert any(t["id"] == "faster" for t in client.get("/v1/lab").json())
    body = {"inputs": {"gain_ms": 30}, "save": True}
    assert client.post("/v1/lab/faster", json=body).json()["empty"] is None
    assert client.get("/v1/lab/faster/saved").json() == {"gain_ms": 30}
    assert client.post("/v1/lab/faster", json={"inputs": {"gain_ms": -1}}).status_code == 422
    assert client.post("/v1/lab/nothing", json={}).status_code == 404
