"""Unit tests for creator payouts: KYC gate, multi-approver, and idempotency."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.marketplace import PayoutStatement, PayoutStatus
from packages.marketplace.payouts import (
    InMemoryPayoutProvider,
    PayoutBlockedError,
    PayoutService,
)


def _statement(
    *,
    gross: Decimal = Decimal("200.00"),
    fee: Decimal = Decimal("40.00"),
    holdback: Decimal = Decimal("20.00"),
    kyc_verified: bool = True,
    approvers: tuple[str, ...] = ("fin-1",),
) -> PayoutStatement:
    return PayoutStatement(
        creator_id="creator-1",
        period="2026-11",
        gross_amount=gross,
        platform_fee=fee,
        refund_holdback=holdback,
        net_amount=gross - fee - holdback,
        kyc_verified=kyc_verified,
        approvers=approvers,
    )


def test_payout_blocked_when_kyc_unverified() -> None:
    provider = InMemoryPayoutProvider()
    svc = PayoutService(provider=provider)
    stmt = _statement(kyc_verified=False)

    with pytest.raises(PayoutBlockedError, match="KYC"):
        svc.execute_payout(
            stmt, provider_account_ref="acct_123", idempotency_key="idem-1"
        )
    assert provider.transfers == []


def test_high_value_payout_requires_two_approvers_and_is_idempotent() -> None:
    provider = InMemoryPayoutProvider()
    svc = PayoutService(provider=provider, multi_approver_threshold=Decimal("1000.00"))
    stmt_one_approver = _statement(
        gross=Decimal("1500.00"),
        fee=Decimal("300.00"),
        holdback=Decimal("100.00"),
        approvers=("fin-1",),
    )
    with pytest.raises(PayoutBlockedError, match="2 distinct approvers"):
        svc.execute_payout(
            stmt_one_approver, provider_account_ref="acct_123", idempotency_key="idem-2"
        )

    stmt_two = stmt_one_approver.model_copy(update={"approvers": ("fin-1", "fin-2")})
    first = svc.execute_payout(
        stmt_two, provider_account_ref="acct_123", idempotency_key="idem-2"
    )
    second = svc.execute_payout(
        stmt_two, provider_account_ref="acct_123", idempotency_key="idem-2"
    )
    assert first.status == PayoutStatus.paid
    assert second == first
    assert len(provider.transfers) == 1
