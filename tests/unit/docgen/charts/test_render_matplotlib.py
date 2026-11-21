"""Unit tests for packages/docgen/charts/render_matplotlib.py."""

from __future__ import annotations

from pathlib import Path

from packages.docgen.charts.render_matplotlib import render_chart_matplotlib


def test_render_svg_preserves_thai_labels_and_png_writes_valid_header(
    tmp_path: Path,
) -> None:
    spec = {
        "type": "bar",
        "title": "ยอดขายรายไตรมาส",
        "labels": ["ไตรมาส 1", "ไตรมาส 2"],
        "series": [{"name": "รายได้", "values": [120, 180]}],
    }
    svg_path = tmp_path / "chart.svg"
    render_chart_matplotlib(spec, svg_path, fmt="svg")
    svg_text = svg_path.read_text(encoding="utf-8")
    assert "Noto Sans Thai" in svg_text
    assert "ยอดขายรายไตรมาส" in svg_text
    assert "ไตรมาส 1" in svg_text

    png_path = tmp_path / "chart.png"
    render_chart_matplotlib(spec, png_path, fmt="png")
    assert png_path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
