"""Browser full screenshot tool package."""

from __future__ import annotations

from .schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    BrowserScreenshotFullArgs,
    build_tool_spec,
)
from .tool import TOOL, BrowserScreenshotFullTool, build_tool

__all__ = [
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "BrowserScreenshotFullArgs",
    "BrowserScreenshotFullTool",
    "build_tool",
    "build_tool_spec",
]
