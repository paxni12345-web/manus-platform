"""Public exports for the web_fetch tool package.

Callers: packages/tools/catalog.py and agent tool registration.
Constraints: Re-exports only; no network calls at import time.
"""

from packages.tools.web_fetch.schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    WebFetchArgs,
    build_tool_spec,
)
from packages.tools.web_fetch.tool import WebFetchTool, build_tool

__all__ = [
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "WebFetchArgs",
    "WebFetchTool",
    "build_tool",
    "build_tool_spec",
]
