"""Aggregated, privacy-preserving creator analytics (no user PII)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class CreatorMetricsSummary:
    """Anonymized aggregate metrics for a single marketplace listing."""

    listing_id: str
    install_count: int
    usage_count: int
    error_count: int
    revenue_total: Decimal


@dataclass
class CreatorAnalytics:
    """Records aggregated counters per listing without storing user/org IDs."""

    _installs: dict[str, int] = field(default_factory=dict)
    _usages: dict[str, int] = field(default_factory=dict)
    _errors: dict[str, int] = field(default_factory=dict)
    _revenue: dict[str, Decimal] = field(default_factory=dict)

    def record_install(self, listing_id: str) -> None:
        """Increment aggregate install counter (no user identifier accepted)."""
        self._installs[listing_id] = self._installs.get(listing_id, 0) + 1

    def record_usage(self, listing_id: str, *, success: bool = True) -> None:
        """Increment aggregate usage and optional error counters."""
        self._usages[listing_id] = self._usages.get(listing_id, 0) + 1
        if not success:
            self._errors[listing_id] = self._errors.get(listing_id, 0) + 1

    def record_revenue(self, listing_id: str, amount: Decimal) -> None:
        """Add net revenue to the listing's aggregate total."""
        if amount < Decimal("0"):
            raise ValueError("amount must be non-negative")
        self._revenue[listing_id] = (
            self._revenue.get(listing_id, Decimal("0.00")) + amount
        )

    def get_summary(self, listing_id: str) -> CreatorMetricsSummary:
        """Return anonymized aggregate metrics for a listing."""
        return CreatorMetricsSummary(
            listing_id=listing_id,
            install_count=self._installs.get(listing_id, 0),
            usage_count=self._usages.get(listing_id, 0),
            error_count=self._errors.get(listing_id, 0),
            revenue_total=self._revenue.get(listing_id, Decimal("0.00")),
        )
