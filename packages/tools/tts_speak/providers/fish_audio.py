"""Server-side Fish Audio TTS provider (Thai/English) using httpx.

Callers: packages/tools/tts_speak/tool.py.
Constraints: Posts JSON to /v1/tts and returns MP3/WAV audio bytes.
"""

from __future__ import annotations

from typing import Any

import httpx

from packages.tools.tts_speak.providers.base import (
    SynthesizedAudio,
    TtsProviderError,
)


class FishAudioTtsProvider:
    """Fish Audio REST TTS client."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.fish.audio/v1",
        default_voice: str = "thai-default",
        timeout_s: float = 60.0,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._default_voice = default_voice
        self._timeout_s = timeout_s

    async def synthesize(
        self,
        text: str,
        *,
        voice: str | None = None,
        lang: str = "th",
    ) -> SynthesizedAudio:
        """Synthesize text via Fish Audio /tts endpoint."""
        url = f"{self._base_url}/tts"
        payload: dict[str, Any] = {
            "text": text,
            "reference_id": voice or self._default_voice,
            "format": "mp3",
            "language": lang,
        }
        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {self._api_key}"},
                json=payload,
            )

        if resp.status_code >= 400:
            retryable = resp.status_code == 429 or resp.status_code >= 500
            raise TtsProviderError(
                f"Fish Audio TTS error ({resp.status_code})",
                status_code=resp.status_code,
                retryable=retryable,
            )

        return SynthesizedAudio(
            data=resp.content,
            mime=resp.headers.get("content-type", "audio/mpeg"),
        )
