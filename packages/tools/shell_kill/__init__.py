"""Public exports for the shell_kill tool package.

Callers: Tool catalog discovery, registry wiring, and tool unit tests.
Constraints: Re-exports schema metadata, tool class, and singleton instance only.
"""

from packages.tools.shell_kill.schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    ShellKillArgs,
)
from packages.tools.shell_kill.tool import TOOL, ShellKillTool, build_tool

__all__ = [
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "ShellKillArgs",
    "ShellKillTool",
    "build_tool",
]
