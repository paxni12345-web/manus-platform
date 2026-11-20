"""Public package exports for the finish task completion and deliverable tool.

Callers: ToolCatalog auto-discovery, agent_core toolset builder, and unit tests.
Constraints: Validates deliverables exist, checks pending todos, emits task_done.
"""

from __future__ import annotations

from packages.tools.finish.schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    DeliverableSpec,
    FinishArgs,
    build_tool_spec,
)
from packages.tools.finish.tool import TOOL, FinishTool, build_tool

__all__ = [
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "DeliverableSpec",
    "FinishArgs",
    "FinishTool",
    "build_tool",
    "build_tool_spec",
]
