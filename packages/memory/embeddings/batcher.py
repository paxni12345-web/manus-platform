"""Embedding batcher with bounded batch_size and transient retry backoff.

Callers: ingestion pipeline and MemoryService.
Constraints: Preserves input order across batches; retries up to max_retries.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence

from packages.memory.embeddings.base import EmbeddingProvider


class EmbeddingBatcher:
    """Splits large text sequences into bounded batches with retry support."""

    def __init__(
        self,
        provider: EmbeddingProvider,
        *,
        batch_size: int = 32,
        max_retries: int = 2,
        base_delay_s: float = 0.05,
    ) -> None:
        self._provider = provider
        self._batch_size = max(1, batch_size)
        self._max_retries = max(0, max_retries)
        self._base_delay_s = max(0.0, base_delay_s)

    @property
    def model_name(self) -> str:
        return self._provider.model_name

    @property
    def dimensions(self) -> int:
        return self._provider.dimensions

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        out: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = texts[start : start + self._batch_size]
            out.extend(await self._embed_batch(batch))
        return out

    async def _embed_batch(self, batch: Sequence[str]) -> list[list[float]]:
        attempt = 0
        while True:
            try:
                return await self._provider.embed(batch)
            except Exception:
                if attempt >= self._max_retries:
                    raise
                await asyncio.sleep(self._base_delay_s * (2**attempt))
                attempt += 1


__all__ = ["EmbeddingBatcher"]
