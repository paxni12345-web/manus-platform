"""Unit tests for EmbeddingBatcher."""

from __future__ import annotations

from collections.abc import Sequence

from packages.memory.embeddings.batcher import EmbeddingBatcher


class _FlakyProvider:
    model_name = "flaky"
    dimensions = 1

    def __init__(self) -> None:
        self.attempts = 0

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.attempts += 1
        if self.attempts == 1:
            raise RuntimeError("transient error")
        return [[float(len(t))] for t in texts]


async def test_embedding_batcher_splits_and_retries() -> None:
    provider = _FlakyProvider()
    batcher = EmbeddingBatcher(provider, batch_size=2, max_retries=1, base_delay_s=0.0)
    vecs = await batcher.embed(["a", "bb", "ccc"])
    assert vecs == [[1.0], [2.0], [3.0]]
    assert provider.attempts == 3
