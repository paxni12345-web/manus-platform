"""Google Drive API Pydantic schemas and normalizers.

Callers: GoogleDriveClient and GoogleDriveConnector tool handlers.
Constraints: Pure data models and normalizers; no network I/O.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class DriveFile(BaseModel):
    """Normalized Google Drive file metadata."""

    id: str
    name: str = ""
    mime_type: str = ""
    size: int = 0
    parents: list[str] = Field(default_factory=list)
    web_view_link: str = ""


class DriveFileContent(BaseModel):
    """Normalized Google Drive file metadata and text content."""

    id: str
    content: str = ""


class DrivePermissionResult(BaseModel):
    """Result of sharing a Google Drive file."""

    id: str
    role: str = ""
    type: str = ""
    email_address: str = ""


def normalize_drive_file(raw: dict[str, Any]) -> DriveFile:
    """Normalize a raw Google Drive file resource into DriveFile."""
    parents_raw = raw.get("parents")
    parents = [str(p) for p in parents_raw] if isinstance(parents_raw, list) else []
    raw_size = raw.get("size", 0)
    try:
        size = int(raw_size)
    except (TypeError, ValueError):
        size = 0
    return DriveFile(
        id=str(raw.get("id", "")),
        name=str(raw.get("name", "")),
        mime_type=str(raw.get("mimeType", "")),
        size=size,
        parents=parents,
        web_view_link=str(raw.get("webViewLink", "")),
    )


__all__ = [
    "DriveFile",
    "DriveFileContent",
    "DrivePermissionResult",
    "normalize_drive_file",
]
