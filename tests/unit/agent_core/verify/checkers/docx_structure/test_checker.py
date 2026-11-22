"""Unit tests for docx_structure checker."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.docx_structure.checker import (
    DocxStructureChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem, EvidenceRef


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_docx",
        text="DOCX structure valid",
        checker="docx_structure",
        params=params,
    )


@pytest.mark.unit
async def test_docx_structure_passes_valid_and_thai_docx(tmp_path: Path) -> None:
    checker = DocxStructureChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "docx_structure"

    doc_path = tmp_path / "report.docx"
    doc = Document()
    doc.add_heading("Executive Summary", level=1)
    doc.add_paragraph("Key findings are summarized below.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Metric"
    table.cell(0, 1).text = "Value"
    doc.save(str(doc_path))

    res1 = await checker.check(
        _criterion({"path": "report.docx", "min_headings": 1, "min_tables": 1}),
        [],
        workspace_root=tmp_path,
    )
    assert res1.outcome == CheckOutcome.pass_

    thai_path = tmp_path / "thai.docx"
    tdoc = Document()
    tdoc.add_heading("บทสรุปผู้บริหาร", level=1)
    tdoc.add_paragraph("รายงานวิเคราะห์ตลาดกาแฟไทยประจำปี 2569")
    tdoc.save(str(thai_path))

    res2 = await checker.check(
        _criterion({"required_headings": ["บทสรุปผู้บริหาร"]}),
        [EvidenceRef(kind="docx", path="thai.docx")],
        workspace_root=tmp_path,
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_docx_structure_fails_corrupt_and_mojibake(tmp_path: Path) -> None:
    checker = DocxStructureChecker()

    corrupt = tmp_path / "broken.docx"
    corrupt.write_bytes(b"not a real docx zip")
    res_corrupt = await checker.check(
        _criterion({"path": "broken.docx"}), [], workspace_root=tmp_path
    )
    assert res_corrupt.outcome == CheckOutcome.fail
    assert res_corrupt.location == "broken.docx"

    garbled = tmp_path / "garbled.docx"
    gdoc = Document()
    gdoc.add_heading("หัวข้อ", level=1)
    gdoc.add_paragraph("ข้อความเพี้ยน à¸ªà¸§à¸±à¸ªà¸”à¸µ")
    gdoc.save(str(garbled))

    res_garbled = await checker.check(
        _criterion({"path": "garbled.docx", "check_thai": True}),
        [],
        workspace_root=tmp_path,
    )
    assert res_garbled.outcome == CheckOutcome.fail
    assert res_garbled.location == "garbled.docx:paragraph:2"
