"""Team tools: every one takes typed inputs and returns the same report shape."""

from __future__ import annotations

from daedalus.lab import design, measure, race
from daedalus.lab.core import Tool

TOOLS: dict[str, Tool] = {tool.id: tool for tool in (*race.TOOLS, *measure.TOOLS, *design.TOOLS)}
