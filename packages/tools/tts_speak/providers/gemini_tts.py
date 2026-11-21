"""Server-side Gemini TTS provider using httpx.

Callers: packages/tools/tts_speak/tool.py.
Constraints: Requests AUDIO responseModality and decodes inlineData base64 bytes.
"""

from __future__ import annotations

import base64
from typing import Any

import httpx

from packages.tools.tts_speak.providers.base import (
    SynthesizedAudio,
    TtsProviderError,
)


class GeminiTtsProvider:
    """Gemini TTS REST client."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        model: str = "gemini-2.5-flash-preview-tts",
        default_voice: str = "Kore",
        timeout_s: float = 60.0,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._default_voice = default_voice
        self._timeout_s = timeout_s

    async def synthesize(
        self,
        text: str,
        *,
        voice: str | None = None,
        lang: str = "th",
    ) -> SynthesizedAudio:
        """Synthesize text via Gemini generateContent with AUDIO modality."""
        url = f"{self._base_url}/models/{self._model}:generateContent"
        payload: dict[str, Any] = {
            "contents": [{"parts": [{"text": text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {
                            "voiceName": voice or self._default_voice
                        }
                    }
                },
            },
        }
        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            resp = await client.post(
                url,
                headers={"x-goog-api-key": self._api_key},
                json=payload,
            )

        if resp.status_code >= 400:
            retryable = resp.status_code == 429 or resp.status_code >= 500
            raise TtsProviderError(
                f"Gemini TTS error ({resp.status_code})",
                status_code=resp.status_code,
                retryable=retryable,
            )

        body = resp.json()
        for cand in body.get("candidates", []):
            for part in cand.get("content", {}).get("parts", []):
                inline = part.get("inlineData")
                if isinstance(inline, dict) and inline.get("data"):
                    return SynthesizedAudio(
                        data=base64.b64decode(inline["data"]),
                        mime=str(inline.get("mimeType", "audio/wav")),
                    )
        raise TtsProviderError("Gemini TTS returned no audio payload")
