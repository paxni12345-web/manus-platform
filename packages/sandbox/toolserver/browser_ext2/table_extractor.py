"""Structured table extractor for HTML, div-grid, and virtualized tables.

Callers: browser_ext2 virtualized_table pattern.
Constraints: ADR-003 compliant; deduplicates overlapping virtual scroll windows.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from bs4 import BeautifulSoup


@dataclass(frozen=True, slots=True)
class ExtractedTable:
    """Normalized table with headers and ordered data rows."""

    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    source_kind: str


def _clean_cell(text: str) -> str:
    return " ".join(text.split())


def extract_html_tables(html: str) -> list[ExtractedTable]:
    """Extract standard HTML <table> elements into structured ExtractedTable objects."""
    soup = BeautifulSoup(html, "html.parser")
    tables: list[ExtractedTable] = []

    for tbl in soup.find_all("table"):
        headers: list[str] = []
        rows: list[tuple[str, ...]] = []

        thead = tbl.find("thead")
        if thead is not None:
            for th in thead.find_all(["th", "td"]):
                headers.append(_clean_cell(th.get_text(" ", strip=True)))

        for tr in tbl.find_all("tr"):
            if thead is not None and tr.parent == thead:
                continue
            ths = tr.find_all("th")
            tds = tr.find_all("td")
            if ths and not tds and not headers:
                headers = [_clean_cell(c.get_text(" ", strip=True)) for c in ths]
                continue
            cells = [_clean_cell(c.get_text(" ", strip=True)) for c in (tds or ths)]
            if cells:
                rows.append(tuple(cells))

        tables.append(
            ExtractedTable(
                headers=tuple(headers),
                rows=tuple(rows),
                source_kind="html_table",
            )
        )
    return tables


def extract_div_grid(html: str) -> ExtractedTable | None:
    """Extract an ARIA role=grid / role=table div-based grid."""
    soup = BeautifulSoup(html, "html.parser")
    grid = soup.find(role=["grid", "table"])
    if grid is None:
        return None

    headers: list[str] = []
    rows: list[tuple[str, ...]] = []
    for row_el in grid.find_all(role="row"):
        col_headers = row_el.find_all(role="columnheader")
        if col_headers and not headers:
            headers = [_clean_cell(c.get_text(" ", strip=True)) for c in col_headers]
            continue
        cells = row_el.find_all(role=["gridcell", "cell"])
        if cells:
            rows.append(tuple(_clean_cell(c.get_text(" ", strip=True)) for c in cells))
    return ExtractedTable(
        headers=tuple(headers),
        rows=tuple(rows),
        source_kind="div_grid",
    )


def merge_virtualized_windows(
    windows_html: Sequence[str],
) -> ExtractedTable:
    """Merge multiple virtualized-scroll HTML snapshots into a complete table."""
    headers: tuple[str, ...] = ()
    by_row_index: dict[int, tuple[str, ...]] = {}
    ordered_fallback: list[tuple[str, ...]] = []
    seen_fallback: set[tuple[str, ...]] = set()

    for chunk in windows_html:
        soup = BeautifulSoup(chunk, "html.parser")
        if not headers:
            hdrs = soup.find_all(role="columnheader")
            if hdrs:
                headers = tuple(_clean_cell(h.get_text(" ", strip=True)) for h in hdrs)
            else:
                tbl = soup.find("table")
                if tbl is not None:
                    ths = tbl.find_all("th")
                    if ths:
                        headers = tuple(
                            _clean_cell(t.get_text(" ", strip=True)) for t in ths
                        )

        row_els = [el for el in soup.find_all(True) if el.has_attr("data-row-index")]
        if row_els:
            for row_el in row_els:
                idx = int(str(row_el["data-row-index"]))
                cells = row_el.find_all(role=["gridcell", "cell"]) or row_el.find_all(
                    ["td", "div"]
                )
                vals = tuple(_clean_cell(c.get_text(" ", strip=True)) for c in cells)
                if vals and idx not in by_row_index:
                    by_row_index[idx] = vals
        else:
            for extracted_tbl in extract_html_tables(chunk):
                for r in extracted_tbl.rows:
                    if r not in seen_fallback:
                        seen_fallback.add(r)
                        ordered_fallback.append(r)

    if by_row_index:
        rows = tuple(by_row_index[i] for i in sorted(by_row_index))
    else:
        rows = tuple(ordered_fallback)

    return ExtractedTable(
        headers=headers,
        rows=rows,
        source_kind="virtualized_table",
    )
