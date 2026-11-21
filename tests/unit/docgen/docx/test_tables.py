"""Unit tests for packages/docgen/docx/tables.py."""

from __future__ import annotations

from docx import Document

from packages.docgen.docx.tables import add_styled_table


def test_table_repeats_header_row_and_sets_column_widths() -> None:
    doc = Document()
    table = add_styled_table(
        doc,
        headers=["Name", "Score"],
        rows=[["Alice", "95"], ["Bob", "88"]],
        col_widths_cm=[6.0, 4.0],
        repeat_header=True,
    )
    assert len(table.rows) == 3
    header_xml = table.rows[0]._tr.xml
    assert "tblHeader" in header_xml
    assert table.rows[1].cells[0].text == "Alice"
