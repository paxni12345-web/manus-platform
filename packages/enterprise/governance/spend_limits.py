"""Spend limits per team, user, and project with threshold alerts and hard stops."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class SpendScope(StrEnum):
    """Granularity levels for enterprise spend caps."""

    team = "team"
    user = "user"
    project = "project"


class SpendLimitExceededError(PermissionError):
    """Raised when new work would exceed a configured spend limit."""


class SpendLimit(BaseModel):
    """Configured spend cap and warning threshold for a scope."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    scope: SpendScope
    scope_id: str
    limit_usd: Decimal = Field(gt=Decimal("0"))
    warn_threshold_ratio: float = Field(default=0.8, gt=0.0, le=1.0)


class SpendAlert(BaseModel):
    """Alert emitted when spend crosses warn_threshold_ratio or 100%."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    scope: SpendScope
    scope_id: str
    spent_usd: Decimal
    limit_usd: Decimal
    ratio: float


class SpendLimitManager:
    """Tracks spend against limits, emits threshold alerts, and blocks new work."""

    def __init__(self) -> None:
        self._limits: dict[tuple[str, SpendScope, str], SpendLimit] = {}
        self._spent: dict[tuple[str, SpendScope, str], Decimal] = {}

    def set_limit(self, limit: SpendLimit) -> None:
        """Configure a spend limit for a team, user, or project."""
        self._limits[(limit.org_id, limit.scope, limit.scope_id)] = limit

    def get_spent(self, org_id: str, scope: SpendScope, scope_id: str) -> Decimal:
        """Return total recorded spend for the given scope."""
        return self._spent.get((org_id, scope, scope_id), Decimal("0"))

    def record_spend(
        self,
        org_id: str,
        scope: SpendScope,
        scope_id: str,
        amount_usd: Decimal,
    ) -> SpendAlert | None:
        """Add spend and return a SpendAlert if warn_threshold_ratio is reached."""
        if amount_usd < Decimal("0"):
            raise ValueError("amount_usd must be non-negative")
        key = (org_id, scope, scope_id)
        total = self._spent.get(key, Decimal("0")) + amount_usd
        self._spent[key] = total
        limit = self._limits.get(key)
        if limit is None:
            return None
        ratio = float(total / limit.limit_usd)
        if ratio >= limit.warn_threshold_ratio:
            return SpendAlert(
                org_id=org_id,
                scope=scope,
                scope_id=scope_id,
                spent_usd=total,
                limit_usd=limit.limit_usd,
                ratio=ratio,
            )
        return None

    def enforce_new_work(
        self,
        org_id: str,
        scope: SpendScope,
        scope_id: str,
        *,
        estimated_usd: Decimal = Decimal("0"),
    ) -> None:
        """Block new work if spend has reached or would exceed the limit."""
        key = (org_id, scope, scope_id)
        limit = self._limits.get(key)
        if limit is None:
            return
        current = self._spent.get(key, Decimal("0"))
        if current >= limit.limit_usd or (current + estimated_usd) > limit.limit_usd:
            raise SpendLimitExceededError(
                f"Spend limit exceeded for {scope}:{scope_id} in org={org_id}: "
                f"spent={current}, limit={limit.limit_usd}"
            )
