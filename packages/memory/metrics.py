"""In-process ingestion and retrieval latency/hit-rate metrics recorder.

Callers: ingestion pipeline, hybrid retriever, and MemoryService.
Constraints: Zero external dependencies; safe for unit tests and observability export.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class MemoryMetrics:
    """Lightweight counters and latency accumulators for memory operations."""

    ingested_docs: int = 0
    ingested_chunks: int = 0
    retrieval_queries: int = 0
    retrieval_hits: int = 0
    total_ingest_ms: float = 0.0
    total_retrieval_ms: float = 0.0
    errors: int = 0
    _latencies_ms: list[float] = field(default_factory=list)

    def record_ingest(self, *, chunks: int, elapsed_ms: float) -> None:
        """Record a completed document/memory ingestion."""
        self.ingested_docs += 1
        self.ingested_chunks += max(0, chunks)
        self.total_ingest_ms += max(0.0, elapsed_ms)

    def record_retrieval(self, *, hits: int, elapsed_ms: float) -> None:
        """Record a retrieval query and whether any hits were returned."""
        self.retrieval_queries += 1
        if hits > 0:
            self.retrieval_hits += 1
        ms = max(0.0, elapsed_ms)
        self.total_retrieval_ms += ms
        self._latencies_ms.append(ms)

    @property
    def hit_rate(self) -> float:
        """Return fraction of retrieval queries that returned >= 1 result."""
        if self.retrieval_queries == 0:
            return 0.0
        return self.retrieval_hits / self.retrieval_queries


__all__ = ["MemoryMetrics"]
