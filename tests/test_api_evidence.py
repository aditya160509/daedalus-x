"""ATLAS evidence API (T12): timeline order, filters and hash verification."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from daedalus import contracts as c
from daedalus.api import app
from daedalus.store import EvidenceStore


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("DAEDALUS_DATA", str(tmp_path))
    store = EvidenceStore(tmp_path)
    store.add(c.Project(team="Veloira", competition_class="reference"))
    store.add(c.Project(team="Second", competition_class="reference"))
    store.close()
    with TestClient(app) as tc:
        yield tc


def test_timeline_newest_first_and_search(client: TestClient) -> None:
    rows = client.get("/v1/evidence/records").json()
    assert [r["body"]["team"] for r in rows] == ["Second", "Veloira"]
    assert all(r["verified"] for r in rows)
    assert len(client.get("/v1/evidence/records", params={"q": "Veloira"}).json()) == 1
    assert client.get("/v1/evidence/records", params={"kind": "Design"}).json() == []


def test_verify_ok(client: TestClient) -> None:
    assert client.get("/v1/evidence/verify").json() == {"ok": True, "broken": []}


def test_single_artifact_verification_detects_changes_and_missing_file(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = EvidenceStore(tmp_path)
    project = next(store.records(c.Project))
    art = store.put_artifact(
        b"source evidence",
        kind="test_source",
        source_entity_id=project.project_id,
        provenance=c.Provenance.SYNTHETIC,
    )
    store.close()
    # The integrity check must not call read_bytes, so large files are never held in memory.
    monkeypatch.setattr(Path, "read_bytes", lambda _self: pytest.fail("verification must stream"))
    assert client.get("/v1/evidence/verify").json()["broken"] == []
    path = tmp_path / "artifacts" / art.content_sha256[7:9] / art.content_sha256[7:]
    path.chmod(0o644)
    path.write_text("tampered")
    assert client.get("/v1/evidence/verify").json()["broken"] == [art.artifact_id]
    path.unlink()
    assert client.get("/v1/evidence/verify").json()["broken"] == [art.artifact_id]


def test_decision_requires_existing_candidates_and_sources(client: TestClient) -> None:
    rows = client.get("/v1/evidence/records").json()
    candidate_ids = [r["id"] for r in rows]
    body = {
        "candidate_ids": candidate_ids,
        "accepted_id": candidate_ids[0],
        "supporting_ids": ["missing"],
        "rationale": "Recorded engineering comparison",
        "reviewer": "Team reviewer",
    }
    assert client.post("/v1/evidence/decisions", json=body).status_code == 422
    body["supporting_ids"] = [candidate_ids[1]]
    saved = client.post("/v1/evidence/decisions", json=body)
    assert saved.status_code == 201
    assert client.get("/v1/evidence/decisions").json()[0] == saved.json()
