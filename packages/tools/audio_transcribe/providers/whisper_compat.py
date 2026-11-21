"""Server-side Whisper-compatible STT provider (OpenAI / Groq) using httpx.

Callers: packages/tools/audio_transcribe/tool.py.
Constraints: Posts multipart audio to /audio/transcriptions with verbose_json.
"""

from __future__ import annotations

from typing import Any

import httpx

from packages.tools.audio_transcribe.providers.base import (
    SttProviderError,
    TranscriptResult,
    TranscriptSegment,
)


class WhisperCompatProvider:
    """OpenAI/Groq Whisper-compatible /audio/transcriptions REST client."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        model: str = "whisper-1",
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
        """Transcribe audio_bytes via Whisper-compatible /audio/transcriptions."""
        url = f"{self._base_url}/audio/transcriptions"
        data: dict[str, Any] = {
            "model": self._model,
            "response_format": "verbose_json",
        }
        if lang:
            data["language"] = lang

        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {self._api_key}"},
                data=data,
                files={"file": ("audio.wav", audio_bytes, mime)},
            )

        if resp.status_code >= 400:
            retryable = resp.status_code == 429 or resp.status_code >= 500
            raise SttProviderError(
                f"Whisper STT error ({resp.status_code})",
                status_code=resp.status_code,
                retryable=retryable,
            )

        body = resp.json()
        segments = [
            TranscriptSegment(
                start_s=float(seg.get("start", 0.0)),
                end_s=float(seg.get("end", 0.0)),
                text=str(seg.get("text", "")).strip(),
                speaker=seg.get("speaker") if diarize else None,
            )
            for seg in body.get("segments", [])
        ]
        text = str(body.get("text", "")).strip()
        if not text and segments:
            text = " ".join(s.text for s in segments)
        return TranscriptResult(
            text=text,
            segments=segments,
            language=body.get("language", lang),
        )
