"""Heading-breadcrumb Markdown chunker.

Callers: ingestion pipeline and unit tests.
Constraints: Preserves active heading hierarchy in metadata["heading_path"].
"""

from __future__ import annotations

import re
from typing import Final

from packages.memory.chunking.base import TextChunk
from packages.memory.chunking.text import ThaiTextChunker

_HEADING_RE: Final[re.Pattern[str]] = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


class MarkdownChunker:
    """Splits Markdown by headings and attaches breadcrumb paths to chunks."""

    def __init__(self, *, max_chars: int = 800, overlap_chars: int = 80) -> None:
        self._text_chunker = ThaiTextChunker(
            max_chars=max_chars, overlap_chars=overlap_chars
        )

    def chunk(self, text: str, *, source_id: str = "") -> list[TextChunk]:
        if not text.strip():
            return []
        stack: list[tuple[int, str]] = []
        sections: list[tuple[str, str]] = []
        buf: list[str] = []

        def _flush() -> None:
            body = "\n".join(buf).strip()
            if body:
                breadcrumb = " > ".join(title for _, title in stack)
                sections.append((breadcrumb, body))
            buf.clear()

        for line in text.splitlines():
            match = _HEADING_RE.match(line)
            if match:
                _flush()
                level = len(match.group(1))
                title = match.group(2).strip()
                while stack and stack[-1][0] >= level:
                    stack.pop()
                stack.append((level, title))
                buf.append(line)
            else:
                buf.append(line)
        _flush()

        chunks: list[TextChunk] = []
        ordinal = 0
        for breadcrumb, body in sections:
            for sub in self._text_chunker.chunk(body, source_id=source_id):
                meta = dict(sub.metadata)
                if breadcrumb:
                    meta["heading_path"] = breadcrumb
                chunks.append(TextChunk(ordinal=ordinal, text=sub.text, metadata=meta))
                ordinal += 1
        return chunks


__all__ = ["MarkdownChunker"]
