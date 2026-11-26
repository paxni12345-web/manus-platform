"""Integration test: marketplace revenue -> holdback -> payout -> refund clawback."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.marketplace import PayoutStatement, PayoutStatus
from packages.marketplace.payouts import (
    InMemoryPayoutProvider,
    PayoutBlockedError,
    PayoutService,
)
from packages.marketplace.revenue_share import RevenueShareLedger


@pytest.mark.integration
def test_marketplace_revenue_holdback_payout_and_refund_clawback() -> None:
    ledger = RevenueShareLedger(
        platform_fee_rate=Decimal("0.20"),
        holdback_rate=Decimal("0.10"),
    )
    sale1 = ledger.record_sale(
        transaction_id="tx-1", creator_id="creator-1", gross_amount=Decimal("200.00")
    )
    assert sale1.platform_fee == Decimal("40.00")
    assert sale1.refund_holdback == Decimal("20.00")
    assert sale1.creator_net == Decimal("140.00")

    sale2 = ledger.record_sale(
        transaction_id="tx-2", creator_id="creator-1", gross_amount=Decimal("100.00")
    )
    assert sale2.creator_net == Decimal("70.00")

    gross, holdback, net = ledger.creator_balance("creator-1")
    assert gross == Decimal("300.00")
    assert holdback == Decimal("30.00")
    assert net == Decimal("210.00")

    # Payout blocked without KYC
    provider = InMemoryPayoutProvider()
    payout_svc = PayoutService(provider=provider)
    unverified_stmt = PayoutStatement(
        creator_id="creator-1",
        period="2026-11",
        gross_amount=gross,
        platform_fee=Decimal("60.00"),
        refund_holdback=holdback,
        net_amount=net,
        kyc_verified=False,
    )
    with pytest.raises(PayoutBlockedError, match="KYC"):
        payout_svc.execute_payout(
            unverified_stmt,
            provider_account_ref="acct_creator_1",
            idempotency_key="po-key-1",
        )

    # Verified KYC disburses payout idempotently
    verified_stmt = unverified_stmt.model_copy(update={"kyc_verified": True})
    paid = payout_svc.execute_payout(
        verified_stmt,
        provider_account_ref="acct_creator_1",
        idempotency_key="po-key-1",
    )
    assert paid.status == PayoutStatus.paid
    assert paid.provider_ref == "po_po-key-1"

    replay = payout_svc.execute_payout(
        verified_stmt,
        provider_account_ref="acct_creator_1",
        idempotency_key="po-key-1",
    )
    assert replay == paid
    assert len(provider.transfers) == 1

    # Refund claws back sale2 proportionally
    refund = ledger.record_refund(refund_id="rf-1", original_transaction_id="tx-2")
    assert refund.is_refund
    assert refund.creator_net == Decimal("-70.00")
    gross_after, holdback_after, net_after = ledger.creator_balance("creator-1")
    assert gross_after == Decimal("200.00")
    assert holdback_after == Decimal("20.00")
    assert net_after == Decimal("140.00")
