"""Batch LLM client and non-urgent task batch scheduler.

Callers: Eval runners, offline bulk processors, and unit tests.
Constraints: Imports only contracts, llm.*, httpx, and stdlib; correlates by custom_id.
"""

from __future__ import annotations

from packages.llm.batch.batch_client import (
    BatchClient,
    BatchItem,
    BatchJobResult,
    BatchStatus,
)
from packages.llm.batch.batch_scheduler import (
    BatchCandidate,
    BatchScheduleDecision,
    BatchScheduler,
    BatchTaskPriority,
)

__all__ = [
    "BatchCandidate",
    "BatchClient",
    "BatchItem",
    "BatchJobResult",
    "BatchScheduleDecision",
    "BatchScheduler",
    "BatchStatus",
    "BatchTaskPriority",
]
