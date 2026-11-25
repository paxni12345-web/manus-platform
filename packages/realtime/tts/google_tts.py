"""Google Cloud Text-to-Speech streaming adapter."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable

from packages.realtime.audio.frames import AudioFrame
from packages.realtime.tts.base import TtsConfig, synthesize_tone_frames

GoogleSynthFn = Callable[[str, str, str, TtsConfig], list[AudioFrame]]


class GoogleTtsProvider:
    """Google Cloud Text-to-Speech adapter."""

    name: str = "google_tts"

    def __init__(
        self,
        project_id: str = "manus-realtime",
        synth_fn: GoogleSynthFn | None = None,
    ) -> None:
        self.project_id = project_id
        self._synth_fn = synth_fn

    def supports_lang(self, lang: str) -> bool:
        """Return True for supported Google TTS languages."""
        return lang.split("-")[0].lower() in {"th", "en", "ja", "zh", "ko", "vi"}

    async def synth_stream(
        self,
        text: str,
        voice: str | None = None,
        style: str = "neutral",
        config: TtsConfig | None = None,
    ) -> AsyncIterator[AudioFrame]:
        """Stream synthesized audio frames from Google TTS."""
        cfg = config or TtsConfig()
        resolved_voice = voice or cfg.voice
        frames = (
            self._synth_fn(text, resolved_voice, style, cfg)
            if self._synth_fn is not None
            else synthesize_tone_frames(text, sample_rate=cfg.sample_rate)
        )
        for frame in frames:
            yield frame
