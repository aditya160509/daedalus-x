"""Item 113: keep a hashed copy of each design as it was when it was tested."""

from __future__ import annotations

import json
from pathlib import Path

from daedalus import contracts as c
from daedalus.store import PROJECT_ID, EvidenceStore, ensure_project, sha256_of

KIND = "design_snapshot"


def take(root: Path, design: str, reason: str) -> str:
    """Store the design's geometry record, surfaces hashes and STEP; return the snapshot id."""
    directory = root / "designs" / design
    geometry = (directory / "geometry.json").read_bytes()
    step = directory / "source.step"
    with EvidenceStore(root) as store:
        ensure_project(store)
        files = {
            path.relative_to(directory).as_posix(): sha256_of(path.read_bytes())
            for path in sorted((directory / "cfd").glob("*.stl"))
        }
        if step.is_file():
            files["source.step"] = store.put_artifact(
                step.read_bytes(),
                kind="cad_step",
                source_entity_id=PROJECT_ID,
                provenance=c.Provenance.ESTIMATED,
                units=("mm",),
            ).content_sha256
        body = {
            "design": design,
            "reason": reason,
            "geometry": json.loads(geometry),
            "files": files,
        }
        return store.put_artifact(
            json.dumps(body, sort_keys=True).encode(),
            kind=KIND,
            source_entity_id=PROJECT_ID,
            provenance=c.Provenance.ESTIMATED,
        ).artifact_id


def listing(root: Path) -> list[dict[str, str]]:
    """Newest first."""
    with EvidenceStore(root) as store:
        out = []
        for art in store.records(c.Artifact):
            if art.kind == KIND:
                body = json.loads(store.read_artifact(art.artifact_id))
                out.append(
                    {
                        "id": art.artifact_id,
                        "design": str(body["design"]),
                        "reason": str(body["reason"]),
                        "when": art.created_at.strftime("%Y-%m-%d %H:%M"),
                        "hash": art.content_sha256.removeprefix("sha256:")[:12],
                    }
                )
    return out[::-1]
