"""Browser type tool package.

Callers: Built-in tool catalog (`packages/tools/catalog.py`) and agent tool runner.
Constraints: Blocks secrets before typing into elements and wraps output as untrusted.
"""

from __future__ import annotations

from .schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    BrowserTypeArgs,
    build_tool_spec,
)
from .tool import TOOL, TYPABLE_ROLES, TYPABLE_TAGS, BrowserTypeTool, build_tool

__all__ = [
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "TYPABLE_ROLES",
    "TYPABLE_TAGS",
    "BrowserTypeArgs",
    "BrowserTypeTool",
    "build_tool",
    "build_tool_spec",
]
