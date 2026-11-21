"""Unit tests for OpenAICompatEmbeddingProvider with respx."""

from __future__ import annotations

import httpx
import respx

from packages.memory.embeddings.openai_compat import OpenAICompatEmbeddingProvider


@respx.mock
async def test_openai_compat_embedding_provider_returns_vectors() -> None:
    respx.post("https://api.openai.com/v1/embeddings").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"index": 0, "embedding": [0.7, 0.8]}]},
        )
    )
    async with httpx.AsyncClient() as client:
        provider = OpenAICompatEmbeddingProvider(api_key="test-key", client=client)
        vecs = await provider.embed(["hello"])
    assert vecs == [[0.7, 0.8]]
