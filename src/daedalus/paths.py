"""Where stored data lives: one data root and one item-id rule for the whole system."""

from __future__ import annotations

import os
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")
# New items get a readable, collision-free id; old rows may predate the rule.
NEW_ITEM_ID = re.compile(r"^[a-z0-9_]{3,64}$")


def data_root() -> Path:
    """The data directory, overridable with DAEDALUS_DATA (tests and deployments)."""
    return Path(os.environ.get("DAEDALUS_DATA", REPO_ROOT / "data"))


def item_dir(kind: str, item_id: str) -> Path:
    """The directory of one stored item; never escapes its kind folder."""
    if not SEGMENT.fullmatch(item_id):
        raise ValueError(f"invalid {kind} id")
    base = (data_root() / kind).resolve()
    path = (base / item_id).resolve()
    if path.parent != base:
        raise ValueError(f"{kind} id {item_id!r} must not contain a path")
    return path
