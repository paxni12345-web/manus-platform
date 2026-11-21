"""Per-plan knowledge document and page quota enforcement.

Callers: IngestionPipeline, API knowledge router, and unit tests.
Constraints: Raises AppError(MEMORY_LIMIT_EXCEEDED) on quota violations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from packages.contracts.errors import AppError, ErrorCode


@dataclass(frozen=True, slots=True)
class IngestionLimits:
    """Document, byte, and page quotas for a subscription plan."""

    max_documents: int
    max_file_bytes: int
    max_pages_per_doc: int


PLAN_INGESTION_LIMITS: Final[dict[str, IngestionLimits]] = {
    "free": IngestionLimits(
        max_documents=25, max_file_bytes=10 * 1024 * 1024, max_pages_per_doc=50
    ),
    "pro": IngestionLimits(
        max_documents=250, max_file_bytes=50 * 1024 * 1024, max_pages_per_doc=300
    ),
    "team": IngestionLimits(
        max_documents=1000, max_file_bytes=100 * 1024 * 1024, max_pages_per_doc=1000
    ),
}


def enforce_ingestion_limits(
    *,
    plan_id: str,
    current_doc_count: int,
    file_bytes: int,
    page_count: int = 1,
) -> None:
    """Validate document count, byte size, and page count against plan limits."""
    limits = PLAN_INGESTION_LIMITS.get(plan_id, PLAN_INGESTION_LIMITS["free"])
    if current_doc_count >= limits.max_documents:
        raise AppError(
            ErrorCode.MEMORY_LIMIT_EXCEEDED,
            f"Document limit ({limits.max_documents}) reached for plan {plan_id}",
        )
    if file_bytes > limits.max_file_bytes:
        raise AppError(
            ErrorCode.MEMORY_LIMIT_EXCEEDED,
            f"Document size {file_bytes} exceeds limit {limits.max_file_bytes}",
        )
    if page_count > limits.max_pages_per_doc:
        raise AppError(
            ErrorCode.MEMORY_LIMIT_EXCEEDED,
            f"Page count {page_count} exceeds limit {limits.max_pages_per_doc}",
        )


__all__ = [
    "PLAN_INGESTION_LIMITS",
    "IngestionLimits",
    "enforce_ingestion_limits",
]
