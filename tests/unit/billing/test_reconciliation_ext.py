"""Unit tests for multi-provider payment reconciliation."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.reconciliation_ext import (
    DiscrepancyKind,
    InternalPaymentRecord,
    ProviderSettlementRecord,
    reconcile_payments,
)


def test_reconcile_reports_discrepancies_without_auto_adjusting() -> None:
    internal = [
        InternalPaymentRecord("stripe", "ch_1", Decimal("100.00"), "USD", "paid"),
        InternalPaymentRecord("promptpay", "pp_1", Decimal("350.00"), "THB", "paid"),
        InternalPaymentRecord("stripe", "ch_only_int", Decimal("50.00"), "USD", "paid"),
    ]
    provider = [
        ProviderSettlementRecord("stripe", "ch_1", Decimal("100.00"), "USD", "paid"),
        ProviderSettlementRecord("promptpay", "pp_1", Decimal("340.00"), "THB", "paid"),
        ProviderSettlementRecord(
            "stripe", "ch_only_ext", Decimal("25.00"), "USD", "paid"
        ),
    ]

    report = reconcile_payments(internal, provider)
    assert report.matched_count == 1
    kinds = {d.provider_ref: d.kind for d in report.discrepancies}
    assert kinds == {
        "pp_1": DiscrepancyKind.amount_mismatch,
        "ch_only_int": DiscrepancyKind.missing_provider,
        "ch_only_ext": DiscrepancyKind.missing_internal,
    }
    # Verify inputs were not mutated
    assert internal[1].amount == Decimal("350.00")
