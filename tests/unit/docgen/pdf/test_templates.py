"""Unit tests for packages/docgen/pdf/templates.py."""

from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader

from packages.docgen.pdf.builder import PdfBuilder
from packages.docgen.pdf.templates import PDF_TEMPLATES, render_pdf_template


def test_all_pdf_templates_render_and_build(tmp_path: Path) -> None:
    samples: dict[str, dict[str, object]] = {
        "report": {
            "title": "Annual Report",
            "cover": True,
            "subtitle": "2026",
            "sections": [{"heading": "Summary", "body": "All targets met."}],
        },
        "letter": {
            "date": "2026-11-21",
            "recipient": "Director",
            "subject": "Proposal",
            "body": "Please review.",
            "sender": "Team",
        },
        "quote": {
            "quote_number": "Q-100",
            "client": "Acme",
            "items": [{"name": "License", "qty": 2, "price": 500}],
            "total": "1000",
        },
        "resume": {
            "name": "Alex",
            "contact": "alex@example.com",
            "summary": "Platform Engineer",
            "experience": [{"role": "Senior Eng", "details": "Built systems."}],
        },
    }
    for tpl in PDF_TEMPLATES:
        spec = render_pdf_template(tpl, samples[tpl])
        out = tmp_path / f"{tpl}.pdf"
        PdfBuilder().build(spec, out)
        reader = PdfReader(str(out))
        assert len(reader.pages) >= 1

    with pytest.raises(ValueError, match="Unknown PDF template"):
        render_pdf_template("unknown", {})
