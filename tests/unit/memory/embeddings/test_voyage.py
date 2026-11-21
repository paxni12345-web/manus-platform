"""Unit tests for VoyageEmbeddingProvider with respx."""

from __future__ import annotations

import httpx
import respx

from packages.memory.embeddings.voyage import VoyageEmbeddingProvider


@respx.mock
async def test_voyage_embedding_provider_sorts_by_index() -> None:
    respx.post("https://api.voyageai.com/v1/embeddings").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {"index": 1, "embedding": [0.5, 0.6]},
                    {"index": 0, "embedding": [0.1, 0.2]},
                ]
            },
        )
    )
    async with httpx.AsyncClient() as client:
        provider = VoyageEmbeddingProvider(api_key="test-key", client=client)
        vecs = await provider.embed(["first", "second"])
    assert vecs == [[0.1, 0.2], [0.5, 0.6]]
