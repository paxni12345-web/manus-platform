"""Unit tests for packages.thai.forms.engine."""

from __future__ import annotations

from datetime import date

from packages.thai.forms.engine import FormFieldSpec, FormSpec, render_thai_form


def test_render_thai_form_docx_and_pdf() -> None:
    spec = FormSpec(
        template_id="receipt_test",
        title_th="ใบเสร็จรับเงิน",
        fields=(
            FormFieldSpec("payer_name", "ชื่อผู้ชำระเงิน", kind="text"),
            FormFieldSpec("issue_date", "วันที่ออกเอกสาร", kind="date"),
            FormFieldSpec("total_amount", "จำนวนเงินรวม", kind="amount"),
        ),
    )
    data = {
        "payer_name": "บริษัท ทดสอบ จำกัด",
        "issue_date": date(2026, 11, 23),
        "total_amount": "1500.00",
    }
    docx_doc = render_thai_form(spec, data, fmt="docx")
    assert docx_doc.content_bytes[:2] == b"PK"
    assert docx_doc.disclaimer_included is True
    assert "พ.ศ. 2569" in docx_doc.text_preview
    assert "หนึ่งพันห้าร้อยบาทถ้วน" in docx_doc.text_preview

    pdf_doc = render_thai_form(spec, data, fmt="pdf")
    assert pdf_doc.content_bytes.startswith(b"%PDF-1.4")
    assert b"THSarabunNew" in pdf_doc.content_bytes
    assert pdf_doc.disclaimer_included is True
