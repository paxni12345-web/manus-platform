"""Unit tests for packages.tools.ext2.thai.thai_form_render."""

from __future__ import annotations

import base64

from packages.tools.base import ToolContext
from packages.tools.ext2.thai.thai_form_render import (
    ThaiFormFieldInput,
    ThaiFormRenderArgs,
    ThaiFormRenderTool,
)


async def test_thai_form_render_tool() -> None:
    tool = ThaiFormRenderTool()
    ctx = ToolContext(task_id="t1")
    res = await tool.run(
        ThaiFormRenderArgs(
            template_id="receipt_01",
            title_th="ใบเสร็จรับเงิน",
            fields=[
                ThaiFormFieldInput(key="payer", label_th="ผู้ชำระเงิน", kind="text"),
                ThaiFormFieldInput(key="amount", label_th="จำนวนเงิน", kind="amount"),
            ],
            data={"payer": "บริษัท เอ จำกัด", "amount": "500.00"},
            fmt="pdf",
        ),
        ctx,
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["disclaimer_included"] is True
    assert "ห้าร้อยบาทถ้วน" in res.output["text_preview"]
    raw_pdf = base64.b64decode(res.output["content_base64"])
    assert raw_pdf.startswith(b"%PDF-1.4")
    assert b"THSarabunNew" in raw_pdf
