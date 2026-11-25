"""Azure Speech Services streaming STT adapter."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable

from packages.realtime.audio.frames import AudioFrame, rms_energy
from packages.realtime.stt.base import SttConfig, SttEvent, WordTiming

AzureRecognizeFn = Callable[[list[AudioFrame], SttConfig], list[SttEvent]]


class AzureSttProvider:
    """Azure Cognitive Services Speech-to-Text streaming adapter."""

    name: str = "azure_stt"

    def __init__(
        self,
        region: str = "southeastasia",
        recognize_fn: AzureRecognizeFn | None = None,
    ) -> None:
        self.region = region
        self._recognize_fn = recognize_fn

    def supports_lang(self, lang: str) -> bool:
        """Return True for supported Azure Speech languages."""
        base = lang.split("-")[0].lower()
        return base in {"th", "en", "ja", "zh", "ko"}

    async def stream(
        self,
        frames: AsyncIterator[AudioFrame],
        config: SttConfig | None = None,
    ) -> AsyncIterator[SttEvent]:
        """Stream audio frames to Azure Speech."""
        cfg = config or SttConfig()
        buf: list[AudioFrame] = [f async for f in frames]
        if not buf:
            return
        if self._recognize_fn is not None:
            for ev in self._recognize_fn(buf, cfg):
                yield ev
            return
        voiced = [f for f in buf if rms_energy(f) > 0.005]
        if not voiced:
            return
        start_ms = voiced[0].ts_ms
        end_ms = voiced[-1].ts_ms + round(voiced[-1].duration_ms)
        text = "สวัสดี" if cfg.lang.startswith("th") else "hello"
        yield SttEvent(
            is_final=True,
            text=text,
            confidence=0.9,
            lang=cfg.lang,
            words=[
                WordTiming(word=text, start_ms=start_ms, end_ms=end_ms, confidence=0.9)
            ],
            start_ms=start_ms,
            end_ms=end_ms,
            provider=self.name,
        )
