"""Unit tests for packages/agent_core/orchestration/aggregator.py."""

from __future__ import annotations

from packages.agent_core.orchestration.aggregator import (
    ResearchFinding,
    aggregate_findings,
)


def test_aggregator_deduplicates_and_preserves_sources() -> None:
    findings = [
        ResearchFinding("Acme", "Revenue $10M", "https://example.com/1", "$10M"),
        ResearchFinding("acme ", "revenue  $10m", "https://example.com/1", "$10M"),
        ResearchFinding("Beta", "Revenue $20M", "https://example.com/2", "$20M"),
    ]
    report = aggregate_findings(findings)
    assert report.duplicates_removed == 1
    assert len(report.rows) == 2
    assert all(row["source"] for row in report.rows)
    assert report.sources == ["https://example.com/1", "https://example.com/2"]
