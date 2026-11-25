"""Unit tests for packages/contracts/billing.py."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.billing import (
    CreditBalance,
    Invoice,
    LedgerEntry,
    LedgerKind,
    MeterEvent,
    MeterKind,
    PaymentStatus,
    Plan,
    net_ledger_delta,
)


def test_billing_decimal_and_hold_release_cancellation() -> None:
    plan = Plan(
        id="pro",
        name="Pro Plan",
        monthly_credits=Decimal("5000.00"),
        limits={"max_concurrent_tasks": 5},
    )
    balance = CreditBalance(
        owner="u-1", available=Decimal("4500.00"), held=Decimal("500.00")
    )
    hold_entry = LedgerEntry(
        owner="u-1", kind=LedgerKind.hold, amount=Decimal("25.500000"), task_id="t-1"
    )
    release_entry = LedgerEntry(
        owner="u-1", kind=LedgerKind.release, amount=Decimal("25.500000"), task_id="t-1"
    )
    invoice = Invoice(
        owner="u-1",
        stripe_id="in_123",
        amount=Decimal("29.00"),
        status=PaymentStatus.paid,
        period="2026-11",
    )
    meter = MeterEvent(
        kind=MeterKind.llm,
        qty=Decimal("1000"),
        unit_cost=Decimal("0.002"),
        task_id="t-1",
    )

    assert isinstance(plan.monthly_credits, Decimal)
    assert isinstance(balance.available, Decimal)
    assert balance.total == Decimal("5000.00")
    assert net_ledger_delta([hold_entry, release_entry]) == Decimal(0)
    assert meter.total_cost == Decimal("2.000")
    assert Invoice.model_validate_json(invoice.model_dump_json()) == invoice


def test_billing_rejects_negative_and_extra_fields() -> None:
    with pytest.raises(ValidationError):
        LedgerEntry(owner="u-1", kind=LedgerKind.consume, amount=Decimal("-1"))
    with pytest.raises(ValidationError):
        Plan(
            id="x",
            name="X",
            monthly_credits=Decimal("10"),
            extra_field="nope",  # type: ignore[call-arg]
        )
