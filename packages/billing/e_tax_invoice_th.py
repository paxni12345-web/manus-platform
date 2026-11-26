"""Thai e-Tax Invoice / e-Receipt payload builder and authorized provider port.

Callers: InvoiceService and Thai billing compliance workers.
Constraints: Strict Decimal VAT (7% default); validates RD/ETDA mandatory fields.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Protocol

from packages.billing.tax_ids import validate_thai_tax_id
from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode

_QUANTUM = Decimal("0.01")


class ETaxDocumentType(StrEnum):
    """Thai Revenue Department / ETDA e-Tax document type codes."""

    tax_invoice = "388"
    receipt = "T03"
    credit_note = "81"
    debit_note = "80"


@dataclass(frozen=True, slots=True)
class ETaxParty:
    """Seller or buyer legal entity details for Thai e-Tax submission."""

    name: str
    tax_id: str
    branch_code: str = "00000"
    address: str = ""


@dataclass(frozen=True, slots=True)
class ETaxLineItem:
    """Single line item on a Thai e-Tax invoice."""

    description: str
    quantity: Decimal
    unit_price: Decimal

    @property
    def line_total(self) -> Decimal:
        """Return rounded line total."""
        return (self.quantity * self.unit_price).quantize(
            _QUANTUM, rounding=ROUND_HALF_UP
        )


@dataclass(frozen=True, slots=True)
class ETaxInvoiceRequest:
    """Validated Thai e-Tax Invoice payload ready for authorized provider API."""

    document_number: str
    document_type: ETaxDocumentType
    issue_date: datetime
    seller: ETaxParty
    buyer: ETaxParty
    items: tuple[ETaxLineItem, ...]
    currency: str = "THB"
    vat_rate: Decimal = Decimal("0.07")
    subtotal: Decimal = Decimal("0.00")
    vat_amount: Decimal = Decimal("0.00")
    grand_total: Decimal = Decimal("0.00")


@dataclass(frozen=True, slots=True)
class ETaxSubmissionResult:
    """Response from an authorized Thai e-Tax service provider."""

    provider_ref: str
    document_number: str
    status: str
    submitted_at: datetime


class ETaxProviderPort(Protocol):
    """Port for submitting e-Tax payloads to an RD-authorized service provider."""

    async def submit(self, payload: ETaxInvoiceRequest) -> ETaxSubmissionResult:
        """Submit an e-Tax document and return provider tracking reference."""


def build_etax_invoice(
    *,
    document_number: str,
    document_type: ETaxDocumentType,
    seller: ETaxParty,
    buyer: ETaxParty,
    items: tuple[ETaxLineItem, ...],
    issue_date: datetime | None = None,
    vat_rate: Decimal = Decimal("0.07"),
) -> ETaxInvoiceRequest:
    """Validate mandatory RD/ETDA fields and compute exact VAT totals."""
    if not document_number.strip():
        raise AppError(ErrorCode.VALIDATION_ERROR, "document_number is required")
    if not items:
        raise AppError(ErrorCode.VALIDATION_ERROR, "At least one line item is required")
    if not validate_thai_tax_id(seller.tax_id):
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "Invalid seller 13-digit Thai Tax ID"
        )
    if len(seller.branch_code) != 5 or not seller.branch_code.isdigit():
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "Seller branch_code must be 5 digits"
        )
    if not buyer.name.strip() or not buyer.tax_id.strip():
        raise AppError(ErrorCode.VALIDATION_ERROR, "Buyer name and tax_id are required")

    subtotal = sum((item.line_total for item in items), Decimal("0.00")).quantize(
        _QUANTUM, rounding=ROUND_HALF_UP
    )
    vat_amount = (subtotal * vat_rate).quantize(_QUANTUM, rounding=ROUND_HALF_UP)
    grand_total = (subtotal + vat_amount).quantize(_QUANTUM, rounding=ROUND_HALF_UP)

    return ETaxInvoiceRequest(
        document_number=document_number.strip(),
        document_type=document_type,
        issue_date=issue_date or utc_now(),
        seller=seller,
        buyer=buyer,
        items=items,
        vat_rate=vat_rate,
        subtotal=subtotal,
        vat_amount=vat_amount,
        grand_total=grand_total,
    )


__all__ = [
    "ETaxDocumentType",
    "ETaxInvoiceRequest",
    "ETaxLineItem",
    "ETaxParty",
    "ETaxProviderPort",
    "ETaxSubmissionResult",
    "build_etax_invoice",
]
