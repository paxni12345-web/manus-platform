"""Unit tests for content hash and chunk deduplication."""

from __future__ import annotations

from packages.memory.chunking.base import TextChunk
from packages.memory.ingestion.dedupe import compute_content_hash, deduplicate_chunks


def test_deduplicate_chunks_removes_normalized_duplicates() -> None:
    assert len(compute_content_hash(b"abc")) == 64
    chunks = [
        TextChunk(ordinal=0, text="Hello   world"),
        TextChunk(ordinal=1, text="Hello world"),
        TextChunk(ordinal=2, text="Unique chunk"),
    ]
    unique = deduplicate_chunks(chunks)
    assert [c.text for c in unique] == ["Hello   world", "Unique chunk"]
    assert [c.ordinal for c in unique] == [0, 1]
