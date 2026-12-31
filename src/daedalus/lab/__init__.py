"""Team tools: every one takes typed inputs and returns the same report shape."""

from __future__ import annotations

from daedalus.lab import design, judges, measure, race
from daedalus.lab.core import Tool

MODULES = (race, measure, design, judges)
TOOLS: dict[str, Tool] = {tool.id: tool for module in MODULES for tool in module.TOOLS}
