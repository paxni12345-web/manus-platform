"""Unit tests for packages/tools/audio_transcribe/providers/whisper_compat.py."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.tools.audio_transcribe.providers.whisper_compat import (
    WhisperCompatProvider,
)


@pytest.mark.asyncio
@respx.mock
async def test_whisper_compat_provider_respx_mock() -> None:
    provider = WhisperCompatProvider(api_key="test-key")
    respx.post("https://api.openai.com/v1/audio/transcriptions").mock(
        return_value=httpx.Response(
            200,
            json={
                "text": "Hello world",
                "language": "en",
                "segments": [{"start": 0.0, "end": 1.2, "text": "Hello world"}],
            },
        )
    )
    res = await provider.transcribe(b"WAV", lang="en")
    assert res.text == "Hello world"
    assert len(res.segments) == 1
    assert res.segments[0].end_s == 1.2
