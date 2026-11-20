"""Public package exports for the spawn_subagent delegation tool.

Callers: ToolCatalog auto-discovery, agent_core toolset builder, and unit tests.
Constraints: Uses contracts SubagentPort only; never imports agent_core (ADR-002).
"""

from __future__ import annotations

from packages.tools.spawn_subagent.schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    SpawnSubagentArgs,
    build_tool_spec,
)
from packages.tools.spawn_subagent.tool import (
    MAX_CONCURRENT_SUBAGENTS,
    MAX_SUBAGENT_DEPTH,
    MAX_SUBAGENT_SUMMARY_CHARS,
    TOOL,
    SpawnSubagentTool,
    build_tool,
)

__all__ = [
    "MAX_CONCURRENT_SUBAGENTS",
    "MAX_SUBAGENT_DEPTH",
    "MAX_SUBAGENT_SUMMARY_CHARS",
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "SpawnSubagentArgs",
    "SpawnSubagentTool",
    "build_tool",
    "build_tool_spec",
]
