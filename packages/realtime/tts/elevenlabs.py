"""ElevenLabs streaming TTS provider adapter."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable

from packages.realtime.audio.frames import AudioFrame
from packages.realtime.tts.base import TtsConfig, synthesize_tone_frames

ElevenLabsSynthFn = Callable[[str, str, str, TtsConfig], list[AudioFrame]]


class ElevenLabsTtsProvider:
    """ElevenLabs multilingual streaming TTS adapter."""

    name: str = "elevenlabs"

    def __init__(
        self,
        model_id: str = "eleven_multilingual_v2",
        synth_fn: ElevenLabsSynthFn | None = None,
    ) -> None:
        self.model_id = model_id
        self._synth_fn = synth_fn

    def supports_lang(self, lang: str) -> bool:
        """Return True for supported ElevenLabs languages."""
        return lang.split("-")[0].lower() in {"th", "en", "ja", "zh", "ko", "fr", "de"}

    async def synth_stream(
        self,
        text: str,
        voice: str | None = None,
        style: str = "neutral",
        config: TtsConfig | None = None,
    ) -> AsyncIterator[AudioFrame]:
        """Stream synthesized audio frames from ElevenLabs."""
        cfg = config or TtsConfig()
        resolved_voice = voice or cfg.voice
        frames = (
            self._synth_fn(text, resolved_voice, style, cfg)
            if self._synth_fn is not None
            else synthesize_tone_frames(text, sample_rate=cfg.sample_rate)
        )
        for frame in frames:
            yield frame
