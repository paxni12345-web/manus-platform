"""WorkbookBuilder: compile sheets, tables, safe formulas, formatting, and charts.

Callers: packages/tools/xlsx_create, packages/docgen/__init__.py.
Constraints: Validates every formula cell via formulas.validate_formula.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from openpyxl import Workbook  # type: ignore[import-untyped]

from packages.docgen.xlsx.charts import XlsxChartSpec, add_xlsx_chart
from packages.docgen.xlsx.formatting import (
    apply_number_format,
    freeze_panes,
    style_header_row,
)
from packages.docgen.xlsx.formulas import validate_formula


@dataclass(slots=True)
class SheetSpec:
    """Declarative specification for a single Excel worksheet."""

    name: str
    headers: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    freeze_cell: str | None = "A2"
    formats: dict[str, str] = field(default_factory=dict)
    charts: list[XlsxChartSpec] = field(default_factory=list)


@dataclass(slots=True)
class WorkbookSpec:
    """Declarative specification for an entire .xlsx workbook."""

    theme: str = "clean-light"
    sheets: list[SheetSpec] = field(default_factory=list)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> WorkbookSpec:
        """Parse a dict specification into a WorkbookSpec."""
        sheets: list[SheetSpec] = []
        for idx, s in enumerate(raw.get("sheets", []), start=1):
            if not isinstance(s, Mapping):
                raise ValueError(f"Sheet {idx} must be a mapping")
            charts = [
                XlsxChartSpec(**c)
                for c in s.get("charts", [])
                if isinstance(c, Mapping)
            ]
            sheets.append(
                SheetSpec(
                    name=str(s.get("name", f"Sheet{idx}")),
                    headers=[str(h) for h in s.get("headers", [])],
                    rows=[list(r) for r in s.get("rows", [])],
                    freeze_cell=s.get("freeze_cell", "A2"),
                    formats=dict(s.get("formats", {})),
                    charts=charts,
                )
            )
        return cls(
            theme=str(raw.get("theme", "clean-light")),
            sheets=sheets,
        )


class WorkbookBuilder:
    """Build .xlsx workbooks from WorkbookSpec or dict specifications."""

    def build(self, spec: WorkbookSpec | Mapping[str, Any], output_path: Path) -> Path:
        """Write a formatted .xlsx workbook to output_path and return the path."""
        wb_spec = (
            spec if isinstance(spec, WorkbookSpec) else WorkbookSpec.from_dict(spec)
        )
        wb = Workbook()
        default_ws = wb.active
        if default_ws is not None:
            wb.remove(default_ws)

        for sheet_spec in wb_spec.sheets:
            ws = wb.create_sheet(title=sheet_spec.name[:31])
            if sheet_spec.headers:
                ws.append(sheet_spec.headers)
                style_header_row(ws, row_idx=1, theme=wb_spec.theme)

            for row in sheet_spec.rows:
                checked_row: list[Any] = []
                for val in row:
                    if isinstance(val, str) and val.strip().startswith("="):
                        checked_row.append(validate_formula(val))
                    else:
                        checked_row.append(val)
                ws.append(checked_row)

            if sheet_spec.freeze_cell:
                freeze_panes(ws, sheet_spec.freeze_cell)

            for cell_range, fmt_name in sheet_spec.formats.items():
                apply_number_format(ws, cell_range, fmt_name)

            for chart_spec in sheet_spec.charts:
                add_xlsx_chart(ws, chart_spec)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(output_path)
        return output_path
