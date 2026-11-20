"""Public exports for the web_search tool package.

Callers: packages/tools/catalog.py and agent tool registration.
Constraints: Re-exports only; no network calls at import time.
"""

from packages.tools.web_search.schema import (
    TOOL_DESCRIPTION,
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_SPEC,
    TOOL_TIMEOUT_S,
    WebSearchArgs,
    build_tool_spec,
)
from packages.tools.web_search.tool import WebSearchTool, build_tool

__all__ = [
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "WebSearchArgs",
    "WebSearchTool",
    "build_tool",
    "build_tool_spec",
]
