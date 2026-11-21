"""Unit tests for packages/tools/audio_transcribe/providers/gemini_stt.py."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.tools.audio_transcribe.providers.gemini_stt import GeminiSttProvider


@pytest.mark.asyncio
@respx.mock
async def test_gemini_stt_provider_respx_mock() -> None:
    provider = GeminiSttProvider(api_key="test-key")
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    respx.post(url).mock(
        return_value=httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "สวัสดีครับ"}]}}]},
        )
    )
    res = await provider.transcribe(b"WAV", lang="th")
    assert res.text == "สวัสดีครับ"
    assert res.language == "th"
