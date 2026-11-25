"""Thai document template renderer for service_agreement_th.

Title: สัญญาบริการ

Callers: packages/thai/forms/engine.py and tests.
Constraints: Rank-2 pure library; always validates input and embeds DISCLAIMER_TH.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any, Final, Literal

import yaml

from packages.thai.forms.disclaimer import (
    DISCLAIMER_TH,
    ensure_disclaimer,
    has_disclaimer,
)
from packages.thai.forms.templates import (
    RenderedDocument,
    build_minimal_pdf,
    build_thai_docx,
)
from packages.thai.forms.validators import FormValidationResult, validate_form_data

TEMPLATE_ID: Final[str] = "service_agreement_th"
TITLE_TH: Final[str] = "สัญญาบริการ"
SPEC_PATH: Final[Path] = Path(__file__).with_name("spec.yaml")
REQUIRED_FIELDS: Final[tuple[str, ...]] = (
    "agreement_no",
    "effective_date",
    "client_name",
    "client_tax_id",
    "provider_name",
    "provider_tax_id",
    "scope_of_work",
    "service_fee_thb",
    "duration_months",
)
TAX_ID_FIELDS: Final[tuple[str, ...]] = ("client_tax_id", "provider_tax_id")
NATIONAL_ID_FIELDS: Final[tuple[str, ...]] = ()
AMOUNT_FIELDS: Final[tuple[str, ...]] = ("service_fee_thb", "duration_months")
BAHT_FIELDS: Final[frozenset[str]] = frozenset(["service_fee_thb"])
COUNT_UNITS: Final[dict[str, str]] = {"duration_months": "เดือน"}
FIELD_LABELS: Final[tuple[tuple[str, str], ...]] = (
    ("เลขที่สัญญา", "agreement_no"),
    ("วันที่มีผลบังคับใช้", "effective_date"),
    ("ผู้ว่าจ้าง", "client_name"),
    ("เลขประจำตัวผู้เสียภาษี (ผู้ว่าจ้าง)", "client_tax_id"),
    ("ผู้รับจ้าง", "provider_name"),
    ("เลขประจำตัวผู้เสียภาษี (ผู้รับจ้าง)", "provider_tax_id"),
    ("ขอบเขตงานบริการ", "scope_of_work"),
    ("ค่าบริการรวม", "service_fee_thb"),
    ("ระยะเวลาสัญญา", "duration_months"),
)

_TH_DIGITS: Final[tuple[str, ...]] = (
    "ศูนย์",
    "หนึ่ง",
    "สอง",
    "สาม",
    "สี่",
    "ห้า",
    "หก",
    "เจ็ด",
    "แปด",
    "เก้า",
)
_TH_UNITS: Final[tuple[str, ...]] = ("", "สิบ", "ร้อย", "พัน", "หมื่น", "แสน")


def _int_to_thai(num: int) -> str:
    if num == 0:
        return "ศูนย์"
    if num >= 1_000_000:
        high = _int_to_thai(num // 1_000_000)
        low = num % 1_000_000
        return f"{high}ล้าน" + (_int_to_thai(low) if low else "")
    digits = str(num)
    length = len(digits)
    parts: list[str] = []
    for idx, ch in enumerate(digits):
        d = int(ch)
        if d == 0:
            continue
        pos = length - idx - 1
        if pos == 1 and d == 1:
            parts.append("สิบ")
        elif pos == 1 and d == 2:
            parts.append("ยี่สิบ")
        elif pos == 0 and d == 1 and length > 1:
            parts.append("เอ็ด")
        else:
            parts.append(_TH_DIGITS[d] + _TH_UNITS[pos])
    return "".join(parts)


def _baht_text(amount: Decimal) -> str:
    quantized = amount.quantize(Decimal("0.01"))
    baht = int(quantized)
    satang = int((quantized - baht) * 100)
    baht_str = f"{_int_to_thai(baht)}บาท"
    if satang == 0:
        return f"{baht_str}ถ้วน"
    return f"{baht_str}{_int_to_thai(satang)}สตางค์"


def _format_value(key: str, val: Any) -> str:
    if isinstance(val, list):
        return "; ".join(str(item) for item in val)
    if key in BAHT_FIELDS:
        dec = Decimal(str(val))
        return f"{dec:,.2f} บาท ({_baht_text(dec)})"
    if key in COUNT_UNITS:
        num = int(Decimal(str(val)))
        return f"{num:,} {COUNT_UNITS[key]} ({_int_to_thai(num)}{COUNT_UNITS[key]})"
    return str(val)


def load_spec() -> dict[str, Any]:
    """Load the YAML template specification for this form."""
    loaded = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"Invalid spec.yaml for {TEMPLATE_ID}")
    return loaded


def validate(payload: Mapping[str, Any]) -> FormValidationResult:
    """Validate payload fields, checksums, and non-negative numeric amounts."""
    return validate_form_data(
        REQUIRED_FIELDS,
        payload,
        tax_id_fields=TAX_ID_FIELDS,
        national_id_fields=NATIONAL_ID_FIELDS,
        amount_fields=AMOUNT_FIELDS,
    )


def render(
    payload: Mapping[str, Any],
    fmt: Literal["docx", "pdf"] = "docx",
) -> RenderedDocument:
    """Render template into DOCX or PDF bytes with Thai font and disclaimer."""
    if fmt not in ("docx", "pdf"):
        raise ValueError(f"Unsupported output format: {fmt}")

    result = validate(payload)
    if not result.valid:
        summary = "; ".join(
            f"{issue.field}: {issue.message}" for issue in result.issues
        )
        raise ValueError(f"Validation failed for {TEMPLATE_ID}: {summary}")

    sections: list[tuple[str, str]] = [
        (label, _format_value(key, payload[key])) for label, key in FIELD_LABELS
    ]
    lines = [f"{label}: {value}" for label, value in sections]
    text_preview = ensure_disclaimer("\n".join([TITLE_TH, *lines]))

    if fmt == "docx":
        content_bytes = build_thai_docx(TITLE_TH, sections, font_name="TH Sarabun New")
    else:
        content_bytes = build_minimal_pdf(TITLE_TH, lines, font_name="THSarabunNew")

    return RenderedDocument(
        template_id=TEMPLATE_ID,
        fmt=fmt,
        content_bytes=content_bytes,
        text_preview=text_preview,
        disclaimer_included=has_disclaimer(text_preview)
        and DISCLAIMER_TH in text_preview,
        metadata={
            "title_th": TITLE_TH,
            "spec_version": "1.0",
            "font_docx": "TH Sarabun New",
            "font_pdf": "THSarabunNew",
        },
    )


__all__ = [
    "REQUIRED_FIELDS",
    "TEMPLATE_ID",
    "TITLE_TH",
    "load_spec",
    "render",
    "validate",
]
