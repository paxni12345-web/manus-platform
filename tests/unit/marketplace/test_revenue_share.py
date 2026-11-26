"""Unit tests for marketplace revenue share and refund clawback."""

from __future__ import annotations

from decimal import Decimal

from packages.marketplace.revenue_share import RevenueShareLedger


def test_revenue_split_and_refund_clawback() -> None:
    ledger = RevenueShareLedger(
        platform_fee_rate=Decimal("0.20"), holdback_rate=Decimal("0.10")
    )
    e1 = ledger.record_sale(
        transaction_id="tx-1", creator_id="creator-1", gross_amount=Decimal("100.00")
    )
    assert e1.platform_fee + e1.refund_holdback + e1.creator_net == e1.gross_amount
    assert e1.creator_net == Decimal("70.00")

    e2 = ledger.record_sale(
        transaction_id="tx-2", creator_id="creator-1", gross_amount=Decimal("50.00")
    )
    assert e2.creator_net == Decimal("35.00")

    ledger.record_refund(refund_id="ref-1", original_transaction_id="tx-2")
    gross, holdback, net = ledger.creator_balance("creator-1")
    assert gross == Decimal("100.00")
    assert holdback == Decimal("10.00")
    assert net == Decimal("70.00")
