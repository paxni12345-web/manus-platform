"""Unit tests for packages/tools/image_generate/providers/openai_image.py."""

from __future__ import annotations

import base64

import httpx
import pytest
import respx

from packages.tools.image_generate.providers.openai_image import OpenAIImageProvider


@pytest.mark.asyncio
@respx.mock
async def test_openai_image_provider_respx_mock() -> None:
    provider = OpenAIImageProvider(api_key="test-key")
    b64 = base64.b64encode(b"\x89PNG-OAI").decode("ascii")
    respx.post("https://api.openai.com/v1/images/generations").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"b64_json": b64, "revised_prompt": "a cute cat"}]},
        )
    )
    imgs = await provider.generate("a cat", n=1)
    assert len(imgs) == 1
    assert imgs[0].data == b"\x89PNG-OAI"
    assert imgs[0].revised_prompt == "a cute cat"
