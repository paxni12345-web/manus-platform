"""Effective-dated model pricing changelog for historical and mid-month changes.

Callers: step_estimator, run_ledger reconciliation, audit reports.
Constraints: Strictly Decimal pricing; resolves latest entry where effective_at <= at.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class PriceChangeEntry:
    """Effective-dated price change for one model per 1M tokens."""

    model_id: str
    effective_at: datetime
    price_in_per_mtok: Decimal
    price_out_per_mtok: Decimal
    reason: str = ""


class PricingChangelog:
    """In-memory effective-dated pricing timeline per model_id."""

    def __init__(self) -> None:
        self._entries: dict[str, list[PriceChangeEntry]] = {}

    def record_change(self, entry: PriceChangeEntry) -> None:
        """Record a price change entry and keep timeline sorted by effective_at."""
        bucket = self._entries.setdefault(entry.model_id, [])
        bucket.append(entry)
        bucket.sort(key=lambda e: e.effective_at)

    def get_price_at(
        self,
        model_id: str,
        at: datetime,
        *,
        fallback_in: Decimal = Decimal("0"),
        fallback_out: Decimal = Decimal("0"),
    ) -> tuple[Decimal, Decimal]:
        """Return (price_in, price_out) effective at timestamp `at`."""
        applicable = [
            e for e in self._entries.get(model_id, []) if e.effective_at <= at
        ]
        if not applicable:
            return (fallback_in, fallback_out)
        latest = applicable[-1]
        return (latest.price_in_per_mtok, latest.price_out_per_mtok)

    def list_changes(self, model_id: str | None = None) -> list[PriceChangeEntry]:
        """Return recorded price changes optionally filtered by model_id."""
        if model_id is not None:
            return list(self._entries.get(model_id, []))
        all_entries: list[PriceChangeEntry] = []
        for entries in self._entries.values():
            all_entries.extend(entries)
        return sorted(all_entries, key=lambda e: e.effective_at)


__all__ = ["PriceChangeEntry", "PricingChangelog"]
