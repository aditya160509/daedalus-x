import pytest
from fastapi.testclient import TestClient

from daedalus.api import app
from daedalus.api.guard import writes


def test_read_only_refuses_writes_and_keeps_calculations(monkeypatch: pytest.MonkeyPatch) -> None:
    assert not writes("POST", "/api/v1/race/simulate")
    assert not writes("POST", "/api/v1/f1/compare")
    assert not writes("POST", "/v1/blackbox/separate")
    assert writes("POST", "/v1/jobs")
    assert writes("POST", "/v1/analysis/paired")
    monkeypatch.setenv("DAEDALUS_READ_ONLY", "1")
    client = TestClient(app)
    assert client.post("/v1/predictions/seal", json={}).status_code == 403
    assert client.get("/v1/health").status_code == 200


def test_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DAEDALUS_PASSWORD", "test-only")
    client = TestClient(app)
    assert client.get("/v1/health").status_code == 401
    assert client.get("/v1/health", auth=("team", "wrong")).status_code == 401
    assert client.get("/v1/health", auth=("team", "test-only")).status_code == 200
