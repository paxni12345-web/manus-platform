"""Unit tests for `packages.notifications.templates.renderer`."""

from __future__ import annotations

from packages.notifications.templates.renderer import TemplateRenderer


def test_template_renderer_escapes_html_and_supports_th_en() -> None:
    renderer = TemplateRenderer()
    rendered_en = renderer.render(
        "task_done",
        context={"task_title": "<script>alert(1)</script>"},
        locale="en",
    )
    assert "<script>" not in rendered_en
    assert "&lt;script&gt;" in rendered_en
    assert "has completed" in rendered_en

    rendered_th = renderer.render(
        "task_done", context={"task_title": "สรุปรายงาน"}, locale="th"
    )
    assert "เสร็จสมบูรณ์แล้ว" in rendered_th
