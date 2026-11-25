"""Facebook Pages connector response formatting and untrusted output helpers."""

from __future__ import annotations

import json
from typing import Any

from packages.security.untrusted_wrapper import wrap_connector_output

CONNECTOR_ID = "facebook_pages"


def format_page_feed(
    payload: dict[str, Any],
    *,
    tool_name: str = "fb_list_page_posts",
) -> str:
    """Extract Graph API data array and wrap output as untrusted content."""
    paging = payload.get("paging") or {}
    summary = {
        "data": payload.get("data", []),
        "next": paging.get("next"),
    }
    return wrap_connector_output(
        json.dumps(summary, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


def format_page_item(payload: dict[str, Any], *, tool_name: str) -> str:
    """Wrap a single Facebook Page or post response safely."""
    return wrap_connector_output(
        json.dumps(payload, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


__all__ = ["CONNECTOR_ID", "format_page_feed", "format_page_item"]
