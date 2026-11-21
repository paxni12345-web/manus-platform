"""Unit tests for LocalBgeEmbeddingProvider."""

from __future__ import annotations

from packages.memory.embeddings.local_bge import LocalBgeEmbeddingProvider


async def test_local_bge_fallback_and_custom_encoder() -> None:
    fallback = LocalBgeEmbeddingProvider(dimensions=16)
    vecs = await fallback.embed(["สวัสดี", "hello"])
    assert len(vecs) == 2
    assert len(vecs[0]) == 16

    custom = LocalBgeEmbeddingProvider(
        dimensions=2, encode_fn=lambda texts: [[1.0, 0.0] for _ in texts]
    )
    assert await custom.embed(["x"]) == [[1.0, 0.0]]
