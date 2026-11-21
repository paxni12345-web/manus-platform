"""Server-side OpenAI-compatible image generation provider using httpx.

Callers: packages/tools/image_generate/tool.py.
Constraints: Calls /images/generations with b64_json response format.
"""

from __future__ import annotations

import base64
from typing import Any

import httpx

from packages.tools.image_generate.providers.base import (
    GeneratedImage,
    ImageProviderError,
)


class OpenAIImageProvider:
    """OpenAI-compatible /images/generations REST client."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-image-1",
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
        """Call /images/generations and decode b64_json results."""
        url = f"{self._base_url}/images/generations"
        payload: dict[str, Any] = {
            "model": self._model,
            "prompt": prompt,
            "size": size,
            "n": n,
            "response_format": "b64_json",
        }
        if style:
            payload["style"] = style

        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {self._api_key}"},
                json=payload,
            )

        if resp.status_code >= 400:
            retryable = resp.status_code == 429 or resp.status_code >= 500
            raise ImageProviderError(
                f"OpenAI image API error ({resp.status_code})",
                status_code=resp.status_code,
                retryable=retryable,
            )

        body = resp.json()
        images: list[GeneratedImage] = []
        for item in body.get("data", []):
            b64 = item.get("b64_json")
            if isinstance(b64, str) and b64:
                images.append(
                    GeneratedImage(
                        data=base64.b64decode(b64),
                        mime="image/png",
                        revised_prompt=item.get("revised_prompt"),
                    )
                )
        if not images:
            raise ImageProviderError("OpenAI image API returned no images")
        return images
