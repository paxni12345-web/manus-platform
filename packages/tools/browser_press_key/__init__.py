"""Browser press key tool package.

Callers: Built-in tool catalog (`packages/tools/catalog.py`) and agent tool runner.
Constraints: Enforces key allowlist before dispatching keyboard events to browser.
"""

from __future__ import annotations

from .schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    BrowserPressKeyArgs,
    build_tool_spec,
)
from .tool import (
    ALLOWED_NAMED_KEYS,
    TOOL,
    BrowserPressKeyTool,
    build_tool,
    is_key_allowed,
)

__all__ = [
    "ALLOWED_NAMED_KEYS",
    "TOOL",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "BrowserPressKeyArgs",
    "BrowserPressKeyTool",
    "build_tool",
    "build_tool_spec",
    "is_key_allowed",
]
