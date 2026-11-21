"""Unit tests for CachedEmbeddingProvider."""

from __future__ import annotations

from collections.abc import Sequence

from packages.memory.embeddings.cache import CachedEmbeddingProvider


class _CountingProvider:
    model_name = "counting"
    dimensions = 2

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [[float(len(t)), 1.0] for t in texts]


async def test_cached_embedding_provider_hits_cache_and_evicts_lru() -> None:
    inner = _CountingProvider()
    cached = CachedEmbeddingProvider(inner, max_entries=2)

    v1 = await cached.embed(["a", "bb"])
    assert v1 == [[1.0, 1.0], [2.0, 1.0]]
    assert len(inner.calls) == 1

    v2 = await cached.embed(["a", "ccc"])
    assert v2 == [[1.0, 1.0], [3.0, 1.0]]
    assert inner.calls[1] == ["ccc"]
