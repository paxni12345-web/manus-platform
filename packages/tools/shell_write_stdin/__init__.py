"""Public exports for the shell_write_stdin tool package.

Callers: Tool catalog discovery, registry wiring, and tool unit tests.
Constraints: Re-exports schema metadata, tool class, and singleton instance only.
"""

from packages.tools.shell_write_stdin.schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    ShellWriteStdinArgs,
)
from packages.tools.shell_write_stdin.tool import TOOL, ShellWriteStdinTool, build_tool

__all__ = [
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "ShellWriteStdinArgs",
    "ShellWriteStdinTool",
    "build_tool",
]
