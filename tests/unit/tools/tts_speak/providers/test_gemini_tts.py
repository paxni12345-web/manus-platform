"""Unit tests for packages/tools/tts_speak/providers/gemini_tts.py."""

from __future__ import annotations

import base64

import httpx
import pytest
import respx

from packages.tools.tts_speak.providers.gemini_tts import GeminiTtsProvider


@pytest.mark.asyncio
@respx.mock
async def test_gemini_tts_provider_respx_mock() -> None:
    provider = GeminiTtsProvider(api_key="test-key")
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent"
    b64 = base64.b64encode(b"RIFF-WAV").decode("ascii")
    respx.post(url).mock(
        return_value=httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"inlineData": {"mimeType": "audio/wav", "data": b64}}
                            ]
                        }
                    }
                ]
            },
        )
    )
    audio = await provider.synthesize("Hello", lang="en")
    assert audio.data == b"RIFF-WAV"
    assert audio.mime == "audio/wav"
