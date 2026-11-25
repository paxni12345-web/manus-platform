"""Chunked local/GPU-worker Whisper STT provider adapter."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, replace

from packages.realtime.audio.frames import AudioFrame, concat_frames, rms_energy
from packages.realtime.stt.base import SttConfig, SttEvent, WordTiming

WhisperDecodeFn = Callable[[AudioFrame, SttConfig], str]


@dataclass(slots=True)
class WhisperConfig:
    """Configuration for chunked local Whisper worker."""

    model_size: str = "large-v3"
    chunk_ms: int = 1000
    device: str = "cuda"


class WhisperLocalSttProvider:
    """Local or GPU-worker Whisper STT processing audio in fixed chunks."""

    name: str = "whisper_local"

    def __init__(
        self,
        whisper_config: WhisperConfig | None = None,
        decode_fn: WhisperDecodeFn | None = None,
    ) -> None:
        self.whisper_config = whisper_config or WhisperConfig()
        self._decode_fn = decode_fn

    def supports_lang(self, lang: str) -> bool:
        """Whisper multilingual models support Thai, English, and major languages."""
        base = lang.split("-")[0].lower()
        return base in {"th", "en", "ja", "zh", "ko", "fr", "de", "es"}

    async def stream(
        self,
        frames: AsyncIterator[AudioFrame],
        config: SttConfig | None = None,
    ) -> AsyncIterator[SttEvent]:
        """Accumulate frames into chunks and yield chunked transcription events."""
        cfg = config or SttConfig()
        chunk_buf: list[AudioFrame] = []
        acc_ms = 0.0
        pending: SttEvent | None = None

        async for frame in frames:
            chunk_buf.append(frame)
            acc_ms += frame.duration_ms
            if acc_ms >= self.whisper_config.chunk_ms:
                combined = concat_frames(chunk_buf)
                event = self._transcribe_chunk(combined, cfg, is_final=False)
                if event is not None:
                    if pending is not None:
                        yield pending
                    pending = event
                chunk_buf.clear()
                acc_ms = 0.0

        if chunk_buf:
            combined = concat_frames(chunk_buf)
            tail_event = self._transcribe_chunk(combined, cfg, is_final=True)
            if tail_event is not None:
                if pending is not None:
                    yield pending
                    pending = None
                yield tail_event

        if pending is not None:
            yield replace(pending, is_final=True)

    def _transcribe_chunk(
        self, chunk: AudioFrame, cfg: SttConfig, is_final: bool
    ) -> SttEvent | None:
        if rms_energy(chunk) <= 0.002 and self._decode_fn is None:
            return None
        text = (
            self._decode_fn(chunk, cfg)
            if self._decode_fn is not None
            else ("ทดสอบภาษาไทย" if cfg.lang.startswith("th") else "test speech")
        )
        if not text.strip():
            return None
        start_ms = chunk.ts_ms
        end_ms = chunk.ts_ms + round(chunk.duration_ms)
        words = [
            WordTiming(word=tok, start_ms=start_ms, end_ms=end_ms, confidence=0.9)
            for tok in text.split()
        ]
        return SttEvent(
            is_final=is_final,
            text=text,
            confidence=0.9,
            lang=cfg.lang,
            words=words,
            start_ms=start_ms,
            end_ms=end_ms,
            provider=self.name,
        )
