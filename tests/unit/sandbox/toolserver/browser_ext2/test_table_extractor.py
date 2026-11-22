"""Unit tests for browser_ext2.table_extractor."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.table_extractor import (
    extract_div_grid,
    extract_html_tables,
    merge_virtualized_windows,
)


def test_virtualized_table_merges_overlapping_windows_without_duplicates() -> None:
    win1 = """
    <div role="grid">
      <div role="row">
        <div role="columnheader">ID</div>
        <div role="columnheader">Item</div>
      </div>
      <div role="row" data-row-index="0">
        <div role="gridcell">1</div><div role="gridcell">Alpha</div>
      </div>
      <div role="row" data-row-index="1">
        <div role="gridcell">2</div><div role="gridcell">Beta</div>
      </div>
    </div>
    """
    win2 = """
    <div role="grid">
      <div role="row" data-row-index="1">
        <div role="gridcell">2</div><div role="gridcell">Beta</div>
      </div>
      <div role="row" data-row-index="2">
        <div role="gridcell">3</div><div role="gridcell">Gamma</div>
      </div>
      <div role="row" data-row-index="3">
        <div role="gridcell">4</div><div role="gridcell">Delta</div>
      </div>
    </div>
    """
    merged = merge_virtualized_windows([win1, win2])
    assert merged.headers == ("ID", "Item")
    assert merged.rows == (
        ("1", "Alpha"),
        ("2", "Beta"),
        ("3", "Gamma"),
        ("4", "Delta"),
    )


def test_extracts_html_table_and_div_grid() -> None:
    html = (
        "<table><thead><tr><th>Name</th><th>Qty</th></tr></thead>"
        "<tbody><tr><td>Pen</td><td>5</td></tr></tbody></table>"
    )
    tables = extract_html_tables(html)
    assert len(tables) == 1
    assert tables[0].headers == ("Name", "Qty")
    assert tables[0].rows == (("Pen", "5"),)

    grid_html = (
        '<div role="grid">'
        '<div role="row"><div role="columnheader">K</div></div>'
        '<div role="row"><div role="gridcell">V</div></div>'
        "</div>"
    )
    grid = extract_div_grid(grid_html)
    assert grid is not None
    assert grid.rows == (("V",),)
