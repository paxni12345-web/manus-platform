"""Standardized LINE Flex Message templates for task, approval, invoice, status."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from packages.channels.line_ext.flex_builder import (
    build_flex_bubble,
    build_flex_carousel,
    build_flex_message,
)
from packages.thai.numbers.currency_th import format_thb


def render_task_summary_flex(
    task_id: str,
    title: str,
    summary_lines: Sequence[str],
) -> dict[str, Any]:
    """Render a Flex card summarizing a completed task."""
    bubble = build_flex_bubble(
        title=f"สรุปงานเสร็จ: {title}",
        subtitle=f"รหัสงาน: {task_id}",
        body_lines=summary_lines,
    )
    return build_flex_message(f"สรุปงานเสร็จ: {title}", bubble)


def render_approval_flex(
    approval_id: str,
    action_label: str,
    details: Sequence[str],
) -> dict[str, Any]:
    """Render a Flex card requesting user approval with approve/reject postbacks."""
    actions = [
        {
            "type": "button",
            "style": "primary",
            "action": {
                "type": "postback",
                "label": "อนุมัติ",
                "data": f"approve:{approval_id}",
            },
        },
        {
            "type": "button",
            "style": "secondary",
            "action": {
                "type": "postback",
                "label": "ปฏิเสธ",
                "data": f"reject:{approval_id}",
            },
        },
    ]
    bubble = build_flex_bubble(
        title=f"ขออนุมัติ: {action_label}",
        subtitle=f"รหัสคำขอ: {approval_id}",
        body_lines=details,
        footer_actions=actions,
    )
    return build_flex_message(f"ขออนุมัติ: {action_label}", bubble)


def render_invoice_flex(
    invoice_no: str,
    customer_name: str,
    amount_thb: Decimal | str | float | int,
    due_date_th: str,
) -> dict[str, Any]:
    """Render a Thai invoice summary Flex card."""
    bubble = build_flex_bubble(
        title=f"ใบแจ้งหนี้ #{invoice_no}",
        subtitle=f"ลูกค้า: {customer_name}",
        body_lines=[
            f"ยอดชำระ: {format_thb(amount_thb, style='thai')}",
            f"ครบกำหนด: {due_date_th}",
        ],
    )
    return build_flex_message(f"ใบแจ้งหนี้ #{invoice_no}", bubble)


def render_status_flex(service_name: str, status: str, detail: str) -> dict[str, Any]:
    """Render a concise service/job status Flex card."""
    bubble = build_flex_bubble(
        title=f"สถานะ: {service_name}",
        subtitle=status,
        body_lines=[detail],
    )
    return build_flex_message(f"สถานะ {service_name}: {status}", bubble)


def render_search_results_flex(
    query: str,
    results: Sequence[tuple[str, str]],
) -> dict[str, Any]:
    """Render search results as a Flex Carousel (up to 10 bubbles)."""
    bubbles = [
        build_flex_bubble(title=title, body_lines=[snippet])
        for title, snippet in results[:10]
    ]
    if not bubbles:
        bubbles = [build_flex_bubble(title="ไม่พบผลลัพธ์", body_lines=[f"คำค้น: {query}"])]
    carousel = build_flex_carousel(bubbles)
    return build_flex_message(f"ผลการค้นหา: {query}", carousel)


__all__ = [
    "render_approval_flex",
    "render_invoice_flex",
    "render_search_results_flex",
    "render_status_flex",
    "render_task_summary_flex",
]
