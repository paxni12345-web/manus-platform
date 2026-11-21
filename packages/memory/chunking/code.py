"""AST-aware Python code chunker with line-window fallback.

Callers: ingestion pipeline and unit tests.
Constraints: Groups top-level functions/classes; falls back on SyntaxError.
"""

from __future__ import annotations

import ast

from packages.memory.chunking.base import TextChunk
from packages.memory.chunking.text import ThaiTextChunker


class CodeChunker:
    """Splits Python source by top-level AST nodes (functions/classes)."""

    def __init__(self, *, max_chars: int = 1200) -> None:
        self._max_chars = max(100, max_chars)
        self._fallback = ThaiTextChunker(max_chars=self._max_chars, overlap_chars=80)

    def chunk(self, text: str, *, source_id: str = "") -> list[TextChunk]:
        if not text.strip():
            return []
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return self._fallback.chunk(text, source_id=source_id)

        lines = text.splitlines()
        nodes = [
            n
            for n in tree.body
            if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
        ]
        if not nodes:
            return self._fallback.chunk(text, source_id=source_id)

        chunks: list[TextChunk] = []
        for node in nodes:
            start = max(0, node.lineno - 1)
            end = node.end_lineno or (start + 1)
            snippet = "\n".join(lines[start:end]).strip()
            if not snippet:
                continue
            meta: dict[str, object] = {
                "symbol": node.name,
                "start_line": node.lineno,
                "end_line": end,
            }
            if source_id:
                meta["source_id"] = source_id
            chunks.append(
                TextChunk(
                    ordinal=len(chunks),
                    text=snippet[: self._max_chars],
                    metadata=meta,
                )
            )
        return chunks or self._fallback.chunk(text, source_id=source_id)


__all__ = ["CodeChunker"]
