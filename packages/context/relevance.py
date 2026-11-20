"""Lightweight lexical + recency relevance ranking for notes and findings.

Zero external dependencies; supports English/code tokens and Unicode text.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

_TOKEN_RE = re.compile(r"[A-Za-z0-9_./-]+|[^\s\W]+", re.UNICODE)
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "with",
    }
)


@dataclass(frozen=True, slots=True)
class MemoryItem:
    """Candidate note, finding, or memory fragment to rank."""

    item_id: str
    title: str
    content: str
    path: str = ""
    updated_at: datetime | None = None
    tags: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ScoredMemoryItem:
    """Memory item paired with its normalized relevance score."""

    item: MemoryItem
    score: float
    matched_terms: tuple[str, ...]


def tokenize_text(text: str) -> list[str]:
    """Extract normalized search tokens, adding path segments and 3-grams."""
    tokens: list[str] = []
    for raw in _TOKEN_RE.findall(text.casefold()):
        cleaned = raw.strip("._-/")
        if not cleaned or cleaned in _STOPWORDS:
            continue
        if len(cleaned) == 1 and cleaned.isascii():
            continue
        tokens.append(cleaned)
        if "/" in cleaned or "." in cleaned:
            for part in re.split(r"[./_-]+", cleaned):
                if len(part) > 1 and part not in _STOPWORDS:
                    tokens.append(part)
        elif not cleaned.isascii() and len(cleaned) >= 4:
            tokens.extend(cleaned[i : i + 3] for i in range(len(cleaned) - 2))
    return tokens


def _recency_factor(
    updated_at: datetime | None, *, now: datetime, half_life_hours: float
) -> float:
    """Return exponential decay factor in `(0.0, 1.0]`."""
    if updated_at is None or half_life_hours <= 0:
        return 0.5
    ts = updated_at if updated_at.tzinfo is not None else updated_at.replace(tzinfo=UTC)
    age_hours = max(0.0, (now - ts).total_seconds() / 3600.0)
    return math.exp(-math.log(2.0) * age_hours / half_life_hours)


def score_relevance(
    query: str,
    item: MemoryItem,
    *,
    now: datetime | None = None,
    title_weight: float = 2.0,
    recency_half_life_hours: float = 72.0,
) -> ScoredMemoryItem:
    """Score how relevant `item` is to `query`, combining overlap and recency."""
    ref_now = now or datetime.now(UTC)
    query_terms = list(dict.fromkeys(tokenize_text(query)))
    recency = _recency_factor(
        item.updated_at, now=ref_now, half_life_hours=recency_half_life_hours
    )
    if not query_terms:
        return ScoredMemoryItem(item=item, score=recency * 0.1, matched_terms=())

    meta_text = f"{item.title} {item.path} {' '.join(item.tags)}"
    meta_counts = Counter(tokenize_text(meta_text))
    body_counts = Counter(tokenize_text(item.content))

    weighted_hits = 0.0
    matched: list[str] = []
    for term in query_terms:
        meta_tf = meta_counts.get(term, 0)
        body_tf = body_counts.get(term, 0)
        if meta_tf == 0 and body_tf == 0:
            continue
        matched.append(term)
        body_gain = body_tf / (1.0 + body_tf) if body_tf else 0.0
        meta_gain = title_weight * (meta_tf / (1.0 + meta_tf)) if meta_tf else 0.0
        weighted_hits += body_gain + meta_gain

    if not matched:
        return ScoredMemoryItem(item=item, score=0.0, matched_terms=())

    coverage = len(matched) / len(query_terms)
    lexical = (weighted_hits / len(query_terms)) + (0.5 * coverage)
    score = lexical * (1.0 + 0.15 * recency)
    return ScoredMemoryItem(item=item, score=score, matched_terms=tuple(matched))


def rank_relevant(
    query: str,
    items: Sequence[MemoryItem],
    *,
    top_k: int | None = None,
    min_score: float | None = None,
    now: datetime | None = None,
) -> list[ScoredMemoryItem]:
    """Rank candidate items by descending relevance score and recency."""
    ref_now = now or datetime.now(UTC)
    has_query_terms = bool(tokenize_text(query))
    scored = [score_relevance(query, item, now=ref_now) for item in items]

    if min_score is None:
        filtered = (
            [entry for entry in scored if entry.score > 0.0]
            if has_query_terms
            else scored
        )
    else:
        filtered = [entry for entry in scored if entry.score >= min_score]

    epoch = datetime.min.replace(tzinfo=UTC)

    def _sort_key(entry: ScoredMemoryItem) -> tuple[float, datetime, str]:
        ts = entry.item.updated_at or epoch
        norm_ts = ts if ts.tzinfo is not None else ts.replace(tzinfo=UTC)
        return (entry.score, norm_ts, entry.item.item_id)

    filtered.sort(key=_sort_key, reverse=True)
    return filtered[:top_k] if top_k is not None else filtered
