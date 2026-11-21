"""Server-side Gemini STT provider using httpx.

Callers: packages/tools/audio_transcribe/tool.py.
Constraints: Sends inline audio bytes to Gemini generateContent and parses JSON.
"""

from __future__ import annotations

import base64
from typing import Any

import httpx

from packages.tools.audio_transcribe.providers.base import (
    SttProviderError,
    TranscriptResult,
    TranscriptSegment,
)


class GeminiSttProvider:
    """Gemini Speech-to-Text REST client."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        model: str = "gemini-2.5-flash",
        timeout_s: float = 120.0,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout_s = timeout_s

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        mime: str = "audio/wav",
        lang: str | None = None,
        diarize: bool = False,
    ) -> TranscriptResult:
        """Transcribe audio_bytes via Gemini generateContent."""
        url = f"{self._base_url}/models/{self._model}:generateContent"
        prompt = "Transcribe the audio accurately."
        if lang:
            prompt += f" Language: {lang}."
        if diarize:
            prompt += " Include speaker labels."

        payload: dict[str, Any] = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                            "inlineData": {
                                "mimeType": mime,
                                "data": base64.b64encode(audio_bytes).decode("ascii"),
                            }
                        },
                    ]
                }
            ]
        }
        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            resp = await client.post(
                url,
                headers={"x-goog-api-key": self._api_key},
                json=payload,
            )

        if resp.status_code >= 400:
            retryable = resp.status_code == 429 or resp.status_code >= 500
            raise SttProviderError(
                f"Gemini STT error ({resp.status_code})",
                status_code=resp.status_code,
                retryable=retryable,
            )

        body = resp.json()
        candidates = body.get("candidates", [])
        text = ""
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            text = " ".join(str(p.get("text", "")) for p in parts).strip()
        segments = (
            [TranscriptSegment(start_s=0.0, end_s=0.0, text=text)] if text else []
        )
        return TranscriptResult(text=text, segments=segments, language=lang)
