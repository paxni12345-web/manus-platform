"""Admin cost analytics router: GET /v1/admin/costs and /v1/admin/costs/anomalies.

Callers: apps.api.main, operator billing dashboard, and admin costs unit tests.
Constraints: Enforces require_admin; exact Decimal aggregation; <= 300 LOC.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, get_uow, require_admin
from packages.db.repositories.base import ensure_utc

router = APIRouter(prefix="/v1/admin/costs", tags=["admin-costs"])


class CostAggregateOut(BaseModel):
    """Aggregated cost breakdown across model, user, and UTC day."""

    total_usd: Decimal = Decimal("0")
    entry_count: int = 0
    by_model: dict[str, Decimal] = Field(default_factory=dict)
    by_user: dict[str, Decimal] = Field(default_factory=dict)
    by_day: dict[str, Decimal] = Field(default_factory=dict)


class CostAnomalyItem(BaseModel):
    """Detected high-spend anomaly for a user or day."""

    dimension: str
    key: str
    amount_usd: Decimal
    threshold_usd: Decimal


class CostAnomaliesOut(BaseModel):
    """Anomaly detection response."""

    threshold_usd: Decimal
    anomalies: list[CostAnomalyItem] = Field(default_factory=list)


def _to_decimal(val: Any) -> Decimal:
    if isinstance(val, Decimal):
        return val
    if val is None:
        return Decimal("0")
    return Decimal(str(val))


async def _fetch_ledger_rows(uow: Any, *, limit: int = 5000) -> list[Any]:
    if hasattr(uow.usage, "list_all"):
        return list(await uow.usage.list_all(limit=limit))
    if hasattr(uow.usage, "list"):
        return list(await uow.usage.list(limit=limit))
    return []


def _aggregate_rows(rows: list[Any]) -> CostAggregateOut:
    total = Decimal("0")
    by_model: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    by_user: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    by_day: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))

    for row in rows:
        amount = _to_decimal(getattr(row, "amount_usd", Decimal("0")))
        total += amount
        model_key = str(getattr(row, "model", None) or "unknown")
        user_key = str(getattr(row, "user_id", None) or "unknown")
        created = getattr(row, "created_at", None) or datetime.now(UTC)
        day_key = ensure_utc(created).date().isoformat()
        by_model[model_key] += amount
        by_user[user_key] += amount
        by_day[day_key] += amount

    return CostAggregateOut(
        total_usd=total,
        entry_count=len(rows),
        by_model=dict(sorted(by_model.items())),
        by_user=dict(sorted(by_user.items())),
        by_day=dict(sorted(by_day.items())),
    )


@router.get("", response_model=CostAggregateOut)
async def admin_get_costs(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
    limit: Annotated[int, Query(ge=1, le=20000)] = 5000,
) -> CostAggregateOut:
    """Return exact Decimal spend aggregated by model, user, and day."""
    _ = admin
    rows = await _fetch_ledger_rows(uow, limit=limit)
    return _aggregate_rows(rows)


@router.get("/anomalies", response_model=CostAnomaliesOut)
async def admin_get_cost_anomalies(
    admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    uow: Annotated[Any, Depends(get_uow)],
    threshold_usd: Annotated[Decimal | None, Query(ge=Decimal("0"))] = None,
) -> CostAnomaliesOut:
    """Identify users or days exceeding the anomaly spend threshold."""
    _ = admin
    rows = await _fetch_ledger_rows(uow)
    agg = _aggregate_rows(rows)
    effective_threshold = threshold_usd
    if effective_threshold is None:
        if agg.by_user:
            avg = agg.total_usd / Decimal(len(agg.by_user))
            effective_threshold = avg * Decimal("2")
        else:
            effective_threshold = Decimal("10")

    anomalies: list[CostAnomalyItem] = []
    for user_id, amount in agg.by_user.items():
        if amount > effective_threshold:
            anomalies.append(
                CostAnomalyItem(
                    dimension="user",
                    key=user_id,
                    amount_usd=amount,
                    threshold_usd=effective_threshold,
                )
            )
    for day, amount in agg.by_day.items():
        if amount > effective_threshold:
            anomalies.append(
                CostAnomalyItem(
                    dimension="day",
                    key=day,
                    amount_usd=amount,
                    threshold_usd=effective_threshold,
                )
            )
    return CostAnomaliesOut(
        threshold_usd=effective_threshold,
        anomalies=anomalies,
    )


__all__ = [
    "CostAggregateOut",
    "CostAnomaliesOut",
    "CostAnomalyItem",
    "admin_get_cost_anomalies",
    "admin_get_costs",
    "router",
]
