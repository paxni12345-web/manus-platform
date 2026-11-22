"""Batch scheduler routing non-urgent tasks into batches while bypassing urgent ones.

Callers: Eval runners, background processors, and unit tests.
Constraints: Urgent tasks or tight deadlines never enter the batch queue.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from packages.contracts.llm import LLMRequest
from packages.llm.batch.batch_client import BatchItem


class BatchTaskPriority(StrEnum):
    """Urgency classification for deciding batch eligibility."""

    urgent = "urgent"
    normal = "normal"
    background = "background"


@dataclass(frozen=True, slots=True)
class BatchCandidate:
    """Candidate LLM task evaluated for batch queuing."""

    task_id: str
    request: LLMRequest
    priority: BatchTaskPriority = BatchTaskPriority.normal
    deadline_seconds: float | None = None


@dataclass(frozen=True, slots=True)
class BatchScheduleDecision:
    """Decision indicating whether a task was queued for batch or must run live."""

    queued_for_batch: bool
    reason: str
    queue_size: int


class BatchScheduler:
    """Queues non-urgent LLM requests into batches up to max_batch_size."""

    def __init__(
        self,
        *,
        max_batch_size: int = 50,
        min_deadline_seconds_for_batch: float = 300.0,
    ) -> None:
        if max_batch_size < 1:
            raise ValueError("max_batch_size must be >= 1")
        self._max_batch_size = max_batch_size
        self._min_deadline = min_deadline_seconds_for_batch
        self._queue: list[BatchItem] = []

    def is_eligible(self, candidate: BatchCandidate) -> tuple[bool, str]:
        """Return (eligible, reason) for batching candidate."""
        if candidate.priority == BatchTaskPriority.urgent:
            return False, "urgent_priority_bypass"
        if (
            candidate.deadline_seconds is not None
            and candidate.deadline_seconds < self._min_deadline
        ):
            return False, "deadline_too_tight"
        return True, "eligible"

    def enqueue(self, candidate: BatchCandidate) -> BatchScheduleDecision:
        """Enqueue eligible candidate into batch buffer, or reject for live run."""
        eligible, reason = self.is_eligible(candidate)
        if not eligible:
            return BatchScheduleDecision(
                queued_for_batch=False,
                reason=reason,
                queue_size=len(self._queue),
            )
        self._queue.append(
            BatchItem(custom_id=candidate.task_id, request=candidate.request)
        )
        return BatchScheduleDecision(
            queued_for_batch=True,
            reason="queued",
            queue_size=len(self._queue),
        )

    def pop_ready_batch(self, *, force: bool = False) -> list[BatchItem]:
        """Drain up to max_batch_size items if full or force=True."""
        if not self._queue:
            return []
        if not force and len(self._queue) < self._max_batch_size:
            return []
        batch = self._queue[: self._max_batch_size]
        del self._queue[: self._max_batch_size]
        return batch

    @property
    def pending_count(self) -> int:
        """Return number of items currently waiting in the batch queue."""
        return len(self._queue)


__all__ = [
    "BatchCandidate",
    "BatchScheduleDecision",
    "BatchScheduler",
    "BatchTaskPriority",
]
