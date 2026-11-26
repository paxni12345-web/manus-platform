"""Immutable partner commission statements with append-only adjustments."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.marketplace import PartnerAccount

_CENT = Decimal("0.01")


def _q(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class CommissionStatement:
    """Immutable commission statement for a partner billing period."""

    id: str
    partner_id: str
    period: str
    gross_revenue: Decimal
    commission_rate: Decimal
    commission_amount: Decimal
    created_at: datetime = field(default_factory=utc_now)


@dataclass(frozen=True)
class CommissionAdjustment:
    """Append-only retroactive adjustment referencing an original statement."""

    id: str
    statement_id: str
    partner_id: str
    delta_amount: Decimal
    reason: str
    created_at: datetime = field(default_factory=utc_now)


@dataclass
class CommissionLedger:
    """Generates immutable commission statements and tracks adjustments separately."""

    _statements: dict[str, CommissionStatement] = field(default_factory=dict)
    _adjustments: list[CommissionAdjustment] = field(default_factory=list)

    def generate_statement(
        self,
        *,
        partner: PartnerAccount,
        period: str,
        gross_revenue: Decimal,
    ) -> CommissionStatement:
        """Create an immutable CommissionStatement matching partner.commission_rate."""
        if gross_revenue < Decimal("0"):
            raise ValueError("gross_revenue must be non-negative")
        gross = _q(gross_revenue)
        amount = _q(gross * partner.commission_rate)
        stmt = CommissionStatement(
            id=new_ulid(),
            partner_id=partner.id,
            period=period,
            gross_revenue=gross,
            commission_rate=partner.commission_rate,
            commission_amount=amount,
        )
        self._statements[stmt.id] = stmt
        return stmt

    def add_adjustment(
        self, *, statement_id: str, delta_amount: Decimal, reason: str
    ) -> CommissionAdjustment:
        """Record an append-only adjustment without mutating the original statement."""
        stmt = self._statements[statement_id]
        if not reason.strip():
            raise ValueError("Adjustment reason is required")
        adj = CommissionAdjustment(
            id=new_ulid(),
            statement_id=statement_id,
            partner_id=stmt.partner_id,
            delta_amount=_q(delta_amount),
            reason=reason,
        )
        self._adjustments.append(adj)
        return adj

    def get_statement(self, statement_id: str) -> CommissionStatement:
        """Fetch the original immutable statement."""
        return self._statements[statement_id]

    def effective_commission(self, statement_id: str) -> Decimal:
        """Compute statement commission plus all subsequent adjustments."""
        stmt = self._statements[statement_id]
        adj_sum = sum(
            (
                a.delta_amount
                for a in self._adjustments
                if a.statement_id == statement_id
            ),
            Decimal("0.00"),
        )
        return _q(stmt.commission_amount + adj_sum)
