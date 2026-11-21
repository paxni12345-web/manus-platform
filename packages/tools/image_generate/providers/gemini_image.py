"""Server-side Gemini image generation provider using httpx.

Callers: packages/tools/image_generate/tool.py.
Constraints: Maps HTTP 429/5xx to retryable ImageProviderError; 4xx to non-retryable.
"""

from __future__ import annotations

import base64
from typing import Any

import httpx

from packages.tools.image_generate.providers.base import (
    GeneratedImage,
    ImageProviderError,
)


class GeminiImageProvider:
    """Gemini Imagen / generateImages REST client."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        model: str = "imagen-3.0-generate-002",
        timeout_s: float = 60.0,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout_s = timeout_s

    async def generate(
        self,
        prompt: str,
        *,
        size: str = "1024x1024",
        n: int = 1,
        style: str | None = None,
    ) -> list[GeneratedImage]:
        """Call Gemini image generation endpoint and decode base64 predictions."""
        url = f"{self._base_url}/models/{self._model}:predict"
        full_prompt = f"{prompt} ({style})" if style else prompt
        payload: dict[str, Any] = {
            "instances": [{"prompt": full_prompt}],
            "parameters": {"sampleCount": n, "aspectRatio": size},
        }
        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            resp = await client.post(
                url,
                headers={"x-goog-api-key": self._api_key},
                json=payload,
            )

        if resp.status_code >= 400:
            retryable = resp.status_code == 429 or resp.status_code >= 500
            raise ImageProviderError(
                f"Gemini image API error ({resp.status_code})",
                status_code=resp.status_code,
                retryable=retryable,
            )

        data = resp.json()
        images: list[GeneratedImage] = []
        for pred in data.get("predictions", []):
            b64 = pred.get("bytesBase64Encoded")
            if isinstance(b64, str) and b64:
                images.append(
                    GeneratedImage(
                        data=base64.b64decode(b64),
                        mime=str(pred.get("mimeType", "image/png")),
                    )
                )
        if not images:
            raise ImageProviderError("Gemini image API returned no images")
        return images
