"""Browser console evaluation tool package.

Callers: Built-in tool catalog (`packages/tools/catalog.py`) and agent tool runner.
Constraints: Evaluates JS in page context, bounds output size, and wraps as untrusted.
"""

from __future__ import annotations

from .schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    BrowserConsoleArgs,
    build_tool_spec,
)
from .tool import TOOL, BrowserConsoleTool, build_tool

__all__ = [
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "BrowserConsoleArgs",
    "BrowserConsoleTool",
    "build_tool",
    "build_tool_spec",
]
