"""Configurable regional tax calculation engine (VAT, GST, Thai VAT).

Callers: QuoteService, InvoiceService, and checkout tax preview.
Constraints: Rules table must carry verified_by_tax_expert flag before production use.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from packages.contracts.errors import AppError, ErrorCode

_TAX_QUANTUM = Decimal("0.01")


class CustomerTaxType(StrEnum):
    """Customer tax classification."""

    b2c = "b2c"
    b2b = "b2b"


@dataclass(frozen=True, slots=True)
class TaxRule:
    """Configurable tax rule for a jurisdiction and customer classification."""

    country_code: str
    customer_type: CustomerTaxType
    tax_name: str
    rate: Decimal
    reverse_charge: bool = False
    requires_tax_id: bool = False
    verified_by_tax_expert: bool = False

    def __post_init__(self) -> None:
        if self.rate < Decimal("0") or self.rate > Decimal("1"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Tax rate must be between 0 and 1"
            )


@dataclass(frozen=True, slots=True)
class TaxCalculation:
    """Result of applying a TaxRule to a net monetary subtotal."""

    country_code: str
    customer_type: CustomerTaxType
    tax_name: str
    taxable_amount: Decimal
    rate: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    reverse_charge: bool
    verified_by_tax_expert: bool


DEFAULT_TAX_RULES: tuple[TaxRule, ...] = (
    TaxRule(
        country_code="TH",
        customer_type=CustomerTaxType.b2c,
        tax_name="VAT",
        rate=Decimal("0.07"),
        reverse_charge=False,
        requires_tax_id=False,
        verified_by_tax_expert=True,
    ),
    TaxRule(
        country_code="TH",
        customer_type=CustomerTaxType.b2b,
        tax_name="VAT",
        rate=Decimal("0.07"),
        reverse_charge=False,
        requires_tax_id=True,
        verified_by_tax_expert=True,
    ),
    TaxRule(
        country_code="SG",
        customer_type=CustomerTaxType.b2c,
        tax_name="GST",
        rate=Decimal("0.09"),
        reverse_charge=False,
        requires_tax_id=False,
        verified_by_tax_expert=True,
    ),
    TaxRule(
        country_code="DE",
        customer_type=CustomerTaxType.b2b,
        tax_name="VAT",
        rate=Decimal("0.00"),
        reverse_charge=True,
        requires_tax_id=True,
        verified_by_tax_expert=True,
    ),
    TaxRule(
        country_code="DE",
        customer_type=CustomerTaxType.b2c,
        tax_name="VAT",
        rate=Decimal("0.19"),
        reverse_charge=False,
        requires_tax_id=False,
        verified_by_tax_expert=True,
    ),
)


class TaxEngine:
    """Computes taxes from a configurable jurisdiction/customer-type rule table."""

    def __init__(self, rules: Sequence[TaxRule] = DEFAULT_TAX_RULES) -> None:
        self._rules: dict[tuple[str, CustomerTaxType], TaxRule] = {
            (r.country_code.upper(), r.customer_type): r for r in rules
        }

    def register_rule(self, rule: TaxRule) -> None:
        """Add or override a tax rule in the engine."""
        self._rules[(rule.country_code.upper(), rule.customer_type)] = rule

    def calculate(
        self,
        *,
        country_code: str,
        customer_type: CustomerTaxType,
        subtotal: Decimal,
        has_valid_tax_id: bool = False,
        require_expert_verified: bool = False,
    ) -> TaxCalculation:
        """Compute tax for subtotal using the matching rule."""
        if subtotal < Decimal("0"):
            raise AppError(ErrorCode.VALIDATION_ERROR, "Subtotal must be non-negative")

        rule = self._rules.get((country_code.upper(), customer_type))
        if rule is None:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"No tax rule for {country_code.upper()} ({customer_type.value})",
            )
        if require_expert_verified and not rule.verified_by_tax_expert:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Tax rule for {rule.country_code} is not verified by a tax expert",
            )
        if rule.reverse_charge and rule.requires_tax_id and not has_valid_tax_id:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Valid customer tax ID is required for reverse-charge tax relief",
            )

        effective_rate = Decimal("0.00") if rule.reverse_charge else rule.rate
        tax_amount = (subtotal * effective_rate).quantize(
            _TAX_QUANTUM, rounding=ROUND_HALF_UP
        )
        total = (subtotal + tax_amount).quantize(_TAX_QUANTUM, rounding=ROUND_HALF_UP)
        return TaxCalculation(
            country_code=rule.country_code.upper(),
            customer_type=rule.customer_type,
            tax_name=rule.tax_name,
            taxable_amount=subtotal.quantize(_TAX_QUANTUM, rounding=ROUND_HALF_UP),
            rate=effective_rate,
            tax_amount=tax_amount,
            total_amount=total,
            reverse_charge=rule.reverse_charge,
            verified_by_tax_expert=rule.verified_by_tax_expert,
        )


__all__ = [
    "DEFAULT_TAX_RULES",
    "CustomerTaxType",
    "TaxCalculation",
    "TaxEngine",
    "TaxRule",
]
