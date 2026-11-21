"""Bounded per-owner document ingestion queue.

Callers: API knowledge upload handler, ingestion worker, and unit tests.
Constraints: Rejects enqueue when per-owner pending queue reaches max_per_owner.
"""

from __future__ import annotations

from collections import defaultdict, deque

from pydantic import BaseModel, Field

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.memory import MemoryScope


class IngestionJob(BaseModel):
    """Queued document ingestion job payload."""

    document_id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    scope: MemoryScope = MemoryScope.user
    title: str = Field(min_length=1)
    mime_type: str = "text/plain"
    storage_key: str = Field(min_length=1)


class IngestionQueue:
    """In-memory bounded per-owner FIFO ingestion queue (Redis-compatible)."""

    def __init__(self, *, max_per_owner: int = 10) -> None:
        self._max_per_owner = max(1, max_per_owner)
        self._queues: dict[str, deque[IngestionJob]] = defaultdict(deque)
        self._order: deque[str] = deque()

    def depth(self, owner_id: str) -> int:
        """Return number of pending jobs for owner_id."""
        return len(self._queues[owner_id])

    def enqueue(self, job: IngestionJob) -> None:
        """Enqueue job or raise AppError(MEMORY_LIMIT_EXCEEDED) if owner queue full."""
        q = self._queues[job.owner_id]
        if len(q) >= self._max_per_owner:
            raise AppError(
                ErrorCode.MEMORY_LIMIT_EXCEEDED,
                f"Ingestion queue full for owner {job.owner_id}",
            )
        q.append(job)
        self._order.append(job.owner_id)

    def dequeue(self) -> IngestionJob | None:
        """Pop the next pending job in FIFO order, or None if empty."""
        while self._order:
            owner_id = self._order.popleft()
            q = self._queues[owner_id]
            if q:
                return q.popleft()
        return None


__all__ = ["IngestionJob", "IngestionQueue"]
