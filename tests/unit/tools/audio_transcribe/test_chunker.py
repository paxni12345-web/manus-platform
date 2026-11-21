"""Unit tests for packages/tools/audio_transcribe/chunker.py."""

from __future__ import annotations

from packages.tools.audio_transcribe.chunker import (
    merge_chunk_transcripts,
    split_audio_bytes,
)
from packages.tools.audio_transcribe.providers.base import (
    TranscriptResult,
    TranscriptSegment,
)


def test_split_and_merge_produces_continuous_timestamps() -> None:
    audio = b"A" * 64_000  # 2 seconds at 32000 B/s
    chunks = split_audio_bytes(audio, max_chunk_bytes=32_000, bytes_per_second=32_000)
    assert len(chunks) == 2
    assert chunks[0].start_offset_s == 0.0
    assert chunks[1].start_offset_s == 1.0

    r1 = TranscriptResult(
        text="Hello",
        segments=[TranscriptSegment(start_s=0.0, end_s=0.9, text="Hello")],
    )
    r2 = TranscriptResult(
        text="World",
        segments=[TranscriptSegment(start_s=0.1, end_s=1.0, text="World")],
    )
    merged = merge_chunk_transcripts([(chunks[0], r1), (chunks[1], r2)])
    assert merged.text == "Hello World"
    assert merged.segments[0].start_s == 0.0
    assert merged.segments[1].start_s == 1.1
    assert merged.segments[1].end_s == 2.0
