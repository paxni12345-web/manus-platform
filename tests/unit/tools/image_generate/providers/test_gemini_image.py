"""Unit tests for packages/tools/image_generate/providers/gemini_image.py."""

from __future__ import annotations

import base64

import httpx
import pytest
import respx

from packages.tools.image_generate.providers.base import ImageProviderError
from packages.tools.image_generate.providers.gemini_image import GeminiImageProvider


@pytest.mark.asyncio
@respx.mock
async def test_gemini_image_provider_success_and_error_mapping() -> None:
    provider = GeminiImageProvider(api_key="test-key")
    url = "https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict"
    b64 = base64.b64encode(b"\x89PNG-IMG").decode("ascii")
    respx.post(url).mock(
        return_value=httpx.Response(
            200,
            json={
                "predictions": [{"bytesBase64Encoded": b64, "mimeType": "image/png"}]
            },
        )
    )
    imgs = await provider.generate("a cat")
    assert len(imgs) == 1
    assert imgs[0].data == b"\x89PNG-IMG"

    respx.post(url).mock(return_value=httpx.Response(429, json={"error": "rate"}))
    with pytest.raises(ImageProviderError) as exc_info:
        await provider.generate("a cat")
    assert exc_info.value.status_code == 429
    assert exc_info.value.retryable is True
