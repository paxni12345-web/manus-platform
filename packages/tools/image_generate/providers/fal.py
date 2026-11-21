"""Server-side fal.ai image generation provider using httpx.

Callers: packages/tools/image_generate/tool.py.
Constraints: Calls fal.run endpoint and downloads/decodes returned image data.
"""

from __future__ import annotations

import base64
from typing import Any

import httpx

from packages.tools.image_generate.providers.base import (
    GeneratedImage,
    ImageProviderError,
)


class FalImageProvider:
    """fal.ai synchronous REST client."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://fal.run",
        model: str = "fal-ai/flux/schnell",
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
        """Call fal.ai model endpoint and return decoded GeneratedImage items."""
        url = f"{self._base_url}/{self._model}"
        full_prompt = f"{prompt} ({style})" if style else prompt
        payload: dict[str, Any] = {
            "prompt": full_prompt,
            "num_images": n,
            "image_size": size,
        }
        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Key {self._api_key}"},
                json=payload,
            )
            if resp.status_code >= 400:
                retryable = resp.status_code == 429 or resp.status_code >= 500
                raise ImageProviderError(
                    f"fal.ai API error ({resp.status_code})",
                    status_code=resp.status_code,
                    retryable=retryable,
                )

            body = resp.json()
            images: list[GeneratedImage] = []
            for item in body.get("images", []):
                b64 = item.get("b64_json")
                if isinstance(b64, str) and b64:
                    images.append(GeneratedImage(data=base64.b64decode(b64)))
                    continue
                img_url = item.get("url")
                if isinstance(img_url, str) and img_url:
                    img_resp = await client.get(img_url)
                    if img_resp.status_code == 200:
                        images.append(
                            GeneratedImage(
                                data=img_resp.content,
                                mime=str(item.get("content_type", "image/png")),
                            )
                        )
        if not images:
            raise ImageProviderError("fal.ai API returned no images")
        return images
