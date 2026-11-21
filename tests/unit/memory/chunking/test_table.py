"""Unit tests for TableChunker header repetition."""

from __future__ import annotations

from packages.memory.chunking.table import TableChunker


def test_table_chunker_repeats_header_on_every_chunk() -> None:
    csv_text = "name,score\nAlice,90\nBob,85\nCarol,95\n"
    chunks = TableChunker(rows_per_chunk=2).chunk(csv_text, source_id="tbl")
    assert len(chunks) == 2
    assert chunks[0].text.startswith("name,score\n")
    assert chunks[1].text.startswith("name,score\nCarol,95")
