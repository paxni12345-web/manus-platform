"""Public exports for the file_write tool package.

Callers: Tool catalog discovery, registry wiring, and tool unit tests.
Constraints: Re-exports schema metadata, tool class, and singleton instance only.
"""

from packages.tools.file_write.schema import (
    MAX_WRITE_BYTES,
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    FileWriteArgs,
)
from packages.tools.file_write.tool import TOOL, FileWriteTool, build_tool

__all__ = [
    "MAX_WRITE_BYTES",
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "FileWriteArgs",
    "FileWriteTool",
    "build_tool",
]
