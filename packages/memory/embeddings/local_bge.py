"""Optional local BGE-M3 embedding provider with deterministic offline fallback.

Callers: MemoryService and embedding unit tests.
Constraints: Uses injected encode_fn when provided; never downloads models in tests.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Callable, Sequence


def _hash_encode(text: str, dims: int) -> list[float]:
    digest = hashlib.blake2b(text.encode("utf-8"), digest_size=64).digest()
    raw = [((digest[i % len(digest)] / 255.0) * 2.0) - 1.0 for i in range(dims)]
    norm = math.sqrt(sum(v * v for v in raw)) or 1.0
    return [v / norm for v in raw]


class LocalBgeEmbeddingProvider:
    """Local BGE embedding provider delegating to an optional encoder callable."""

    def __init__(
        self,
        *,
        model: str = "BAAI/bge-m3",
        dimensions: int = 1024,
        encode_fn: Callable[[Sequence[str]], list[list[float]]] | None = None,
    ) -> None:
        self._model = model
        self._dimensions = dimensions
        self._encode_fn = encode_fn

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        if self._encode_fn is not None:
            return self._encode_fn(texts)
        return [_hash_encode(t, self._dimensions) for t in texts]


__all__ = ["LocalBgeEmbeddingProvider"]
