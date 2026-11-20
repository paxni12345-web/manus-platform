"""Public package exports for the notify_user non-blocking progress tool.

Callers: ToolCatalog auto-discovery, agent_core toolset builder, and unit tests.
Constraints: Rate-limits and coalesces rapid notifications (1 per minute).
"""

from __future__ import annotations

from packages.tools.notify_user.schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    NotifyUserArgs,
    build_tool_spec,
)
from packages.tools.notify_user.tool import (
    NOTIFY_RATE_LIMIT_SECONDS,
    TOOL,
    NotificationSinkPort,
    NotifyUserTool,
    build_tool,
)

__all__ = [
    "NOTIFY_RATE_LIMIT_SECONDS",
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "NotificationSinkPort",
    "NotifyUserArgs",
    "NotifyUserTool",
    "build_tool",
    "build_tool_spec",
]
