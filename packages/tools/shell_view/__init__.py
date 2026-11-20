"""Public exports for the shell_view tool package.

Callers: Tool catalog discovery, registry wiring, and tool unit tests.
Constraints: Re-exports schema metadata, tool class, and singleton instance only.
"""

from packages.tools.shell_view.schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    ShellViewArgs,
)
from packages.tools.shell_view.tool import TOOL, ShellViewTool, build_tool

__all__ = [
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "ShellViewArgs",
    "ShellViewTool",
    "build_tool",
]
