"""CSV/table chunker that repeats header rows across every chunk.

Callers: ingestion pipeline and unit tests.
Constraints: Preserves header context in each row-batched chunk.
"""

from __future__ import annotations

import csv
import io

from packages.memory.chunking.base import TextChunk


class TableChunker:
    """Splits CSV/TSV text into row batches, repeating the header row."""

    def __init__(self, *, rows_per_chunk: int = 20, delimiter: str = ",") -> None:
        self._rows_per_chunk = max(1, rows_per_chunk)
        self._delimiter = delimiter

    def chunk(self, text: str, *, source_id: str = "") -> list[TextChunk]:
        cleaned = text.strip()
        if not cleaned:
            return []
        reader = csv.reader(io.StringIO(cleaned), delimiter=self._delimiter)
        rows = [row for row in reader if any(cell.strip() for cell in row)]
        if not rows:
            return []
        header = rows[0]
        data_rows = rows[1:]
        if not data_rows:
            return [
                TextChunk(
                    ordinal=0,
                    text=self._format_rows([header]),
                    metadata={"source_id": source_id} if source_id else {},
                )
            ]

        chunks: list[TextChunk] = []
        for idx in range(0, len(data_rows), self._rows_per_chunk):
            batch = [header, *data_rows[idx : idx + self._rows_per_chunk]]
            chunks.append(
                TextChunk(
                    ordinal=len(chunks),
                    text=self._format_rows(batch),
                    metadata={
                        "row_start": idx + 1,
                        "row_end": min(len(data_rows), idx + self._rows_per_chunk),
                        **({"source_id": source_id} if source_id else {}),
                    },
                )
            )
        return chunks

    def _format_rows(self, rows: list[list[str]]) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=self._delimiter, lineterminator="\n")
        writer.writerows(rows)
        return buf.getvalue().strip()


__all__ = ["TableChunker"]
