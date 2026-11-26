"""Unit tests for Thai e-Tax invoice payload builder."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.billing.e_tax_invoice_th import (
    ETaxDocumentType,
    ETaxLineItem,
    ETaxParty,
    build_etax_invoice,
)
from packages.contracts.errors import AppError


def _valid_thai_id(prefix12: str = "010555601234") -> str:
    digits = [int(ch) for ch in prefix12]
    check = (11 - (sum(digits[i] * (13 - i) for i in range(12)) % 11)) % 10
    return f"{prefix12}{check}"


def test_build_etax_invoice_computes_vat_and_mandatory_fields() -> None:
    seller = ETaxParty(
        name="Manus Thailand Co., Ltd.",
        tax_id=_valid_thai_id(),
        branch_code="00000",
        address="Bangkok",
    )
    buyer = ETaxParty(
        name="Customer Corp",
        tax_id=_valid_thai_id("010555609999"),
        branch_code="00001",
    )
    req = build_etax_invoice(
        document_number="ETAX-2026-0001",
        document_type=ETaxDocumentType.tax_invoice,
        seller=seller,
        buyer=buyer,
        items=(
            ETaxLineItem(
                description="Pro Subscription",
                quantity=Decimal("2"),
                unit_price=Decimal("500.00"),
            ),
        ),
    )
    assert req.subtotal == Decimal("1000.00")
    assert req.vat_amount == Decimal("70.00")
    assert req.grand_total == Decimal("1070.00")
    assert req.document_type == ETaxDocumentType.tax_invoice


def test_invalid_seller_tax_id_or_branch_rejected() -> None:
    seller = ETaxParty(name="Bad Seller", tax_id="123", branch_code="00000")
    buyer = ETaxParty(name="Customer", tax_id="0105556012340")
    with pytest.raises(AppError):
        build_etax_invoice(
            document_number="ETAX-2026-0002",
            document_type=ETaxDocumentType.receipt,
            seller=seller,
            buyer=buyer,
            items=(
                ETaxLineItem(
                    description="Item",
                    quantity=Decimal("1"),
                    unit_price=Decimal("100.00"),
                ),
            ),
        )
