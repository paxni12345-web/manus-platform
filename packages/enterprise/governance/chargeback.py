"""Internal chargeback reporting by team and cost center from metering events."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class MeteringEvent(BaseModel):
    """Single metered usage event attributed to a team and cost center."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: str
    org_id: str
    team_id: str
    cost_center: str
    amount_usd: Decimal
    tokens: int = 0
    timestamp: datetime


class CostCenterLine(BaseModel):
    """Aggregated chargeback line item for a team and cost center."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    cost_center: str
    team_id: str
    total_usd: Decimal
    total_tokens: int
    event_count: int


class ChargebackReport(BaseModel):
    """Internal chargeback report reconciling exactly with metering events."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    period_start: datetime
    period_end: datetime
    lines: list[CostCenterLine]
    grand_total_usd: Decimal
    total_tokens: int


class ChargebackCalculator:
    """Computes internal chargeback reports from metered usage events."""

    def generate_report(
        self,
        org_id: str,
        events: list[MeteringEvent],
        *,
        period_start: datetime,
        period_end: datetime,
    ) -> ChargebackReport:
        """Aggregate metering events into cost-center lines for the given period."""
        grouped_usd: dict[tuple[str, str], Decimal] = defaultdict(lambda: Decimal("0"))
        grouped_tokens: dict[tuple[str, str], int] = defaultdict(int)
        grouped_count: dict[tuple[str, str], int] = defaultdict(int)

        grand_total = Decimal("0")
        total_tokens = 0

        for ev in events:
            if ev.org_id != org_id:
                continue
            if not (period_start <= ev.timestamp <= period_end):
                continue
            key = (ev.cost_center, ev.team_id)
            grouped_usd[key] += ev.amount_usd
            grouped_tokens[key] += ev.tokens
            grouped_count[key] += 1
            grand_total += ev.amount_usd
            total_tokens += ev.tokens

        lines = [
            CostCenterLine(
                cost_center=cc,
                team_id=team,
                total_usd=grouped_usd[(cc, team)],
                total_tokens=grouped_tokens[(cc, team)],
                event_count=grouped_count[(cc, team)],
            )
            for cc, team in sorted(grouped_usd)
        ]

        return ChargebackReport(
            org_id=org_id,
            period_start=period_start,
            period_end=period_end,
            lines=lines,
            grand_total_usd=grand_total,
            total_tokens=total_tokens,
        )
