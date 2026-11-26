"""Integration test: regional tax calculation, Thai e-Tax invoice, reconciliation."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.billing.e_tax_invoice_th import (
    ETaxDocumentType,
    ETaxLineItem,
    ETaxParty,
    build_etax_invoice,
)
from packages.billing.reconciliation_ext import (
    DiscrepancyKind,
    InternalPaymentRecord,
    ProviderSettlementRecord,
    reconcile_payments,
)
from packages.billing.tax_engine import CustomerTaxType, TaxEngine
from packages.contracts.errors import AppError


@pytest.mark.integration
def test_billing_tax_etax_invoice_and_reconciliation() -> None:
    engine = TaxEngine()

    th_b2b = engine.calculate(
        country_code="TH",
        customer_type=CustomerTaxType.b2b,
        subtotal=Decimal("1000.00"),
        has_valid_tax_id=True,
        require_expert_verified=True,
    )
    assert th_b2b.tax_name == "VAT"
    assert th_b2b.tax_amount == Decimal("70.00")
    assert th_b2b.total_amount == Decimal("1070.00")

    # EU B2B reverse charge requires valid tax ID
    with pytest.raises(AppError, match="tax ID is required"):
        engine.calculate(
            country_code="DE",
            customer_type=CustomerTaxType.b2b,
            subtotal=Decimal("500.00"),
            has_valid_tax_id=False,
        )

    de_b2b = engine.calculate(
        country_code="DE",
        customer_type=CustomerTaxType.b2b,
        subtotal=Decimal("500.00"),
        has_valid_tax_id=True,
    )
    assert de_b2b.reverse_charge is True
    assert de_b2b.tax_amount == Decimal("0.00")
    assert de_b2b.total_amount == Decimal("500.00")

    # Thai e-Tax invoice payload builder
    etax = build_etax_invoice(
        document_number="ETAX-2026-0001",
        document_type=ETaxDocumentType.tax_invoice,
        seller=ETaxParty(name="Manus TH Co., Ltd.", tax_id="0105560123454"),
        buyer=ETaxParty(name="Acme Siam Co., Ltd.", tax_id="0105560123454"),
        items=(
            ETaxLineItem(
                description="Pro Plan",
                quantity=Decimal("1"),
                unit_price=Decimal("1000.00"),
            ),
        ),
    )
    assert etax.subtotal == Decimal("1000.00")
    assert etax.vat_amount == Decimal("70.00")
    assert etax.grand_total == Decimal("1070.00")

    # Multi-provider payment reconciliation
    report = reconcile_payments(
        internal_records=[
            InternalPaymentRecord("stripe", "ch_1", Decimal("1070.00"), "THB", "paid"),
            InternalPaymentRecord(
                "promptpay", "pp_2", Decimal("500.00"), "THB", "paid"
            ),
        ],
        provider_records=[
            ProviderSettlementRecord(
                "stripe", "ch_1", Decimal("1070.00"), "THB", "paid"
            ),
            ProviderSettlementRecord(
                "promptpay", "pp_2", Decimal("490.00"), "THB", "paid"
            ),
        ],
    )
    assert report.matched_count == 1
    assert len(report.discrepancies) == 1
    assert report.discrepancies[0].kind == DiscrepancyKind.amount_mismatch
