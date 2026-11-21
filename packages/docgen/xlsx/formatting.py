"""XLSX number/date formatting, header styling, conditional formatting, freeze panes.

Callers: docgen/xlsx/builder.py.
Constraints: Uses openpyxl styles and conditional formatting rules.
"""

from __future__ import annotations

from typing import Final

from openpyxl.formatting.rule import CellIsRule  # type: ignore[import-untyped]
from openpyxl.styles import Font, PatternFill  # type: ignore[import-untyped]
from openpyxl.worksheet.worksheet import Worksheet  # type: ignore[import-untyped]

from packages.docgen.common.theme import Theme, get_theme

NUMBER_FORMATS: Final[dict[str, str]] = {
    "integer": "#,##0",
    "decimal": "#,##0.00",
    "currency_thb": "฿#,##0.00",
    "currency_usd": "$#,##0.00",
    "percent": "0.00%",
    "date": "yyyy-mm-dd",
    "datetime": "yyyy-mm-dd hh:mm",
}


def style_header_row(
    ws: Worksheet,
    row_idx: int = 1,
    *,
    theme: Theme | str | None = None,
) -> None:
    """Apply Theme primary fill and bold font to the worksheet header row."""
    resolved = theme if isinstance(theme, Theme) else get_theme(theme)
    fill_hex = resolved.colors.primary.lstrip("#").upper()
    font_hex = resolved.colors.background.lstrip("#").upper()
    fill = PatternFill(start_color=fill_hex, end_color=fill_hex, fill_type="solid")
    font = Font(name=resolved.fonts.heading, bold=True, color=font_hex)
    for cell in ws[row_idx]:
        cell.fill = fill
        cell.font = font


def apply_number_format(
    ws: Worksheet,
    cell_range: str,
    fmt_name_or_code: str,
) -> None:
    """Apply a named or custom Excel number format across cell_range."""
    fmt_code = NUMBER_FORMATS.get(fmt_name_or_code, fmt_name_or_code)
    for row in ws[cell_range]:
        for cell in row:
            cell.number_format = fmt_code


def apply_conditional_highlight(
    ws: Worksheet,
    cell_range: str,
    *,
    operator: str = "greaterThan",
    formula: list[str] | None = None,
    fill_hex: str = "DCFCE7",
) -> None:
    """Add a CellIsRule conditional formatting highlight to cell_range."""
    cleaned = fill_hex.lstrip("#").upper()
    fill = PatternFill(start_color=cleaned, end_color=cleaned, fill_type="solid")
    rule = CellIsRule(
        operator=operator,
        formula=formula or ["0"],
        stopIfTrue=False,
        fill=fill,
    )
    ws.conditional_formatting.add(cell_range, rule)


def freeze_panes(ws: Worksheet, cell: str = "A2") -> None:
    """Freeze rows/columns above and to the left of cell."""
    ws.freeze_panes = cell
