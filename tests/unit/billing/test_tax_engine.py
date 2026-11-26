"""Unit tests for configurable regional tax engine."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.billing.tax_engine import CustomerTaxType, TaxEngine, TaxRule
from packages.contracts.errors import AppError


def test_thai_vat_and_singapore_gst_rules() -> None:
    engine = TaxEngine()
    th_res = engine.calculate(
        country_code="TH",
        customer_type=CustomerTaxType.b2c,
        subtotal=Decimal("1000.00"),
    )
    assert th_res.tax_name == "VAT"
    assert th_res.tax_amount == Decimal("70.00")
    assert th_res.total_amount == Decimal("1070.00")

    sg_res = engine.calculate(
        country_code="SG",
        customer_type=CustomerTaxType.b2c,
        subtotal=Decimal("100.00"),
    )
    assert sg_res.tax_name == "GST"
    assert sg_res.tax_amount == Decimal("9.00")


def test_reverse_charge_requires_valid_tax_id() -> None:
    engine = TaxEngine()
    with pytest.raises(AppError):
        engine.calculate(
            country_code="DE",
            customer_type=CustomerTaxType.b2b,
            subtotal=Decimal("500.00"),
            has_valid_tax_id=False,
        )
    res = engine.calculate(
        country_code="DE",
        customer_type=CustomerTaxType.b2b,
        subtotal=Decimal("500.00"),
        has_valid_tax_id=True,
    )
    assert res.reverse_charge is True
    assert res.tax_amount == Decimal("0.00")


def test_unverified_rule_blocked_when_expert_verification_required() -> None:
    engine = TaxEngine()
    engine.register_rule(
        TaxRule(
            country_code="JP",
            customer_type=CustomerTaxType.b2c,
            tax_name="JCT",
            rate=Decimal("0.10"),
            verified_by_tax_expert=False,
        )
    )
    with pytest.raises(AppError):
        engine.calculate(
            country_code="JP",
            customer_type=CustomerTaxType.b2c,
            subtotal=Decimal("100.00"),
            require_expert_verified=True,
        )
