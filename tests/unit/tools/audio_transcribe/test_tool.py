"""Unit tests for packages/tools/audio_transcribe/tool.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.common import new_task_id
from packages.tools.audio_transcribe import AudioTranscribeArgs, AudioTranscribeTool
from packages.tools.audio_transcribe.providers.base import (
    TranscriptResult,
    TranscriptSegment,
)
from packages.tools.base import ToolContext


class _FakeStt:
    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        mime: str = "audio/wav",
        lang: str | None = None,
        diarize: bool = False,
    ) -> TranscriptResult:
        label = audio_bytes[:1].decode("ascii")
        return TranscriptResult(
            text=f"part-{label}",
            segments=[TranscriptSegment(start_s=0.0, end_s=0.5, text=f"part-{label}")],
            language=lang or "en",
        )


@pytest.mark.asyncio
async def test_audio_transcribe_splits_long_file_and_merges(tmp_path: Path) -> None:
    audio_file = tmp_path / "meeting.wav"
    audio_file.write_bytes((b"A" * 100) + (b"B" * 100))

    tool = AudioTranscribeTool(provider=_FakeStt(), max_chunk_bytes=100)
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)
    res = await tool.run(AudioTranscribeArgs(path="meeting.wav", lang="en"), ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["chunk_count"] == 2
    assert res.output["text"] == "part-A part-B"
    assert len(res.output["segments"]) == 2
