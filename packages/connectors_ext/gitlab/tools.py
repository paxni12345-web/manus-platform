"""GitLab connector response formatting and untrusted output helpers."""

from __future__ import annotations

import json
from typing import Any

from packages.security.untrusted_wrapper import wrap_connector_output

CONNECTOR_ID = "gitlab"


def format_gitlab_items(
    items: list[dict[str, Any]],
    *,
    tool_name: str,
    next_page: str | None = None,
) -> str:
    """Wrap a GitLab list response with optional next-page metadata."""
    payload = {"items": items, "next_page": next_page}
    return wrap_connector_output(
        json.dumps(payload, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


def format_gitlab_resource(payload: dict[str, Any], *, tool_name: str) -> str:
    """Wrap a single GitLab resource response safely."""
    return wrap_connector_output(
        json.dumps(payload, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


__all__ = ["CONNECTOR_ID", "format_gitlab_items", "format_gitlab_resource"]
