"""Public package exports for the ask_user human-in-the-loop pause tool.

Callers: ToolCatalog auto-discovery, agent_core toolset builder, and unit tests.
Constraints: Emits EventType.ask_user and returns PauseSignal via contracts.
"""

from __future__ import annotations

from packages.tools.ask_user.schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    AskUserArgs,
    build_tool_spec,
)
from packages.tools.ask_user.tool import (
    ASK_USER_MAX_WAIT_SECONDS,
    TOOL,
    AskUserTool,
    build_tool,
)

__all__ = [
    "ASK_USER_MAX_WAIT_SECONDS",
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "AskUserArgs",
    "AskUserTool",
    "build_tool",
    "build_tool_spec",
]
