"""Unit tests for LexicalOverlapReranker."""

from __future__ import annotations

from packages.contracts.memory import Citation, RetrievedChunk
from packages.memory.retrieval.rerank import LexicalOverlapReranker


async def test_lexical_overlap_reranker_promotes_matching_chunk() -> None:
    c1 = RetrievedChunk(
        text="unrelated weather forecast",
        score=0.5,
        citation=Citation(source_id="s1", title="Weather"),
    )
    c2 = RetrievedChunk(
        text="quarterly revenue growth report",
        score=0.45,
        citation=Citation(source_id="s2", title="Finance"),
    )
    reranked = await LexicalOverlapReranker().rerank(
        "quarterly revenue", [c1, c2], top_k=2
    )
    assert reranked[0].citation.source_id == "s2"
