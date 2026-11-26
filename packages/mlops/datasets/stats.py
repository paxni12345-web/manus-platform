"""Dataset summary statistics across language, length, tools, and outcomes."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class DatasetStats:
    """Aggregated distribution metrics for a built dataset."""

    total_rows: int
    language_counts: dict[str, int]
    outcome_counts: dict[str, int]
    tool_counts: dict[str, int]
    avg_length: float
    min_length: int
    max_length: int


def compute_dataset_stats(rows: tuple[dict[str, Any], ...]) -> DatasetStats:
    """Compute language, outcome, tool, and length statistics over dataset rows."""
    if not rows:
        return DatasetStats(
            total_rows=0,
            language_counts={},
            outcome_counts={},
            tool_counts={},
            avg_length=0.0,
            min_length=0,
            max_length=0,
        )

    lang_counts: Counter[str] = Counter()
    outcome_counts: Counter[str] = Counter()
    tool_counts: Counter[str] = Counter()
    lengths: list[int] = []

    for row in rows:
        lang_counts[str(row.get("language", "unknown"))] += 1
        outcome_counts[str(row.get("outcome", "unknown"))] += 1
        tools = row.get("tools", ())
        if isinstance(tools, (list, tuple)):
            for tool in tools:
                tool_counts[str(tool)] += 1
        text = str(row.get("text", row.get("prompt", "")))
        lengths.append(len(text))

    return DatasetStats(
        total_rows=len(rows),
        language_counts=dict(sorted(lang_counts.items())),
        outcome_counts=dict(sorted(outcome_counts.items())),
        tool_counts=dict(sorted(tool_counts.items())),
        avg_length=sum(lengths) / len(lengths),
        min_length=min(lengths),
        max_length=max(lengths),
    )
