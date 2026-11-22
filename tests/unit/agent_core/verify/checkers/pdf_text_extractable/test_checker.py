"""Unit tests for pdf_text_extractable checker."""

from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfWriter

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.pdf_text_extractable.checker import (
    PdfTextExtractableChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem


def _write_minimal_pdf(path: Path, pages_text: list[str]) -> None:
    """Create a valid PDF with selectable Helvetica ASCII text via pypdf."""
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    for text in pages_text:
        page = writer.add_blank_page(width=612, height=792)
        if text:
            font_dict = DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                }
            )
            fonts = DictionaryObject({NameObject("/F1"): writer._add_object(font_dict)})
            resources = DictionaryObject({NameObject("/Font"): fonts})
            page[NameObject("/Resources")] = resources
            stream = DecodedStreamObject()
            escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream.set_data(
                f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
            )
            page[NameObject("/Contents")] = writer._add_object(stream)
    with path.open("wb") as fh:
        writer.write(fh)


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_pdf",
        text="PDF text extractable",
        checker="pdf_text_extractable",
        params=params,
    )


@pytest.mark.unit
async def test_pdf_passes_multi_page_and_single_page(tmp_path: Path) -> None:
    checker = PdfTextExtractableChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "pdf_text_extractable"

    p1 = tmp_path / "report.pdf"
    _write_minimal_pdf(p1, ["Page 1 Executive Summary", "Page 2 Market Data"])
    res1 = await checker.check(
        _criterion({"path": "report.pdf", "exact_pages": 2, "min_chars": 10}),
        [],
        workspace_root=tmp_path,
    )
    assert res1.outcome == CheckOutcome.pass_

    p2 = tmp_path / "one.pdf"
    _write_minimal_pdf(p2, ["Single page report content"])
    res2 = await checker.check(
        _criterion({"path": "one.pdf", "min_pages": 1}), [], workspace_root=tmp_path
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_pdf_fails_blank_pdf_and_page_count_mismatch(tmp_path: Path) -> None:
    checker = PdfTextExtractableChecker()

    blank = tmp_path / "blank.pdf"
    _write_minimal_pdf(blank, [""])
    res_blank = await checker.check(
        _criterion({"path": "blank.pdf", "min_chars": 5}), [], workspace_root=tmp_path
    )
    assert res_blank.outcome == CheckOutcome.fail
    assert res_blank.location == "blank.pdf:page:1"

    short = tmp_path / "short.pdf"
    _write_minimal_pdf(short, ["Only one page"])
    res_short = await checker.check(
        _criterion({"path": "short.pdf", "min_pages": 4}), [], workspace_root=tmp_path
    )
    assert res_short.outcome == CheckOutcome.fail
    assert res_short.location == "short.pdf:pages"
