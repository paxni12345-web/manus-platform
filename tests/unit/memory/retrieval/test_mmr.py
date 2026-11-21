"""Unit tests for MMR diversity selection."""

from __future__ import annotations

from packages.contracts.memory import Citation, RetrievedChunk
from packages.memory.retrieval.mmr import select_mmr


def test_select_mmr_prefers_diverse_second_result() -> None:
    c1 = RetrievedChunk(
        text="python async database pool guide",
        score=0.95,
        citation=Citation(source_id="s1", title="Doc1"),
    )
    c2 = RetrievedChunk(
        text="python async database pool guide",
        score=0.94,
        citation=Citation(source_id="s2", title="Doc2"),
    )
    c3 = RetrievedChunk(
        text="redis streams worker queue architecture",
        score=0.85,
        citation=Citation(source_id="s3", title="Doc3"),
    )
    selected = select_mmr([c1, c2, c3], k=2, lambda_mult=0.5)
    assert [s.citation.source_id for s in selected] == ["s1", "s3"]
