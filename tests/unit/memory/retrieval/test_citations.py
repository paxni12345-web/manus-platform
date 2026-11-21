"""Unit tests for Citation builder."""

from __future__ import annotations

from packages.memory.retrieval.citations import build_citation


def test_build_citation_preserves_page_title_and_span() -> None:
    cit = build_citation(
        source_id="doc-9",
        text="Revenue increased by 22% YoY.",
        metadata={"title": "Annual Report", "path": "docs/annual.pdf", "page": 12},
    )
    assert cit.source_id == "doc-9"
    assert cit.title == "Annual Report"
    assert cit.path == "docs/annual.pdf"
    assert cit.page == 12
    assert cit.span == "Revenue increased by 22% YoY."
