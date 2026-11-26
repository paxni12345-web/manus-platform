"""Bilingual (Thai/English) keyword + semantic search without paid rank boosting."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.marketplace import (
    Listing,
    ListingStatus,
    ListingType,
    ListingVisibility,
)
from packages.marketplace.listings import ListingStore

_SYNONYM_GROUPS: tuple[frozenset[str], ...] = (
    frozenset({"tax", "ภาษี", "vat", "invoice", "ใบกำกับภาษี"}),
    frozenset({"calendar", "ปฏิทิน", "schedule", "นัดหมาย"}),
    frozenset({"pdf", "document", "เอกสาร", "ocr"}),
    frozenset({"email", "อีเมล", "mail", "smtp"}),
    frozenset({"analytics", "วิเคราะห์", "report", "รายงาน"}),
)


@dataclass(frozen=True)
class SearchResult:
    """Ranked search hit for a published marketplace listing."""

    listing: Listing
    score: float


def _expand_tokens(query: str) -> set[str]:
    tokens = {tok for tok in query.lower().split() if tok}
    expanded = set(tokens)
    for group in _SYNONYM_GROUPS:
        if tokens & group:
            expanded |= group
    return expanded


def search_listings(
    store: ListingStore,
    *,
    query: str,
    listing_type: ListingType | None = None,
    limit: int = 20,
) -> list[SearchResult]:
    """Search published public listings by keyword and bilingual semantic tokens.

    Ranking is strictly organic (relevance + rating + installs); paid rank boosting
    is intentionally unsupported.
    """
    candidates = store.filter_listings(
        listing_type=listing_type,
        visibility=ListingVisibility.public,
        status=ListingStatus.published,
    )
    terms = _expand_tokens(query)
    hits: list[SearchResult] = []
    for item in candidates:
        haystack = f"{item.title} {item.slug} {' '.join(item.permissions)}".lower()
        if terms:
            matched = sum(1 for term in terms if term in haystack)
            if matched == 0:
                continue
            relevance = float(matched) / float(len(terms))
        else:
            relevance = 1.0
        quality = float(item.rating_avg) * 0.2 + min(item.install_count, 1000) * 0.001
        hits.append(
            SearchResult(listing=item, score=round(relevance * 10.0 + quality, 4))
        )

    hits.sort(key=lambda r: r.score, reverse=True)
    return hits[:limit]
