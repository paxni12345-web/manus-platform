"""OpenAI-compatible /v1/embeddings provider over httpx.

Callers: MemoryService, embedding factory, and unit tests.
Constraints: Supports custom base_url and injected httpx.AsyncClient.
"""

from __future__ import annotations

from collections.abc import Sequence

import httpx


class OpenAICompatEmbeddingProvider:
    """OpenAI-compatible embeddings HTTP client."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "text-embedding-3-small",
        dimensions: int = 1536,
        base_url: str = "https://api.openai.com/v1",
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
        url = f"{self._base_url}/embeddings"
        payload = {"model": self._model, "input": list(texts)}
        headers = {"Authorization": f"Bearer {self._api_key}"}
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
        items = sorted(data.get("data", []), key=lambda item: int(item.get("index", 0)))
        return [[float(x) for x in item["embedding"]] for item in items]


__all__ = ["OpenAICompatEmbeddingProvider"]
