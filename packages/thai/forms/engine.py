"""Thai formal document generation engine (DOCX/PDF, BE dates, BahtText)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from packages.thai.dates.buddhist_era import format_thai_date
from packages.thai.forms.disclaimer import ensure_disclaimer, has_disclaimer
from packages.thai.forms.templates import (
    RenderedDocument,
    build_minimal_pdf,
    build_thai_docx,
)
from packages.thai.forms.validators import FormValidationResult, validate_form_data
from packages.thai.numbers.currency_th import format_thb
from packages.thai.numbers.number_words import baht_text


@dataclass(frozen=True, slots=True)
class FormFieldSpec:
    """Field definition in a Thai formal document specification."""

    key: str
    label_th: str
    required: bool = True
    kind: Literal["text", "date", "amount", "tax_id", "national_id"] = "text"


@dataclass(frozen=True, slots=True)
class FormSpec:
    """Declarative specification for rendering a Thai formal document."""

    template_id: str
    title_th: str
    fields: tuple[FormFieldSpec, ...]
    table_columns: tuple[str, ...] = ()
    include_disclaimer: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


def validate_against_spec(
    spec: FormSpec, data: Mapping[str, Any]
) -> FormValidationResult:
    """Validate payload data against a FormSpec."""
    required = [f.key for f in spec.fields if f.required]
    tax_ids = [f.key for f in spec.fields if f.kind == "tax_id"]
    national_ids = [f.key for f in spec.fields if f.kind == "national_id"]
    amounts = [f.key for f in spec.fields if f.kind == "amount"]
    return validate_form_data(
        required,
        data,
        tax_id_fields=tax_ids,
        national_id_fields=national_ids,
        amount_fields=amounts,
    )


def _format_field_value(field_spec: FormFieldSpec, raw: Any) -> str:
    if raw is None:
        return ""
    if field_spec.kind == "date" and isinstance(raw, date):
        return format_thai_date(raw, style="full")
    if field_spec.kind == "amount":
        dec = Decimal(str(raw))
        return f"{format_thb(dec, style='thai')} ({baht_text(dec)})"
    return str(raw)


def render_thai_form(
    spec: FormSpec,
    data: Mapping[str, Any],
    *,
    fmt: Literal["docx", "pdf"] = "docx",
    rows: Sequence[Sequence[Any]] = (),
) -> RenderedDocument:
    """Validate and render a Thai formal document into DOCX or PDF bytes."""
    validation = validate_against_spec(spec, data)
    if not validation.valid:
        msgs = "; ".join(f"{i.field}: {i.message}" for i in validation.issues)
        raise ValueError(f"Form validation failed for {spec.template_id}: {msgs}")

    sections: list[tuple[str, str]] = [
        (f.label_th, _format_field_value(f, data.get(f.key))) for f in spec.fields
    ]
    if spec.table_columns and rows:
        sections.append(("รายการ", " | ".join(spec.table_columns)))
        for idx, row in enumerate(rows, start=1):
            sections.append((f"รายการที่ {idx}", " | ".join(str(c) for c in row)))

    preview_lines = [spec.title_th, *(f"{k}: {v}" for k, v in sections)]
    preview = "\n".join(preview_lines)
    if spec.include_disclaimer:
        preview = ensure_disclaimer(preview)

    if fmt == "docx":
        content = build_thai_docx(spec.title_th, sections)
    elif fmt == "pdf":
        content = build_minimal_pdf(
            spec.title_th,
            [f"{k}: {v}" for k, v in sections],
        )
    else:
        raise ValueError(f"Unsupported output format: {fmt!r}")

    return RenderedDocument(
        template_id=spec.template_id,
        fmt=fmt,
        content_bytes=content,
        text_preview=preview,
        disclaimer_included=has_disclaimer(preview),
        metadata=dict(spec.metadata),
    )


__all__ = [
    "FormFieldSpec",
    "FormSpec",
    "render_thai_form",
    "validate_against_spec",
]
