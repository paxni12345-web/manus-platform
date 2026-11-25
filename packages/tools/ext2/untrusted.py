"""Untrusted content wrapper isolating external web/file data from instructions.

Callers: ext2 web, document, and external data tools.
Constraints: Escapes closing tags to prevent wrapper breakout; <= 300 LOC.
"""

from __future__ import annotations

import html

_TAG = "untrusted_content"


def wrap_untrusted(
    content: str,
    *,
    source: str,
    content_type: str = "text",
) -> str:
    """Wrap external content in an explicit untrusted_content boundary."""
    safe_source = html.escape(source, quote=True)
    safe_type = html.escape(content_type, quote=True)
    escaped_body = content.replace(f"</{_TAG}>", f"&lt;/{_TAG}&gt;")
    return (
        f'<{_TAG} source="{safe_source}" type="{safe_type}">\n{escaped_body}\n</{_TAG}>'
    )


def is_wrapped_untrusted(text: str) -> bool:
    """Return True if text is enclosed in an untrusted_content wrapper."""
    stripped = text.strip()
    return stripped.startswith(f"<{_TAG} ") and stripped.endswith(f"</{_TAG}>")


__all__ = ["is_wrapped_untrusted", "wrap_untrusted"]
