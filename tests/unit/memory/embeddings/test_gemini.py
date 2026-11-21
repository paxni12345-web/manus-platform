"""Unit tests for GeminiEmbeddingProvider with respx."""

from __future__ import annotations

import httpx
import respx

from packages.memory.embeddings.gemini import GeminiEmbeddingProvider


@respx.mock
async def test_gemini_embedding_provider_parses_vectors() -> None:
    route = respx.post(
        "https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:batchEmbedContents"
    ).mock(
        return_value=httpx.Response(
            200,
            json={"embeddings": [{"values": [0.1, 0.2]}, {"values": [0.3, 0.4]}]},
        )
    )
    async with httpx.AsyncClient() as client:
        provider = GeminiEmbeddingProvider(api_key="test-key", client=client)
        vecs = await provider.embed(["a", "b"])
    assert route.called
    assert vecs == [[0.1, 0.2], [0.3, 0.4]]
