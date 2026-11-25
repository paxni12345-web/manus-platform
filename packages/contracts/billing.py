"""Contracts for E9 billing plans, credit ledger, invoices, and usage metering."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import Money, UtcDateTime, new_ulid, utc_now


class LedgerKind(StrEnum):
    """Append-only credit ledger movement categories."""

    grant = "grant"
    consume = "consume"
    refund = "refund"
    hold = "hold"
    release = "release"
    expire = "expire"


class MeterKind(StrEnum):
    """Resource categories billed via usage metering."""

    llm = "llm"
    sandbox = "sandbox"
    tool = "tool"


class PaymentStatus(StrEnum):
    """Lifecycle states of customer invoices and payments."""

    pending = "pending"
    paid = "paid"
    failed = "failed"
    refunded = "refunded"
    void = "void"


class Plan(BaseModel):
    """Subscription plan definition with monthly credits and operational limits."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    monthly_credits: Decimal = Field(ge=Decimal(0))
    monthly_price_usd: Money = Decimal("0.00")
    limits: dict[str, int] = Field(default_factory=dict)
    features: tuple[str, ...] = ()


class CreditBalance(BaseModel):
    """Current credit balance snapshot for a user or organization owner."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    owner: str = Field(min_length=1, max_length=128)
    available: Decimal = Field(ge=Decimal(0))
    held: Decimal = Field(default=Decimal(0), ge=Decimal(0))
    currency: str = Field(default="credits", min_length=1, max_length=16)

    @property
    def total(self) -> Decimal:
        """Return total credits across available and held buckets."""
        return self.available + self.held


class LedgerEntry(BaseModel):
    """Immutable append-only credit ledger transaction record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    owner: str = Field(min_length=1, max_length=128)
    kind: LedgerKind
    amount: Decimal = Field(gt=Decimal(0))
    task_id: str | None = Field(default=None, max_length=128)
    ref: str = Field(default="", max_length=256)
    created_at: UtcDateTime = Field(default_factory=utc_now)


class Invoice(BaseModel):
    """Customer billing invoice synchronized from payment provider."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    owner: str = Field(min_length=1, max_length=128)
    stripe_id: str = Field(min_length=1, max_length=128)
    amount: Money = Field(ge=Decimal(0))
    currency: str = Field(default="usd", min_length=3, max_length=8)
    status: PaymentStatus = PaymentStatus.pending
    period: str = Field(min_length=1, max_length=64)
    pdf_key: str | None = Field(default=None, max_length=512)


class MeterEvent(BaseModel):
    """Measured consumption event priced in exact Decimal credits."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: MeterKind
    qty: Decimal = Field(ge=Decimal(0))
    unit_cost: Decimal = Field(ge=Decimal(0))
    task_id: str | None = Field(default=None, max_length=128)
    owner: str = Field(default="", max_length=128)
    ref: str = Field(default="", max_length=256)

    @property
    def total_cost(self) -> Decimal:
        """Return exact Decimal product of qty * unit_cost."""
        return self.qty * self.unit_cost


def net_ledger_delta(entries: Sequence[LedgerEntry]) -> Decimal:
    """Compute signed available-balance delta across ledger entries."""
    total = Decimal(0)
    for entry in entries:
        if entry.kind in {LedgerKind.grant, LedgerKind.refund, LedgerKind.release}:
            total += entry.amount
        else:
            total -= entry.amount
    return total


__all__ = [
    "CreditBalance",
    "Invoice",
    "LedgerEntry",
    "LedgerKind",
    "MeterEvent",
    "MeterKind",
    "PaymentStatus",
    "Plan",
    "net_ledger_delta",
]
