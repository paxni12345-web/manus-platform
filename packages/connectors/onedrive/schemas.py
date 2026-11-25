"""Normalized Pydantic schemas for Microsoft OneDrive connector objects."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class OnedriveItem(BaseModel):
    """Normalized Microsoft OneDrive resource item with bounded snippet."""

    id: str
    title: str = ""
    snippet: str = ""
    raw_keys: list[str] = Field(default_factory=list)


class OnedriveActionResult(BaseModel):
    """Normalized result of a Microsoft OneDrive write or mutation."""

    ok: bool = True
    resource_id: str = ""
    data: dict[str, Any] = Field(default_factory=dict)


def normalize_onedrive_item(raw: dict[str, Any]) -> OnedriveItem:
    """Normalize a raw Microsoft OneDrive JSON object into `OnedriveItem`."""
    item_id = str(
        raw.get("id")
        or raw.get("documentId")
        or raw.get("spreadsheetId")
        or raw.get("key")
        or ""
    )
    title = str(
        raw.get("title")
        or raw.get("name")
        or raw.get("summary")
        or raw.get("subject")
        or ""
    )
    text = str(
        raw.get("text")
        or raw.get("content")
        or raw.get("body")
        or raw.get("snippet")
        or ""
    )
    return OnedriveItem(
        id=item_id,
        title=title[:200],
        snippet=text[:1000],
        raw_keys=sorted(str(k) for k in raw),
    )


__all__ = ["OnedriveActionResult", "OnedriveItem", "normalize_onedrive_item"]
