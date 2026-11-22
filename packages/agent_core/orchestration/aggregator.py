"""Subagent result aggregator: deduplication, tabular normalization, and sources.

Callers: agent_core/orchestration/map_reduce.py.
Constraints: Every aggregated row preserves non-empty source attribution.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ResearchFinding:
    """Single finding produced by a wide-research subagent."""

    topic: str
    summary: str
    source_url: str
    key_value: str = ""


@dataclass(slots=True)
class AggregatedReport:
    """Deduplicated, source-attributed aggregation across subagent findings."""

    rows: list[dict[str, str]] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    duplicates_removed: int = 0
    missing_source_count: int = 0


def aggregate_findings(findings: Sequence[ResearchFinding]) -> AggregatedReport:
    """Deduplicate findings by (topic, summary) and retain source attribution."""
    seen: set[tuple[str, str]] = set()
    rows: list[dict[str, str]] = []
    sources_set: list[str] = []
    duplicates = 0
    missing_sources = 0

    for item in findings:
        norm_key = (
            " ".join(item.topic.lower().split()),
            " ".join(item.summary.lower().split()),
        )
        if norm_key in seen:
            duplicates += 1
            continue
        seen.add(norm_key)

        src = item.source_url.strip()
        if not src:
            missing_sources += 1
            src = "unspecified"
        elif src not in sources_set:
            sources_set.append(src)

        rows.append(
            {
                "topic": item.topic.strip(),
                "summary": item.summary.strip(),
                "value": item.key_value.strip(),
                "source": src,
            }
        )

    return AggregatedReport(
        rows=rows,
        sources=sources_set,
        duplicates_removed=duplicates,
        missing_source_count=missing_sources,
    )
