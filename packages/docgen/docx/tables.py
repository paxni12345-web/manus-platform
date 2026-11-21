"""DOCX table builder with repeated header rows and explicit column widths.

Callers: docgen/docx/builder.py.
Constraints: Sets w:tblHeader on header row so headers repeat across page breaks.
"""

from __future__ import annotations

from collections.abc import Sequence

from docx.document import Document as DocxDocument
from docx.oxml import OxmlElement
from docx.shared import Cm
from docx.table import Table


def _mark_repeat_header(row: object) -> None:
    tr = getattr(row, "_tr", None)
    if tr is None:
        return
    tr_pr = tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tr_pr.append(tbl_header)


def add_styled_table(
    doc: DocxDocument,
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    *,
    col_widths_cm: Sequence[float] | None = None,
    repeat_header: bool = True,
) -> Table:
    """Create a DOCX table with optional repeated header row and column widths."""
    num_cols = max(len(headers), max((len(r) for r in rows), default=0), 1)
    table = doc.add_table(rows=1 + len(rows), cols=num_cols)
    table.style = "Table Grid"
    table.autofit = False

    if repeat_header:
        _mark_repeat_header(table.rows[0])

    for c_idx in range(num_cols):
        cell = table.rows[0].cells[c_idx]
        cell.text = str(headers[c_idx]) if c_idx < len(headers) else ""
        if cell.paragraphs and cell.paragraphs[0].runs:
            cell.paragraphs[0].runs[0].bold = True

    for r_idx, row_data in enumerate(rows, start=1):
        for c_idx in range(num_cols):
            val = str(row_data[c_idx]) if c_idx < len(row_data) else ""
            table.rows[r_idx].cells[c_idx].text = val

    if col_widths_cm:
        for c_idx, width_cm in enumerate(col_widths_cm[:num_cols]):
            width = Cm(width_cm)
            for row in table.rows:
                row.cells[c_idx].width = width
            if c_idx < len(table.columns):
                table.columns[c_idx].width = width

    return table  # type: ignore[no-any-return]
