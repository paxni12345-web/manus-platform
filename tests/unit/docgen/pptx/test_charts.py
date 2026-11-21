"""Unit tests for packages/docgen/pptx/charts.py."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from packages.docgen.pptx.charts import (
    ChartDataSpec,
    ChartKind,
    ChartSeries,
    build_chart_xml,
)


def test_native_pptx_charts_match_data() -> None:
    kinds: tuple[ChartKind, ...] = ("bar", "line", "pie", "scatter")
    for kind in kinds:
        spec = ChartDataSpec(
            kind=kind,
            title=f"{kind} Revenue",
            categories=["Q1", "Q2", "Q3"],
            series=[ChartSeries(name="2026", values=[10.0, 20.0, 30.0])],
        )
        xml_str = build_chart_xml(spec)
        root = ET.fromstring(xml_str)  # noqa: S314
        assert root.tag.endswith("chartSpace")
        assert f"{kind} Revenue" in xml_str
        assert "30.0" in xml_str
