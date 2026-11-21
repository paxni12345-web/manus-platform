"""Unit tests for MarkdownChunker heading breadcrumbs."""

from __future__ import annotations

from packages.memory.chunking.markdown import MarkdownChunker


def test_markdown_chunker_attaches_heading_breadcrumbs() -> None:
    md = "# Architecture\nIntro text.\n\n## Storage\nUses pgvector."
    chunks = MarkdownChunker(max_chars=200).chunk(md, source_id="arch")
    assert len(chunks) == 2
    assert chunks[0].metadata["heading_path"] == "Architecture"
    assert chunks[1].metadata["heading_path"] == "Architecture > Storage"
