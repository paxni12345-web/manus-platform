"""k-anonymity enforcement for statistical and analytics tables."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class KAnonymityResult:
    """Sanitized rows with small groups suppressed or merged."""

    rows: tuple[dict[str, Any], ...]
    suppressed_count: int
    merged_count: int
    k: int


def enforce_k_anonymity(
    rows: tuple[dict[str, Any], ...],
    *,
    quasi_identifiers: tuple[str, ...],
    k: int = 5,
    mode: str = "suppress",
    merged_label: str = "OTHER",
) -> KAnonymityResult:
    """Suppress or merge equivalence classes smaller than k."""
    if k < 2:
        raise ValueError("k must be >= 2")
    if mode not in {"suppress", "merge"}:
        raise ValueError("mode must be 'suppress' or 'merge'")
    if not rows:
        return KAnonymityResult(rows=(), suppressed_count=0, merged_count=0, k=k)

    counts: Counter[tuple[Any, ...]] = Counter(
        tuple(row.get(col) for col in quasi_identifiers) for row in rows
    )

    out: list[dict[str, Any]] = []
    suppressed = 0
    merged = 0

    for row in rows:
        key = tuple(row.get(col) for col in quasi_identifiers)
        if counts[key] >= k:
            out.append(dict(row))
        elif mode == "suppress":
            suppressed += 1
        else:
            merged_row = dict(row)
            for col in quasi_identifiers:
                merged_row[col] = merged_label
            out.append(merged_row)
            merged += 1

    return KAnonymityResult(
        rows=tuple(out),
        suppressed_count=suppressed,
        merged_count=merged,
        k=k,
    )
