"""Multi-query expansion and normalization helpers.

Callers: HybridRetriever and unit tests.
Constraints: Pure deterministic expansion capped at max_variants.
"""

from __future__ import annotations

import re
from typing import Final

_PUNCT_RE: Final[re.Pattern[str]] = re.compile(r"[^\w\s\u0e00-\u0e7f]+")


def rewrite_queries(query: str, *, max_variants: int = 3) -> list[str]:
    """Generate deduplicated query variants for broader recall."""
    cleaned = " ".join(query.split())
    if not cleaned:
        return []
    variants: list[str] = [cleaned]
    stripped = " ".join(_PUNCT_RE.sub(" ", cleaned).split())
    if stripped and stripped != cleaned:
        variants.append(stripped)
    tokens = stripped.split()
    if len(tokens) > 4:
        variants.append(" ".join(tokens[:4]))
    return variants[: max(1, max_variants)]


__all__ = ["rewrite_queries"]
