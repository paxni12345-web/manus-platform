"""Untrusted external content wrapper neutralizing breakout delimiter tags.

Callers: web_search, web_fetch, agent_core tool_dispatcher, and security exports.
Constraints: Escapes nested </tool_result> and <system> tags before wrapping.
"""

from __future__ import annotations

import html
import re
from typing import Final

_ZERO_WIDTH_RE: Final[re.Pattern[str]] = re.compile(r"[\u200b\u200c\u200d\ufeff]")
_BREAKOUT_TAG_RE: Final[re.Pattern[str]] = re.compile(
    r"<\s*(/?)\s*(tool_result|system|instructions|developer)\b([^>]*)>",
    re.IGNORECASE,
)


def escape_untrusted_tags(content: str) -> str:
    """Neutralize XML-like delimiter tags that break out of untrusted envelopes."""
    normalized = _ZERO_WIDTH_RE.sub("", content)
    return _BREAKOUT_TAG_RE.sub(
        lambda m: f"&lt;{m.group(1)}{m.group(2)}{m.group(3)}&gt;",
        normalized,
    )


def wrap_untrusted(
    content: str,
    *,
    source: str | None = None,
) -> str:
    """Wrap untrusted external content in <tool_result untrusted=\"true\"> safely."""
    safe_body = escape_untrusted_tags(content)
    if source is not None and source.strip():
        safe_source = html.escape(source.strip(), quote=True)
        opening = f'<tool_result untrusted="true" source="{safe_source}">'
    else:
        opening = '<tool_result untrusted="true">'
    return f"{opening}\n{safe_body}\n</tool_result>"


def wrap_connector_output(
    content: str,
    *,
    connector_id: str,
    tool_name: str | None = None,
) -> str:
    """Wrap external connector or MCP tool output as untrusted content."""
    source = f"connector:{connector_id}"
    if tool_name:
        source = f"{source}:{tool_name}"
    return wrap_untrusted(content, source=source)


__all__ = ["escape_untrusted_tags", "wrap_connector_output", "wrap_untrusted"]
