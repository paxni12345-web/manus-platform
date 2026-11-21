"""Native openpyxl chart builder for XLSX worksheets.

Callers: docgen/xlsx/builder.py.
Constraints: Supports bar, line, pie, and scatter charts with data references.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from openpyxl.chart import (  # type: ignore[import-untyped]
    BarChart,
    LineChart,
    PieChart,
    Reference,
    ScatterChart,
)
from openpyxl.worksheet.worksheet import Worksheet  # type: ignore[import-untyped]

XlsxChartKind = Literal["bar", "line", "pie", "scatter"]


@dataclass(frozen=True, slots=True)
class XlsxChartSpec:
    """Specification for embedding a native chart on an openpyxl Worksheet."""

    kind: XlsxChartKind
    title: str
    min_col: int
    min_row: int
    max_col: int
    max_row: int
    cat_col: int = 1
    anchor: str = "E2"


def add_xlsx_chart(ws: Worksheet, spec: XlsxChartSpec) -> object:
    """Create and attach a native Excel chart to ws at spec.anchor."""
    data_ref = Reference(
        ws,
        min_col=spec.min_col,
        min_row=spec.min_row,
        max_col=spec.max_col,
        max_row=spec.max_row,
    )
    cats_ref = Reference(
        ws,
        min_col=spec.cat_col,
        min_row=spec.min_row + 1,
        max_row=spec.max_row,
    )

    chart: BarChart | LineChart | PieChart | ScatterChart
    if spec.kind == "bar":
        chart = BarChart()
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
    elif spec.kind == "line":
        chart = LineChart()
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
    elif spec.kind == "pie":
        chart = PieChart()
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
    else:
        chart = ScatterChart()
        chart.add_data(data_ref, titles_from_data=True)

    chart.title = spec.title
    ws.add_chart(chart, spec.anchor)
    return chart
