"""Redis document ingestion worker with bounded retry and dead-letter queue.

Callers: apps/worker/main.py and unit tests.
Constraints: Pure async worker; delegates extraction/indexing via port; <130 LOC.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class IngestionJob:
    """Document ingestion payload popped from Redis queue."""

    job_id: str
    document_id: str
    user_id: str
    s3_key: str
    attempt: int = 0


@dataclass
class IngestionWorker:
    """Processes document ingestion jobs with retry cap and DLQ routing."""

    process_fn: Callable[[IngestionJob], Awaitable[None]]
    max_retries: int = 3
    dlq: list[dict[str, Any]] = field(default_factory=list)
    completed: list[str] = field(default_factory=list)

    async def handle_job(self, job: IngestionJob) -> bool:
        """Execute `process_fn` with up to `max_retries`; move to DLQ on exhaustion."""
        while job.attempt <= self.max_retries:
            try:
                await self.process_fn(job)
                self.completed.append(job.job_id)
                return True
            except Exception as exc:
                job.attempt += 1
                if job.attempt > self.max_retries:
                    self.dlq.append(
                        {
                            "job_id": job.job_id,
                            "document_id": job.document_id,
                            "error": str(exc),
                            "attempts": job.attempt,
                        }
                    )
                    return False
        return False
