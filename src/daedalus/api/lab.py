"""Team tools over HTTP: list them, run one, and keep the last inputs the team saved."""

from __future__ import annotations

import json
import os
from dataclasses import asdict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from daedalus.lab import TOOLS, core
from daedalus.paths import data_root

router = APIRouter(prefix="/v1/lab", tags=["lab"])


class LabRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inputs: dict[str, float | str] = Field(default_factory=dict)
    save: bool = False


def _tool(tool_id: str) -> core.Tool:
    if tool_id not in TOOLS:
        raise HTTPException(404, f"no tool {tool_id!r}")
    return TOOLS[tool_id]


@router.get("")
def list_tools() -> list[dict[str, object]]:
    return [
        {
            "id": t.id,
            "group": t.group,
            "title": t.title,
            "about": t.about,
            "fields": [asdict(f) for f in t.fields],
        }
        for t in TOOLS.values()
    ]


@router.get("/{tool_id}/saved")
def saved_inputs(tool_id: str) -> dict[str, float | str]:
    path = data_root() / "lab" / f"{_tool(tool_id).id}.json"
    if not path.is_file():
        return {}
    # Inputs saved by an older version may name fields that are gone.
    names = {f.name for f in TOOLS[tool_id].fields}
    return {k: v for k, v in json.loads(path.read_text()).items() if k in names}


@router.post("/{tool_id}")
def run_tool(tool_id: str, request: LabRequest) -> core.Report:
    tool = _tool(tool_id)
    try:
        result = tool.run(core.parse(tool, request.inputs))
    except (ValueError, KeyError) as exc:
        raise HTTPException(422, str(exc)) from exc
    if request.save and not os.environ.get("DAEDALUS_READ_ONLY"):
        path = data_root() / "lab" / f"{tool.id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".tmp")
        partial.write_text(json.dumps(request.inputs))
        partial.replace(path)
        if tool.on_save:
            tool.on_save(core.parse(tool, request.inputs))
    return result
