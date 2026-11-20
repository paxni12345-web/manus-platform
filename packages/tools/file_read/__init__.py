"""Public exports for the file_read tool package.

Callers: Tool catalog discovery, registry wiring, and tool unit tests.
Constraints: Re-exports schema metadata, tool class, and singleton instance only.
"""

from packages.tools.file_read.schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    FileReadArgs,
)
from packages.tools.file_read.tool import TOOL, FileReadTool, build_tool

__all__ = [
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "FileReadArgs",
    "FileReadTool",
    "build_tool",
]
