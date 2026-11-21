"""Content-hash embedding cache wrapping any EmbeddingProvider.

Callers: ingestion pipeline, hybrid retriever, and MemoryService.
Constraints: Keys cache by (model_name, sha256(text)); bounded max_entries.
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
from collections.abc import Sequence

from packages.memory.embeddings.base import EmbeddingProvider


class CachedEmbeddingProvider:
    """LRU in-memory cache decorator around an EmbeddingProvider."""

    def __init__(self, inner: EmbeddingProvider, *, max_entries: int = 4096) -> None:
        self._inner = inner
        self._max_entries = max(1, max_entries)
        self._cache: OrderedDict[str, list[float]] = OrderedDict()

    @property
    def model_name(self) -> str:
        return self._inner.model_name

    @property
    def dimensions(self) -> int:
        return self._inner.dimensions

    def _key(self, text: str) -> str:
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return f"{self._inner.model_name}:{digest}"

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        results: list[list[float] | None] = [None] * len(texts)
        missing_idx: list[int] = []
        missing_texts: list[str] = []

        for idx, text in enumerate(texts):
            key = self._key(text)
            if key in self._cache:
                self._cache.move_to_end(key)
                results[idx] = self._cache[key]
            else:
                missing_idx.append(idx)
                missing_texts.append(text)

        if missing_texts:
            computed = await self._inner.embed(missing_texts)
            for pos, text, vec in zip(
                missing_idx, missing_texts, computed, strict=True
            ):
                key = self._key(text)
                self._cache[key] = vec
                self._cache.move_to_end(key)
                if len(self._cache) > self._max_entries:
                    self._cache.popitem(last=False)
                results[pos] = vec

        return [vec for vec in results if vec is not None]


__all__ = ["CachedEmbeddingProvider"]
