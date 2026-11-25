"""YouTube Data API v3 connector response formatting and untrusted helpers."""

from __future__ import annotations

import json
from typing import Any

from packages.security.untrusted_wrapper import wrap_connector_output

CONNECTOR_ID = "youtube"


def format_youtube_items(
    payload: dict[str, Any],
    *,
    tool_name: str = "youtube_search_videos",
) -> str:
    """Extract YouTube items and nextPageToken and wrap as untrusted output."""
    summary = {
        "next_page_token": payload.get("nextPageToken"),
        "items": payload.get("items", []),
    }
    return wrap_connector_output(
        json.dumps(summary, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


def format_youtube_resource(payload: dict[str, Any], *, tool_name: str) -> str:
    """Wrap a single YouTube resource response safely."""
    return wrap_connector_output(
        json.dumps(payload, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


__all__ = ["CONNECTOR_ID", "format_youtube_items", "format_youtube_resource"]
