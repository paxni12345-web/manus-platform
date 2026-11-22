"""Cache probe: measures actual prompt cache hit rates per provider/model."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.llm import Usage


@dataclass(frozen=True, slots=True)
class CacheProbeRecord:
    """Single observed provider call's cache usage."""

    provider: str
    model: str
    tokens_in: int
    cache_read_tokens: int
    cache_write_tokens: int

    @property
    def hit_rate(self) -> float:
        """Fraction of input tokens served from prompt cache."""
        total_in = self.tokens_in + self.cache_read_tokens
        if total_in <= 0:
            return 0.0
        return self.cache_read_tokens / total_in


@dataclass(frozen=True, slots=True)
class CacheProbeReport:
    """Aggregated cache hit report for a provider/model pair."""

    provider: str
    model: str
    calls: int
    total_tokens_in: int
    total_cache_read_tokens: int
    total_cache_write_tokens: int
    hit_rate: float


class CacheProbe:
    """Tracks provider Usage reports and computes per-model cache hit rates."""

    def __init__(self) -> None:
        self._records: list[CacheProbeRecord] = []

    def record(self, provider: str, model: str, usage: Usage) -> CacheProbeRecord:
        """Record a single LLM response Usage object."""
        rec = CacheProbeRecord(
            provider=provider,
            model=model,
            tokens_in=usage.tokens_in,
            cache_read_tokens=usage.cache_read_tokens,
            cache_write_tokens=usage.cache_write_tokens,
        )
        self._records.append(rec)
        return rec

    def report(
        self, *, provider: str | None = None, model: str | None = None
    ) -> CacheProbeReport:
        """Summarize cache hit rate filtered by optional provider and model."""
        filtered = [
            r
            for r in self._records
            if (provider is None or r.provider == provider)
            and (model is None or r.model == model)
        ]
        t_in = sum(r.tokens_in for r in filtered)
        c_read = sum(r.cache_read_tokens for r in filtered)
        c_write = sum(r.cache_write_tokens for r in filtered)
        denom = t_in + c_read
        return CacheProbeReport(
            provider=provider or "all",
            model=model or "all",
            calls=len(filtered),
            total_tokens_in=t_in,
            total_cache_read_tokens=c_read,
            total_cache_write_tokens=c_write,
            hit_rate=(c_read / denom) if denom > 0 else 0.0,
        )
