"""Unit tests for pure-Python PDF 1.4 invoice generator."""

from __future__ import annotations

import io
from decimal import Decimal

from pypdf import PdfReader

from packages.billing.invoice_pdf import InvoicePdfData, PdfLineItem, render_invoice_pdf


def test_render_invoice_pdf_valid_structure_thai_metadata_and_totals() -> None:
    data = InvoicePdfData(
        invoice_number="INV-2026-0042",
        issuer_name="บริษัท มานัส จำกัด",
        customer_name="สมชาย ใจดี",
        currency="THB",
        items=(
            PdfLineItem("AI Credits", Decimal("2"), Decimal("150.00")),
            PdfLineItem("Sandbox Hours", Decimal("5"), Decimal("20.00")),
        ),
        tax_amount=Decimal("28.00"),
    )
    assert data.subtotal == Decimal("400.00")
    assert data.total == Decimal("428.00")

    pdf_bytes = render_invoice_pdf(data)
    assert pdf_bytes.startswith(b"%PDF-1.4")
    assert b"/Type /Catalog" in pdf_bytes
    assert b"/ToUnicode" in pdf_bytes

    reader = PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) == 1
    assert reader.metadata is not None
    assert reader.metadata.author == "บริษัท มานัส จำกัด"
    assert reader.metadata.subject == "สมชาย ใจดี"

    text = reader.pages[0].extract_text()
    assert "INV-2026-0042" in text
    assert "400.00 THB" in text
    assert "28.00 THB" in text
    assert "428.00 THB" in text
