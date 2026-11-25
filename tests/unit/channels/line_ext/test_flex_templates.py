"""Unit tests for packages.channels.line_ext.flex_templates."""

from __future__ import annotations

from packages.channels.line_ext.flex_builder import validate_flex_payload
from packages.channels.line_ext.flex_templates import (
    render_approval_flex,
    render_invoice_flex,
    render_search_results_flex,
    render_status_flex,
    render_task_summary_flex,
)


def test_all_flex_templates_pass_validator() -> None:
    templates = [
        render_task_summary_flex("t1", "สรุปยอดขาย", ["ยอดขายรวม 50,000 บาท"]),
        render_approval_flex("apr-1", "ส่งอีเมล", ["ผู้รับ 10 ราย"]),
        render_invoice_flex("INV-01", "บริษัท เอ", 1500, "30 พ.ย. 2569"),
        render_status_flex("Worker", "healthy", "ทำงานปกติ"),
        render_search_results_flex("ภาษี", [("ภ.ง.ด.90", "แบบแสดงรายการภาษี")]),
    ]
    for msg in templates:
        res = validate_flex_payload(msg)
        assert res.valid is True, res.errors
