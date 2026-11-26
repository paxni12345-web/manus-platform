"""Unit tests for ExactAndMinHashDeduplicator."""

from __future__ import annotations

from packages.mlops.datasets.dedupe import ExactAndMinHashDeduplicator


def test_exact_and_near_duplicates_merged() -> None:
    deduper = ExactAndMinHashDeduplicator(similarity_threshold=0.75)
    items = (
        "Summarize the quarterly financial report for Bangkok office",
        "Summarize the quarterly financial report for Bangkok office",
        "Summarize the quarterly financial report for Bangkok office!",
        "Completely unrelated Thai tax calculation prompt",
    )
    res = deduper.deduplicate(items, text_fn=lambda s: s)
    assert res.exact_removed == 1
    assert res.near_removed == 1
    assert len(res.items) == 2
