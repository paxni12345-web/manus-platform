"""Browser click tool package.

Callers: Built-in tool catalog (`packages/tools/catalog.py`) and agent tool runner.
Constraints: Clicks elements by index or coordinates and wraps output as untrusted.
"""

from __future__ import annotations

from .schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    BrowserClickArgs,
    build_tool_spec,
)
from .tool import TOOL, BrowserClickTool, build_tool

__all__ = [
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "BrowserClickArgs",
    "BrowserClickTool",
    "build_tool",
    "build_tool_spec",
]
