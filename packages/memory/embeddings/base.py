"""EmbeddingProvider Protocol and deterministic FakeEmbeddingProvider for tests.

Callers: MemoryService, ingestion pipeline, hybrid retriever, and embedding tests.
Constraints: embed() returns normalized float vectors of fixed dimension.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Port for converting text batches into dense float embedding vectors."""

    @property
    def model_name(self) -> str:
        """Identifier of the underlying embedding model."""

    @property
    def dimensions(self) -> int:
        """Vector dimensionality returned by embed()."""

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed a sequence of texts into unit-length or raw float vectors."""


class FakeEmbeddingProvider:
    """Deterministic hash-based embedding provider for offline unit tests."""

    def __init__(self, *, dimensions: int = 8, model: str = "fake-embed") -> None:
        self._dimensions = dimensions
        self._model = model

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            raw = [
                ((digest[i % len(digest)] / 255.0) * 2.0) - 1.0
                for i in range(self._dimensions)
            ]
            norm = math.sqrt(sum(v * v for v in raw)) or 1.0
            vectors.append([v / norm for v in raw])
        return vectors


__all__ = ["EmbeddingProvider", "FakeEmbeddingProvider"]
