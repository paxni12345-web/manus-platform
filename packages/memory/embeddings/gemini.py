"""Google Gemini text-embedding-004 provider over httpx.

Callers: MemoryService, embedding factory, and unit tests.
Constraints: Uses SecretStr/str API key; supports injected httpx.AsyncClient.
"""

from __future__ import annotations

from collections.abc import Sequence

import httpx


class GeminiEmbeddingProvider:
    """Gemini batchEmbedContents HTTP client implementing EmbeddingProvider."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "text-embedding-004",
        dimensions: int = 768,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        client: httpx.AsyncClient | None = None,
        timeout_s: float = 15.0,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._dimensions = dimensions
        self._base_url = base_url.rstrip("/")
        self._client = client
        self._timeout_s = timeout_s

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        url = f"{self._base_url}/models/{self._model}:batchEmbedContents"
        payload = {
            "requests": [
                {
                    "model": f"models/{self._model}",
                    "content": {"parts": [{"text": t}]},
                }
                for t in texts
            ]
        }
        headers = {"x-goog-api-key": self._api_key}
        if self._client is not None:
            resp = await self._client.post(
                url, json=payload, headers=headers, timeout=self._timeout_s
            )
            resp.raise_for_status()
            data = resp.json()
        else:
            async with httpx.AsyncClient(timeout=self._timeout_s) as client:
                resp = await client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
        return [
            [float(x) for x in item["values"]] for item in data.get("embeddings", [])
        ]


__all__ = ["GeminiEmbeddingProvider"]
