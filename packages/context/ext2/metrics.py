"""Context engineering metrics: tokens before/after, cache hit, probe pass, resume."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ContextMetricsSnapshot:
    """Aggregated telemetry snapshot for context engineering ext2."""

    compactions: int
    tokens_before_total: int
    tokens_after_total: int
    avg_compression_ratio: float
    cache_hit_rate: float
    probe_pass_rate: float
    resume_count: int


class ContextMetricsCollector:
    """Collects compaction, cache, probe audit, and resume frequency metrics."""

    def __init__(self) -> None:
        self._compactions = 0
        self._tokens_before = 0
        self._tokens_after = 0
        self._cache_hits = 0
        self._cache_total = 0
        self._probes_passed = 0
        self._probes_total = 0
        self._resumes = 0

    def record_compaction(self, before_tokens: int, after_tokens: int) -> None:
        """Record a compaction event's token reduction."""
        self._compactions += 1
        self._tokens_before += max(0, before_tokens)
        self._tokens_after += max(0, after_tokens)

    def record_cache_usage(self, *, cache_read_tokens: int, tokens_in: int) -> None:
        """Record prompt cache usage from a model call."""
        self._cache_hits += max(0, cache_read_tokens)
        self._cache_total += max(0, cache_read_tokens) + max(0, tokens_in)

    def record_probe_audit(self, *, passed_count: int, total_count: int) -> None:
        """Record probe audit outcomes."""
        self._probes_passed += max(0, passed_count)
        self._probes_total += max(0, total_count)

    def record_resume(self) -> None:
        """Increment task resume counter."""
        self._resumes += 1

    def snapshot(self) -> ContextMetricsSnapshot:
        """Return immutable aggregated metrics snapshot."""
        ratio = (
            self._tokens_after / self._tokens_before if self._tokens_before > 0 else 1.0
        )
        cache_rate = (
            self._cache_hits / self._cache_total if self._cache_total > 0 else 0.0
        )
        probe_rate = (
            self._probes_passed / self._probes_total if self._probes_total > 0 else 1.0
        )
        return ContextMetricsSnapshot(
            compactions=self._compactions,
            tokens_before_total=self._tokens_before,
            tokens_after_total=self._tokens_after,
            avg_compression_ratio=ratio,
            cache_hit_rate=cache_rate,
            probe_pass_rate=probe_rate,
            resume_count=self._resumes,
        )
