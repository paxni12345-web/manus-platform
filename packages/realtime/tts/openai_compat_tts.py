"""OpenAI-compatible /v1/audio/speech TTS adapter."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable

from packages.realtime.audio.frames import AudioFrame
from packages.realtime.tts.base import TtsConfig, synthesize_tone_frames

OpenAiSynthFn = Callable[[str, str, str, TtsConfig], list[AudioFrame]]


class OpenAiCompatTtsProvider:
    """OpenAI-compatible TTS endpoint adapter."""

    name: str = "openai_compat_tts"

    def __init__(
        self,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini-tts",
        synth_fn: OpenAiSynthFn | None = None,
    ) -> None:
        self.base_url = base_url
        self.model = model
        self._synth_fn = synth_fn

    def supports_lang(self, lang: str) -> bool:
        """Return True for supported languages."""
        return lang.split("-")[0].lower() in {"th", "en", "ja", "zh", "ko", "fr", "es"}

    async def synth_stream(
        self,
        text: str,
        voice: str | None = None,
        style: str = "neutral",
        config: TtsConfig | None = None,
    ) -> AsyncIterator[AudioFrame]:
        """Stream synthesized audio frames from OpenAI-compatible TTS."""
        cfg = config or TtsConfig(voice="alloy")
        resolved_voice = voice or cfg.voice
        frames = (
            self._synth_fn(text, resolved_voice, style, cfg)
            if self._synth_fn is not None
            else synthesize_tone_frames(text, sample_rate=cfg.sample_rate)
        )
        for frame in frames:
            yield frame
