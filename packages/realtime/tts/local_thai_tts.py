"""Self-hosted open-model Thai TTS adapter."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable

from packages.realtime.audio.frames import AudioFrame
from packages.realtime.tts.base import TtsConfig, synthesize_tone_frames
from packages.realtime.tts.text_prep import prepare_tts_text

LocalThaiSynthFn = Callable[[str, str, str, TtsConfig], list[AudioFrame]]


class LocalThaiTtsProvider:
    """Self-hosted open-weight Thai TTS provider (e.g. VITS/MMS-TTS Thai)."""

    name: str = "local_thai_tts"

    def __init__(
        self,
        model_name: str = "facebook/mms-tts-tha",
        synth_fn: LocalThaiSynthFn | None = None,
    ) -> None:
        self.model_name = model_name
        self._synth_fn = synth_fn

    def supports_lang(self, lang: str) -> bool:
        """Return True for Thai and English."""
        return lang.split("-")[0].lower() in {"th", "en"}

    async def synth_stream(
        self,
        text: str,
        voice: str | None = None,
        style: str = "neutral",
        config: TtsConfig | None = None,
    ) -> AsyncIterator[AudioFrame]:
        """Normalize Thai text and stream synthesized AudioFrames."""
        cfg = config or TtsConfig(lang="th", voice="thai-open-female-1")
        normalized = prepare_tts_text(text, lang=cfg.lang)
        resolved_voice = voice or cfg.voice
        frames = (
            self._synth_fn(normalized, resolved_voice, style, cfg)
            if self._synth_fn is not None
            else synthesize_tone_frames(normalized, sample_rate=cfg.sample_rate)
        )
        for frame in frames:
            yield frame
