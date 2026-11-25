"""Unit tests for VoiceSessionService duplex flow and barge-in."""

from __future__ import annotations

from collections.abc import AsyncIterator

from packages.contracts.realtime import RecordingConsentStatus, VoiceSessionSpec
from packages.realtime.audio.frames import AudioFrame
from packages.realtime.stt.base import SttConfig, SttEvent
from packages.realtime.tts.base import TtsConfig, synthesize_tone_frames
from packages.realtime.voice.session import VoiceSessionService


class _MockStt:
    name = "mock_stt"

    def supports_lang(self, lang: str) -> bool:
        return True

    async def stream(
        self, frames: AsyncIterator[AudioFrame], config: SttConfig | None = None
    ) -> AsyncIterator[SttEvent]:
        async for _ in frames:
            pass
        yield SttEvent(
            is_final=True,
            text="สวัสดีช่วยสรุปข่าวหน่อย",
            confidence=0.95,
            lang="th",
            start_ms=0,
            end_ms=400,
            provider="mock_stt",
        )


class _MockTts:
    name = "mock_tts"

    def supports_lang(self, lang: str) -> bool:
        return True

    async def synth_stream(
        self,
        text: str,
        voice: str | None = None,
        style: str = "neutral",
        config: TtsConfig | None = None,
    ) -> AsyncIterator[AudioFrame]:
        for frame in synthesize_tone_frames(text * 4):
            yield frame


async def _dummy_audio() -> AsyncIterator[AudioFrame]:
    yield AudioFrame(pcm=b"\x01\x00" * 160, sample_rate=16000)


async def test_voice_session_barge_in_stops_under_300ms() -> None:
    spec = VoiceSessionSpec(
        task_id="task-1",
        user_id="user-1",
        consent=RecordingConsentStatus.granted,
        ai_disclosure_acknowledged=True,
    )

    async def agent_fn(text: str, s: VoiceSessionSpec) -> str:
        return "นี่คือสรุปข่าวประจำวัน"

    service = VoiceSessionService(
        spec=spec, stt=_MockStt(), tts=_MockTts(), agent_fn=agent_fn
    )
    result = await service.process_turn(_dummy_audio(), barge_in_on_frame_index=1)
    assert result.barge_in_triggered is True
    assert result.barge_in_stop_ms is not None
    assert result.barge_in_stop_ms < 300.0
    assert len(result.audio_frames) == 1
