"""Memory TTL computation and due-expiry sweep helpers.

Callers: MemoryService, user_memory, and worker maintenance jobs.
Constraints: Uses UTC datetimes; default TTLs vary by MemoryScope.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Final

from packages.contracts.common import utc_now
from packages.contracts.memory import MemoryItem, MemoryScope

DEFAULT_SCOPE_TTL_DAYS: Final[dict[MemoryScope, int | None]] = {
    MemoryScope.user: None,
    MemoryScope.org: None,
    MemoryScope.task: 30,
}


def compute_expires_at(
    scope: MemoryScope,
    *,
    ttl_days: int | None = None,
    now: datetime | None = None,
) -> datetime | None:
    """Compute UTC expiration timestamp for a memory item or None if permanent."""
    days = DEFAULT_SCOPE_TTL_DAYS[scope] if ttl_days is None else ttl_days
    if days is None:
        return None
    if days <= 0:
        raise ValueError("ttl_days must be positive")
    base = utc_now() if now is None else now
    return base + timedelta(days=days)


def filter_expired_items(
    items: list[MemoryItem], *, now: datetime | None = None
) -> list[MemoryItem]:
    """Return only non-expired MemoryItem instances as of now."""
    ref = utc_now() if now is None else now
    return [item for item in items if not item.is_expired(now=ref)]


__all__ = [
    "DEFAULT_SCOPE_TTL_DAYS",
    "compute_expires_at",
    "filter_expired_items",
]
