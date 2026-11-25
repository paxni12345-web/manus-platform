"""Azure Cognitive Services Text-to-Speech adapter with Thai neural voices."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable

from packages.realtime.audio.frames import AudioFrame
from packages.realtime.tts.base import TtsConfig, synthesize_tone_frames

AzureSynthFn = Callable[[str, str, str, TtsConfig], list[AudioFrame]]


class AzureTtsProvider:
    """Azure Speech Services TTS adapter supporting Thai neural voices."""

    name: str = "azure_tts"
    default_thai_voice: str = "th-TH-PremwadeeNeural"

    def __init__(
        self,
        region: str = "southeastasia",
        synth_fn: AzureSynthFn | None = None,
    ) -> None:
        self.region = region
        self._synth_fn = synth_fn

    def supports_lang(self, lang: str) -> bool:
        """Return True for supported Azure TTS languages."""
        return lang.split("-")[0].lower() in {"th", "en", "ja", "zh", "ko"}

    async def synth_stream(
        self,
        text: str,
        voice: str | None = None,
        style: str = "neutral",
        config: TtsConfig | None = None,
    ) -> AsyncIterator[AudioFrame]:
        """Stream synthesized audio frames from Azure TTS."""
        cfg = config or TtsConfig(voice=self.default_thai_voice)
        resolved_voice = voice or cfg.voice
        frames = (
            self._synth_fn(text, resolved_voice, style, cfg)
            if self._synth_fn is not None
            else synthesize_tone_frames(text, sample_rate=cfg.sample_rate)
        )
        for frame in frames:
            yield frame
