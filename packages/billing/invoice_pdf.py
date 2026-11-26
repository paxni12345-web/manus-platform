"""Pure-Python minimal PDF 1.4 invoice/receipt generator (Thai & English metadata).

Callers: InvoiceService and Thai e-Tax receipt download endpoints.
Constraints: No reportlab dependency; accounting totals match InvoiceData Decimals.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from packages.contracts.errors import AppError, ErrorCode

_QUANTUM = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class PdfLineItem:
    """Single invoice line item rendered into PDF."""

    description: str
    quantity: Decimal
    unit_price: Decimal

    @property
    def amount(self) -> Decimal:
        """Return exact quantized line amount."""
        return (self.quantity * self.unit_price).quantize(
            _QUANTUM, rounding=ROUND_HALF_UP
        )


@dataclass(frozen=True, slots=True)
class InvoicePdfData:
    """Structured invoice data for PDF rendering."""

    invoice_number: str
    issuer_name: str
    customer_name: str
    currency: str
    items: tuple[PdfLineItem, ...]
    tax_amount: Decimal = Decimal("0.00")

    @property
    def subtotal(self) -> Decimal:
        """Return exact sum of line item amounts."""
        return sum((i.amount for i in self.items), Decimal("0.00")).quantize(
            _QUANTUM, rounding=ROUND_HALF_UP
        )

    @property
    def total(self) -> Decimal:
        """Return exact grand total (subtotal + tax_amount)."""
        return (self.subtotal + self.tax_amount).quantize(
            _QUANTUM, rounding=ROUND_HALF_UP
        )


def _pdf_utf16_hex(text: str) -> str:
    """Encode arbitrary Unicode (including Thai) as PDF UTF-16BE hex string."""
    encoded = b"\xfe\xff" + text.encode("utf-16-be")
    return f"<{encoded.hex().upper()}>"


def _ascii_safe(text: str) -> str:
    """Escape PDF literal string parentheses and backslashes for WinAnsi content."""
    safe = text.encode("ascii", "replace").decode("ascii")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_tounicode_cmap() -> bytes:
    """Minimal ToUnicode CMap mapping ASCII 0x20-0x7E cleanly."""
    lines = [
        "/CIDInit /ProcSet findresource begin",
        "12 dict begin",
        "begincmap",
        "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
        "/CMapName /Adobe-Identity-UCS def",
        "/CMapType 2 def",
        "1 begincodespacerange",
        "<20> <7E>",
        "endcodespacerange",
        "1 beginbfrange",
        "<20> <7E> <0020>",
        "endbfrange",
        "endcmap",
        "CMapName currentdict /CMap defineresource pop",
        "end",
        "end",
    ]
    return ("\n".join(lines) + "\n").encode("ascii")


def render_invoice_pdf(data: InvoicePdfData) -> bytes:
    """Generate a valid minimal %PDF-1.4 document with UTF-16BE metadata and totals."""
    if not data.invoice_number.strip():
        raise AppError(ErrorCode.VALIDATION_ERROR, "invoice_number is required")
    if not data.items:
        raise AppError(ErrorCode.VALIDATION_ERROR, "At least one item is required")

    content_lines = [
        "BT",
        "/F1 14 Tf",
        "50 770 Td",
        (
            f"({_ascii_safe(data.issuer_name)} - "
            f"Invoice {_ascii_safe(data.invoice_number)}) Tj"
        ),
        "/F1 10 Tf",
        "0 -22 Td",
        f"(Customer: {_ascii_safe(data.customer_name)}) Tj",
    ]
    for item in data.items:
        line = (
            f"{_ascii_safe(item.description)} | qty={item.quantity} | "
            f"unit={item.unit_price} | amt={item.amount} {data.currency.upper()}"
        )
        content_lines.extend(["0 -16 Td", f"({line}) Tj"])

    content_lines.extend(
        [
            "0 -22 Td",
            f"(Subtotal: {data.subtotal} {data.currency.upper()}) Tj",
            "0 -16 Td",
            f"(Tax: {data.tax_amount.quantize(_QUANTUM)} {data.currency.upper()}) Tj",
            "0 -16 Td",
            f"(Total: {data.total} {data.currency.upper()}) Tj",
            "ET",
        ]
    )
    stream_bytes = ("\n".join(content_lines) + "\n").encode("latin-1", "replace")
    cmap_bytes = _build_tounicode_cmap()

    objects: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        (
            b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
            b"/Encoding /WinAnsiEncoding /ToUnicode 6 0 R >>\nendobj\n"
        ),
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"endstream\nendobj\n"
        ),
        (
            f"6 0 obj\n<< /Length {len(cmap_bytes)} >>\nstream\n".encode("ascii")
            + cmap_bytes
            + b"endstream\nendobj\n"
        ),
        (
            f"7 0 obj\n<< /Title {_pdf_utf16_hex(data.invoice_number)} "
            f"/Author {_pdf_utf16_hex(data.issuer_name)} "
            f"/Subject {_pdf_utf16_hex(data.customer_name)} >>\nendobj\n"
        ).encode("ascii"),
    ]

    buf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 7 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(buf)


__all__ = ["InvoicePdfData", "PdfLineItem", "render_invoice_pdf"]
