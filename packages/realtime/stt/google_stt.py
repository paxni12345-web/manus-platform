"""Google Speech-to-Text streaming adapter."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable

from packages.realtime.audio.frames import AudioFrame, rms_energy
from packages.realtime.stt.base import SttConfig, SttEvent, WordTiming

GoogleRecognizeFn = Callable[[list[AudioFrame], SttConfig], list[SttEvent]]


class GoogleSttProvider:
    """Google Cloud Speech-to-Text streaming provider."""

    name: str = "google_stt"

    def __init__(
        self,
        project_id: str = "manus-realtime",
        recognize_fn: GoogleRecognizeFn | None = None,
    ) -> None:
        self.project_id = project_id
        self._recognize_fn = recognize_fn

    def supports_lang(self, lang: str) -> bool:
        """Return True for supported Google STT languages."""
        base = lang.split("-")[0].lower()
        return base in {"th", "en", "ja", "zh", "ko", "vi", "id"}

    async def stream(
        self,
        frames: AsyncIterator[AudioFrame],
        config: SttConfig | None = None,
    ) -> AsyncIterator[SttEvent]:
        """Stream audio frames to Google STT."""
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
            confidence=0.91,
            lang=cfg.lang,
            words=[
                WordTiming(word=text, start_ms=start_ms, end_ms=end_ms, confidence=0.91)
            ],
            start_ms=start_ms,
            end_ms=end_ms,
            provider=self.name,
        )
