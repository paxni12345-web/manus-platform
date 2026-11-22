"""Per-key quota and Decimal USD spend tracker with warning thresholds.

Callers: KeyPool, BYOKResolver, and unit tests.
Constraints: Uses Decimal math only for spend tracking; never logs raw API keys.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class QuotaAlertLevel(StrEnum):
    """Alert severity emitted as key quota approaches or reaches its cap."""

    ok = "ok"
    warning = "warning"
    exhausted = "exhausted"


@dataclass(frozen=True, slots=True)
class KeyQuotaLimit:
    """Configured spend and request caps for a single key_id."""

    max_spend_usd: Decimal | None = None
    max_requests: int | None = None
    warn_ratio: Decimal = Decimal("0.80")


@dataclass(frozen=True, slots=True)
class KeyQuotaStatus:
    """Current usage, alert level, and optional warning message for a key_id."""

    key_id: str
    spend_usd: Decimal
    requests_used: int
    alert_level: QuotaAlertLevel
    warning: str | None = None


@dataclass(slots=True)
class _QuotaUsage:
    spend_usd: Decimal = Decimal("0")
    requests_used: int = 0


class QuotaTracker:
    """Tracks per-key spend and request counts and emits near-limit warnings."""

    def __init__(self) -> None:
        self._limits: dict[str, KeyQuotaLimit] = {}
        self._usage: dict[str, _QuotaUsage] = {}

    def set_limit(self, key_id: str, limit: KeyQuotaLimit) -> None:
        """Configure quota limit for key_id."""
        self._limits[key_id] = limit
        self._usage.setdefault(key_id, _QuotaUsage())

    def record(
        self,
        key_id: str,
        *,
        spend_usd: Decimal = Decimal("0"),
        requests: int = 1,
    ) -> KeyQuotaStatus:
        """Record spend/requests against key_id and return updated KeyQuotaStatus."""
        if spend_usd < Decimal("0") or requests < 0:
            raise ValueError("Quota usage deltas must be non-negative")
        usage = self._usage.setdefault(key_id, _QuotaUsage())
        usage.spend_usd += spend_usd
        usage.requests_used += requests
        return self.status(key_id)

    def status(self, key_id: str) -> KeyQuotaStatus:
        """Evaluate current alert level for key_id."""
        usage = self._usage.get(key_id, _QuotaUsage())
        limit = self._limits.get(key_id)
        if limit is None:
            return KeyQuotaStatus(
                key_id=key_id,
                spend_usd=usage.spend_usd,
                requests_used=usage.requests_used,
                alert_level=QuotaAlertLevel.ok,
            )

        exhausted_spend = (
            limit.max_spend_usd is not None and usage.spend_usd >= limit.max_spend_usd
        )
        exhausted_reqs = (
            limit.max_requests is not None and usage.requests_used >= limit.max_requests
        )
        if exhausted_spend or exhausted_reqs:
            return KeyQuotaStatus(
                key_id=key_id,
                spend_usd=usage.spend_usd,
                requests_used=usage.requests_used,
                alert_level=QuotaAlertLevel.exhausted,
                warning=f"Quota exhausted for key {key_id!r}",
            )

        warn_spend = (
            limit.max_spend_usd is not None
            and limit.max_spend_usd > Decimal("0")
            and usage.spend_usd >= (limit.max_spend_usd * limit.warn_ratio)
        )
        warn_reqs = (
            limit.max_requests is not None
            and limit.max_requests > 0
            and Decimal(usage.requests_used)
            >= (Decimal(limit.max_requests) * limit.warn_ratio)
        )
        if warn_spend or warn_reqs:
            return KeyQuotaStatus(
                key_id=key_id,
                spend_usd=usage.spend_usd,
                requests_used=usage.requests_used,
                alert_level=QuotaAlertLevel.warning,
                warning=f"Quota nearing limit for key {key_id!r}",
            )

        return KeyQuotaStatus(
            key_id=key_id,
            spend_usd=usage.spend_usd,
            requests_used=usage.requests_used,
            alert_level=QuotaAlertLevel.ok,
        )


__all__ = [
    "KeyQuotaLimit",
    "KeyQuotaStatus",
    "QuotaAlertLevel",
    "QuotaTracker",
]
