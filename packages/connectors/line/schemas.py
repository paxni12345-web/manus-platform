"""LINE Messaging API Pydantic schemas and normalizers.

Callers: LineClient and LineConnector tool handlers.
Constraints: Pure data models and normalizers; no network I/O.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class LineUserProfile(BaseModel):
    """Normalized LINE user profile."""

    user_id: str
    display_name: str = ""
    picture_url: str = ""
    status_message: str = ""
    language: str = ""


class LineSendResult(BaseModel):
    """Normalized result for LINE push, reply, or rich menu actions."""

    ok: bool = True
    sent_messages: list[dict[str, Any]] = Field(default_factory=list)


def normalize_profile(raw: dict[str, Any]) -> LineUserProfile:
    """Normalize a raw LINE profile payload into LineUserProfile."""
    return LineUserProfile(
        user_id=str(raw.get("userId", "")),
        display_name=str(raw.get("displayName", "")),
        picture_url=str(raw.get("pictureUrl", "")),
        status_message=str(raw.get("statusMessage", "")),
        language=str(raw.get("language", "")),
    )


__all__ = ["LineSendResult", "LineUserProfile", "normalize_profile"]
