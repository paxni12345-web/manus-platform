"""Notion API Pydantic schemas and normalizers.

Callers: NotionClient and NotionConnector tool handlers.
Constraints: Pure data models and normalizers; no network I/O.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class NotionPage(BaseModel):
    """Normalized Notion page or database search result."""

    id: str
    object_type: str = "page"
    title: str = ""
    url: str = ""
    archived: bool = False
    properties: dict[str, Any] = Field(default_factory=dict)


def _extract_title(raw: dict[str, Any]) -> str:
    title_arr = raw.get("title")
    if isinstance(title_arr, list):
        parts = [str(t.get("plain_text", "")) for t in title_arr if isinstance(t, dict)]
        joined = "".join(parts).strip()
        if joined:
            return joined
    props = raw.get("properties")
    if isinstance(props, dict):
        for val in props.values():
            if isinstance(val, dict) and val.get("type") == "title":
                arr = val.get("title")
                if isinstance(arr, list):
                    return "".join(
                        str(t.get("plain_text", "")) for t in arr if isinstance(t, dict)
                    ).strip()
    return ""


def normalize_notion_page(raw: dict[str, Any]) -> NotionPage:
    """Normalize a raw Notion page/database object into NotionPage."""
    props = raw.get("properties")
    return NotionPage(
        id=str(raw.get("id", "")),
        object_type=str(raw.get("object", "page")),
        title=_extract_title(raw),
        url=str(raw.get("url", "")),
        archived=bool(raw.get("archived", False)),
        properties=props if isinstance(props, dict) else {},
    )


__all__ = ["NotionPage", "normalize_notion_page"]
