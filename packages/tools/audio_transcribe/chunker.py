"""Audio chunking (silence/size-based) and continuous timestamp merging.

Callers: packages/tools/audio_transcribe/tool.py.
Constraints: Offsets per-chunk segment timestamps so merged timeline is continuous.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from packages.tools.audio_transcribe.providers.base import (
    TranscriptResult,
    TranscriptSegment,
)


@dataclass(frozen=True, slots=True)
class AudioChunk:
    """Single audio slice with its start offset and duration in seconds."""

    index: int
    start_offset_s: float
    duration_s: float
    data: bytes


def split_audio_bytes(
    audio_bytes: bytes,
    *,
    max_chunk_bytes: int = 4 * 1024 * 1024,
    bytes_per_second: int = 32_000,
) -> list[AudioChunk]:
    """Split audio_bytes into chunks <= max_chunk_bytes with estimated offsets."""
    if not audio_bytes:
        return []
    if max_chunk_bytes <= 0 or bytes_per_second <= 0:
        raise ValueError("max_chunk_bytes and bytes_per_second must be positive")

    chunks: list[AudioChunk] = []
    offset_bytes = 0
    idx = 0
    while offset_bytes < len(audio_bytes):
        slice_bytes = audio_bytes[offset_bytes : offset_bytes + max_chunk_bytes]
        start_s = offset_bytes / bytes_per_second
        duration_s = len(slice_bytes) / bytes_per_second
        chunks.append(
            AudioChunk(
                index=idx,
                start_offset_s=round(start_s, 3),
                duration_s=round(duration_s, 3),
                data=slice_bytes,
            )
        )
        offset_bytes += len(slice_bytes)
        idx += 1
    return chunks


def merge_chunk_transcripts(
    chunk_results: Sequence[tuple[AudioChunk, TranscriptResult]],
) -> TranscriptResult:
    """Merge chunk transcripts, shifting segment timestamps by chunk start_offset_s."""
    all_segments: list[TranscriptSegment] = []
    texts: list[str] = []
    lang: str | None = None

    for chunk, result in chunk_results:
        if lang is None and result.language:
            lang = result.language
        if result.text.strip():
            texts.append(result.text.strip())
        if result.segments:
            for seg in result.segments:
                all_segments.append(
                    TranscriptSegment(
                        start_s=round(chunk.start_offset_s + seg.start_s, 3),
                        end_s=round(
                            chunk.start_offset_s + (seg.end_s or chunk.duration_s), 3
                        ),
                        text=seg.text,
                        speaker=seg.speaker,
                    )
                )
        elif result.text.strip():
            all_segments.append(
                TranscriptSegment(
                    start_s=chunk.start_offset_s,
                    end_s=round(chunk.start_offset_s + chunk.duration_s, 3),
                    text=result.text.strip(),
                )
            )

    return TranscriptResult(
        text=" ".join(texts),
        segments=all_segments,
        language=lang,
    )
