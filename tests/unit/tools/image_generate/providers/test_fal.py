"""Unit tests for packages/tools/image_generate/providers/fal.py."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.tools.image_generate.providers.fal import FalImageProvider


@pytest.mark.asyncio
@respx.mock
async def test_fal_image_provider_respx_mock() -> None:
    provider = FalImageProvider(api_key="test-key")
    respx.post("https://fal.run/fal-ai/flux/schnell").mock(
        return_value=httpx.Response(
            200,
            json={
                "images": [
                    {"url": "https://cdn.fal.ai/out.png", "content_type": "image/png"}
                ]
            },
        )
    )
    respx.get("https://cdn.fal.ai/out.png").mock(
        return_value=httpx.Response(200, content=b"\x89PNG-FAL")
    )
    imgs = await provider.generate("mountain")
    assert len(imgs) == 1
    assert imgs[0].data == b"\x89PNG-FAL"
