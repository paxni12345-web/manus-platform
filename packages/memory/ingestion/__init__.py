"""Document ingestion extractors, deduplication, limits, queue, and pipeline."""

from __future__ import annotations

from packages.memory.ingestion.dedupe import compute_content_hash, deduplicate_chunks
from packages.memory.ingestion.extractors import ExtractedPage, extract_document_pages
from packages.memory.ingestion.limits import (
    PLAN_INGESTION_LIMITS,
    IngestionLimits,
    enforce_ingestion_limits,
)
from packages.memory.ingestion.pipeline import IngestionPipeline, IngestionResult
from packages.memory.ingestion.queue import IngestionJob, IngestionQueue

__all__ = [
    "PLAN_INGESTION_LIMITS",
    "ExtractedPage",
    "IngestionJob",
    "IngestionLimits",
    "IngestionPipeline",
    "IngestionQueue",
    "IngestionResult",
    "compute_content_hash",
    "deduplicate_chunks",
    "enforce_ingestion_limits",
    "extract_document_pages",
]
