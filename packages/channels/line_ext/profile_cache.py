"""Consent-gated TTL cache for LINE user display names and avatar URLs."""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LineProfile:
    """Cached LINE user profile entry bound by user consent and TTL."""

    user_id: str
    display_name: str
    picture_url: str | None
    expires_at: float


class ProfileCache:
    """In-memory consent-aware LINE profile cache supporting immediate deletion."""

    def __init__(self, *, default_ttl_seconds: int = 3600) -> None:
        self._default_ttl = max(60, default_ttl_seconds)
        self._entries: dict[str, LineProfile] = {}

    def put(
        self,
        user_id: str,
        display_name: str,
        *,
        picture_url: str | None = None,
        consented: bool = True,
        ttl_seconds: int | None = None,
    ) -> LineProfile | None:
        """Cache profile only when user has consented; returns None otherwise."""
        if not consented:
            self._entries.pop(user_id, None)
            return None
        ttl = self._default_ttl if ttl_seconds is None else max(1, ttl_seconds)
        entry = LineProfile(
            user_id=user_id,
            display_name=display_name,
            picture_url=picture_url,
            expires_at=time.monotonic() + ttl,
        )
        self._entries[user_id] = entry
        return entry

    def get(self, user_id: str) -> LineProfile | None:
        """Return cached profile if present and unexpired."""
        entry = self._entries.get(user_id)
        if entry is None:
            return None
        if time.monotonic() > entry.expires_at:
            self._entries.pop(user_id, None)
            return None
        return entry

    def delete(self, user_id: str) -> bool:
        """Delete cached profile immediately upon user request."""
        return self._entries.pop(user_id, None) is not None


__all__ = ["LineProfile", "ProfileCache"]
