"""Browser view tool package.

Callers: Built-in tool catalog (`packages/tools/catalog.py`) and agent tool runner.
Constraints: Read-only DOM/screenshot observation tool wrapping output as untrusted.
"""

from __future__ import annotations

from .schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    BrowserViewArgs,
    build_tool_spec,
)
from .tool import TOOL, BrowserViewTool, build_tool

__all__ = [
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "BrowserViewArgs",
    "BrowserViewTool",
    "build_tool",
    "build_tool_spec",
]
