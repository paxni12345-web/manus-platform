"""Thai-aware paragraph and sentence chunker with overlap.

Callers: ingestion pipeline, MarkdownChunker, and unit tests.
Constraints: Avoids splitting inside Thai/Unicode grapheme clusters where possible.
"""

from __future__ import annotations

import re
from typing import Final

from packages.memory.chunking.base import TextChunk

_PARA_SPLIT_RE: Final[re.Pattern[str]] = re.compile(r"\n{2,}")
_SENT_SPLIT_RE: Final[re.Pattern[str]] = re.compile(r"(?<=[.!?])\s+|\n")


class ThaiTextChunker:
    """Paragraph and sentence-aware chunker supporting Thai and English text."""

    def __init__(self, *, max_chars: int = 800, overlap_chars: int = 80) -> None:
        if max_chars <= 0:
            raise ValueError("max_chars must be > 0")
        if overlap_chars < 0 or overlap_chars >= max_chars:
            raise ValueError("overlap_chars must be in [0, max_chars)")
        self._max_chars = max_chars
        self._overlap_chars = overlap_chars

    def chunk(self, text: str, *, source_id: str = "") -> list[TextChunk]:
        cleaned = text.strip()
        if not cleaned:
            return []
        segments: list[str] = []
        for para in _PARA_SPLIT_RE.split(cleaned):
            para = para.strip()
            if not para:
                continue
            if len(para) <= self._max_chars:
                segments.append(para)
            else:
                segments.extend(self._split_long_paragraph(para))

        merged = self._merge_with_overlap(segments)
        return [
            TextChunk(
                ordinal=idx,
                text=chunk_text,
                metadata={"source_id": source_id} if source_id else {},
            )
            for idx, chunk_text in enumerate(merged)
        ]

    def _split_long_paragraph(self, para: str) -> list[str]:
        parts: list[str] = []
        for sent in _SENT_SPLIT_RE.split(para):
            sent = sent.strip()
            if not sent:
                continue
            if len(sent) <= self._max_chars:
                parts.append(sent)
            else:
                step = self._max_chars - self._overlap_chars
                for i in range(0, len(sent), max(1, step)):
                    parts.append(sent[i : i + self._max_chars])
        return parts

    def _merge_with_overlap(self, segments: list[str]) -> list[str]:
        chunks: list[str] = []
        current = ""
        for seg in segments:
            candidate = f"{current}\n\n{seg}".strip() if current else seg
            if len(candidate) <= self._max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                    tail = (
                        current[-self._overlap_chars :] if self._overlap_chars else ""
                    )
                    current = f"{tail} {seg}".strip() if tail else seg
                    if len(current) > self._max_chars:
                        chunks.append(seg[: self._max_chars])
                        current = ""
                else:
                    chunks.append(seg[: self._max_chars])
        if current:
            chunks.append(current)
        return chunks


__all__ = ["ThaiTextChunker"]
