"""Points map (item 173): the metadata and binary written by `daedalus.pointsmap.export`."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from daedalus import pointsmap
from daedalus.api._shared import safe_dir

router = APIRouter(prefix="/v1/pointsmap", tags=["pointsmap"])


@router.get("/{design}")
def metadata(design: str) -> dict[str, Any]:
    path = safe_dir("designs", design) / "pointsmap" / "map.json"
    if not path.is_file():
        raise HTTPException(
            404, f"{design} has no points map: run the adjoint workflow and unpack points-map"
        )
    meta: dict[str, Any] = json.loads(path.read_text())
    if meta.get("version") != pointsmap.VERSION:
        raise HTTPException(409, f"{design} has a points map in an old format: run it again")
    return meta


@router.get("/{design}/bin")
def binary(design: str) -> FileResponse:
    path = safe_dir("designs", design) / "pointsmap" / "map.bin"
    if not path.is_file():
        raise HTTPException(404, f"{design} has no points map")
    return FileResponse(path, media_type="application/octet-stream")
