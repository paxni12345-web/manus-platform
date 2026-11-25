"""Unit tests for Thai document template social_security_worksheet."""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

import docx
import pytest

from packages.thai.forms.disclaimer import DISCLAIMER_TH, has_disclaimer
from packages.thai.forms.templates.social_security_worksheet.render import (
    REQUIRED_FIELDS,
    TEMPLATE_ID,
    load_spec,
    render,
    validate,
)

SAMPLE_PATH = (
    Path(__file__).resolve().parents[6]
    / "packages/thai/forms/templates/social_security_worksheet/sample.json"
)


def _load_sample() -> dict[str, object]:
    data = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


@pytest.mark.unit
def test_social_security_worksheet_spec_and_sample_valid() -> None:
    spec = load_spec()
    assert spec["template_id"] == TEMPLATE_ID
    sample = _load_sample()
    result = validate(sample)
    assert result.valid, result.issues


@pytest.mark.unit
def test_social_security_worksheet_render_docx_and_pdf() -> None:
    sample = _load_sample()

    doc_res = render(sample, fmt="docx")
    assert doc_res.template_id == TEMPLATE_ID
    assert doc_res.fmt == "docx"
    assert doc_res.disclaimer_included is True
    assert has_disclaimer(doc_res.text_preview)
    assert DISCLAIMER_TH in doc_res.text_preview

    parsed = docx.Document(BytesIO(doc_res.content_bytes))
    full_docx_text = "\n".join(p.text for p in parsed.paragraphs)
    assert DISCLAIMER_TH in full_docx_text
    normal_style = parsed.styles["Normal"]
    assert normal_style is not None
    assert normal_style.font.name == "TH Sarabun New"

    pdf_res = render(sample, fmt="pdf")
    assert pdf_res.template_id == TEMPLATE_ID
    assert pdf_res.fmt == "pdf"
    assert pdf_res.disclaimer_included is True
    assert pdf_res.content_bytes.startswith(b"%PDF-1.4")
    assert b"THSarabunNew" in pdf_res.content_bytes
    assert b"%%EOF" in pdf_res.content_bytes


@pytest.mark.unit
def test_social_security_worksheet_missing_required_fails_cleanly() -> None:
    sample = _load_sample()
    first_field = REQUIRED_FIELDS[0]
    sample.pop(first_field)
    result = validate(sample)
    assert not result.valid
    assert any(issue.field == first_field for issue in result.issues)
    with pytest.raises(ValueError, match=first_field):
        render(sample, fmt="docx")
