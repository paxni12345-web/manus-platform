"""Batched TTL retention purge job skipping records under legal hold.

Callers: retention_worker and scheduled maintenance tasks.
Constraints: Deletes only expired records in bounded batches; respects legal hold.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime

from packages.contracts.common import utc_now
from packages.platform.retention.legal_hold import LegalHoldRegistry


@dataclass(frozen=True, slots=True)
class RetentionRecord:
    """Metadata descriptor for a retainable resource subject to TTL purge."""

    record_id: str
    subject_id: str
    category: str
    expires_at: datetime


DeleteBatchFn = Callable[[list[RetentionRecord]], Awaitable[int]]


class RetentionPurgeJob:
    """Purges expired records in batches while skipping any subject on legal hold."""

    def __init__(
        self,
        *,
        legal_holds: LegalHoldRegistry,
        delete_batch_fn: DeleteBatchFn,
        batch_size: int = 100,
    ) -> None:
        self._legal_holds = legal_holds
        self._delete_batch_fn = delete_batch_fn
        self._batch_size = max(1, batch_size)

    async def run(
        self,
        candidates: list[RetentionRecord],
        *,
        now: datetime | None = None,
    ) -> dict[str, int]:
        """Purge expired, non-held records in batches and return summary counts."""
        cutoff = now or utc_now()
        eligible: list[RetentionRecord] = []
        skipped_hold = 0
        skipped_unexpired = 0

        for rec in candidates:
            if rec.expires_at > cutoff:
                skipped_unexpired += 1
                continue
            if self._legal_holds.is_held(rec.subject_id):
                skipped_hold += 1
                continue
            eligible.append(rec)

        deleted = 0
        for idx in range(0, len(eligible), self._batch_size):
            batch = eligible[idx : idx + self._batch_size]
            deleted += await self._delete_batch_fn(batch)

        return {
            "deleted": deleted,
            "skipped_hold": skipped_hold,
            "skipped_unexpired": skipped_unexpired,
        }


__all__ = ["DeleteBatchFn", "RetentionPurgeJob", "RetentionRecord"]
