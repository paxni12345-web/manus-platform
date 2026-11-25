"""Snapshot store with TTL expiration, owner/task indexing, and cascade delete."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from packages.contracts.common import utc_now
from packages.contracts.sandbox_ext2 import SnapshotRef


@dataclass(slots=True)
class StoredSnapshot:
    """Snapshot entry tracked with owner and optional expiration timestamp."""

    ref: SnapshotRef
    owner_id: str
    expires_at: datetime | None


class SnapshotStore:
    """In-memory snapshot catalog supporting task/owner lookup and TTL expiry."""

    def __init__(self, default_ttl_seconds: int | None = None) -> None:
        self._default_ttl = default_ttl_seconds
        self._items: dict[str, StoredSnapshot] = {}

    def put(
        self,
        ref: SnapshotRef,
        *,
        owner_id: str,
        ttl_seconds: int | None = None,
        now: datetime | None = None,
    ) -> StoredSnapshot:
        """Store or update a snapshot reference with owner and TTL."""
        effective_ttl = self._default_ttl if ttl_seconds is None else ttl_seconds
        current = now or utc_now()
        if current.tzinfo is None:
            current = current.replace(tzinfo=UTC)
        expires_at = (
            current + timedelta(seconds=effective_ttl)
            if effective_ttl is not None
            else None
        )
        entry = StoredSnapshot(ref=ref, owner_id=owner_id, expires_at=expires_at)
        self._items[ref.snapshot_id] = entry
        return entry

    def get(
        self,
        snapshot_id: str,
        *,
        now: datetime | None = None,
    ) -> SnapshotRef | None:
        """Fetch a snapshot if it exists and has not expired."""
        entry = self._items.get(snapshot_id)
        if entry is None:
            return None
        current = now or utc_now()
        if current.tzinfo is None:
            current = current.replace(tzinfo=UTC)
        if entry.expires_at is not None and current >= entry.expires_at:
            del self._items[snapshot_id]
            return None
        return entry.ref

    def list_by_task(
        self,
        task_id: str,
        *,
        now: datetime | None = None,
    ) -> list[SnapshotRef]:
        """Return non-expired snapshots for a task sorted by step_seq."""
        self.prune_expired(now=now)
        refs = [
            item.ref for item in self._items.values() if item.ref.task_id == task_id
        ]
        refs.sort(key=lambda r: (r.step_seq, r.created_at))
        return refs

    def list_by_owner(
        self,
        owner_id: str,
        *,
        now: datetime | None = None,
    ) -> list[SnapshotRef]:
        """Return non-expired snapshots belonging to an owner."""
        self.prune_expired(now=now)
        return [item.ref for item in self._items.values() if item.owner_id == owner_id]

    def delete(self, snapshot_id: str) -> bool:
        """Delete a single snapshot by ID."""
        return self._items.pop(snapshot_id, None) is not None

    def delete_task(self, task_id: str) -> int:
        """Delete all snapshots associated with a task and return count removed."""
        to_delete = [
            sid for sid, item in self._items.items() if item.ref.task_id == task_id
        ]
        for sid in to_delete:
            del self._items[sid]
        return len(to_delete)

    def prune_expired(self, *, now: datetime | None = None) -> int:
        """Remove all expired snapshots and return the count pruned."""
        current = now or utc_now()
        if current.tzinfo is None:
            current = current.replace(tzinfo=UTC)
        expired = [
            sid
            for sid, item in self._items.items()
            if item.expires_at is not None and current >= item.expires_at
        ]
        for sid in expired:
            del self._items[sid]
        return len(expired)
