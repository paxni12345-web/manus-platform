"""Unit tests for packages/tools/tts_speak/providers/fish_audio.py."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.tools.tts_speak.providers.fish_audio import FishAudioTtsProvider


@pytest.mark.asyncio
@respx.mock
async def test_fish_audio_tts_provider_respx_mock() -> None:
    provider = FishAudioTtsProvider(api_key="test-key")
    respx.post("https://api.fish.audio/v1/tts").mock(
        return_value=httpx.Response(
            200,
            content=b"ID3-MP3-DATA",
            headers={"content-type": "audio/mpeg"},
        )
    )
    audio = await provider.synthesize("สวัสดี", lang="th")
    assert audio.data == b"ID3-MP3-DATA"
    assert audio.mime == "audio/mpeg"
