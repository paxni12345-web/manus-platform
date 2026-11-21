"""Unit tests for packages/docgen/xlsx/charts.py."""

from __future__ import annotations

from openpyxl import Workbook  # type: ignore[import-untyped]

from packages.docgen.xlsx.charts import XlsxChartSpec, add_xlsx_chart


def test_xlsx_chart_added_with_data_reference() -> None:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["Month", "Sales"])
    ws.append(["Jan", 100])
    ws.append(["Feb", 150])

    chart = add_xlsx_chart(
        ws,
        XlsxChartSpec(
            kind="bar",
            title="Monthly Sales",
            min_col=2,
            min_row=1,
            max_col=2,
            max_row=3,
        ),
    )
    assert len(ws._charts) == 1  # noqa: SLF001
    assert getattr(chart, "title", None) is not None
