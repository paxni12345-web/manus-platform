"""Unit tests for ThaiTextChunker."""

from __future__ import annotations

from packages.memory.chunking.text import ThaiTextChunker


def test_thai_text_chunker_splits_paragraphs_and_preserves_thai() -> None:
    text = (
        "ย่อหน้าแรกเกี่ยวกับนโยบายบริษัทและสวัสดิการพนักงานประจำปี 2569\n\n"
        "ย่อหน้าที่สองอธิบายขั้นตอนการเบิกค่าเดินทางและการอนุมัติล่วงหน้า"
    )
    chunker = ThaiTextChunker(max_chars=70, overlap_chars=10)
    chunks = chunker.chunk(text, source_id="doc-1")
    assert len(chunks) >= 2
    assert all(len(c.text) <= 70 for c in chunks)
    assert chunks[0].metadata["source_id"] == "doc-1"
