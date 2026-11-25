"""Usage threshold alerts (80% / 100%) and per-user daily/monthly spending caps.

Callers: MeteringService, billing_settler worker, and notification dispatcher.
Constraints: Emits at most once per (owner, period_key, threshold_pct); Decimal math.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from packages.contracts.errors import AppError, ErrorCode

DEFAULT_ALERT_THRESHOLDS: tuple[int, ...] = (80, 100)


@dataclass(frozen=True, slots=True)
class SpendCap:
    """Optional daily and monthly credit spend ceilings for an owner."""

    daily_cap: Decimal | None = None
    monthly_cap: Decimal | None = None


@dataclass(frozen=True, slots=True)
class UsageAlert:
    """Alert emitted when usage crosses a configured percentage threshold."""

    owner: str
    period_key: str
    threshold_pct: int
    used_credits: Decimal
    limit_credits: Decimal


@dataclass
class UsageAlertEvaluator:
    """Stateful deduplicating evaluator for 80%/100% usage alerts and spend caps."""

    thresholds: tuple[int, ...] = DEFAULT_ALERT_THRESHOLDS
    _caps: dict[str, SpendCap] = field(default_factory=dict)
    _emitted: set[tuple[str, str, int]] = field(default_factory=set)

    def set_cap(
        self,
        owner: str,
        *,
        daily_cap: Decimal | None = None,
        monthly_cap: Decimal | None = None,
    ) -> SpendCap:
        """Configure daily and/or monthly credit caps for an owner."""
        if (daily_cap is not None and daily_cap < Decimal("0")) or (
            monthly_cap is not None and monthly_cap < Decimal("0")
        ):
            raise AppError(ErrorCode.VALIDATION_ERROR, "Spend caps must be >= 0")
        cap = SpendCap(daily_cap=daily_cap, monthly_cap=monthly_cap)
        self._caps[owner] = cap
        return cap

    def get_cap(self, owner: str) -> SpendCap:
        """Return configured SpendCap for owner (defaults to uncapped)."""
        return self._caps.get(owner, SpendCap())

    def check_caps(
        self,
        owner: str,
        *,
        daily_used: Decimal = Decimal("0"),
        monthly_used: Decimal = Decimal("0"),
    ) -> None:
        """Raise AppError(QUOTA_EXCEEDED) if daily or monthly cap is exceeded."""
        cap = self.get_cap(owner)
        if cap.daily_cap is not None and daily_used > cap.daily_cap:
            raise AppError(
                ErrorCode.QUOTA_EXCEEDED,
                f"Daily credit cap exceeded: {daily_used} > {cap.daily_cap}",
            )
        if cap.monthly_cap is not None and monthly_used > cap.monthly_cap:
            raise AppError(
                ErrorCode.QUOTA_EXCEEDED,
                f"Monthly credit cap exceeded: {monthly_used} > {cap.monthly_cap}",
            )

    def evaluate(
        self,
        owner: str,
        *,
        period_key: str,
        used_credits: Decimal,
        limit_credits: Decimal,
    ) -> list[UsageAlert]:
        """Return newly crossed threshold alerts (deduped by owner/period)."""
        if limit_credits <= Decimal("0") or used_credits < Decimal("0"):
            return []
        pct = (used_credits * Decimal("100")) / limit_credits
        alerts: list[UsageAlert] = []
        for threshold in sorted(self.thresholds):
            dedupe_key = (owner, period_key, threshold)
            if pct >= Decimal(threshold) and dedupe_key not in self._emitted:
                self._emitted.add(dedupe_key)
                alerts.append(
                    UsageAlert(
                        owner=owner,
                        period_key=period_key,
                        threshold_pct=threshold,
                        used_credits=used_credits,
                        limit_credits=limit_credits,
                    )
                )
        return alerts


__all__ = [
    "DEFAULT_ALERT_THRESHOLDS",
    "SpendCap",
    "UsageAlert",
    "UsageAlertEvaluator",
]
