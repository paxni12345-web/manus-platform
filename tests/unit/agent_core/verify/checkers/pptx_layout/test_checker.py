"""Unit tests for pptx_layout checker."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.pptx_layout.checker import PptxLayoutChecker
from packages.contracts.verify import CheckOutcome, CriteriaItem


def _make_pptx(path: Path, slides: list[tuple[str, str, str]]) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        for idx, (text, bg, fg) in enumerate(slides, start=1):
            xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<p:sld xmlns:a="http://schemas.open'
                'xmlformats.org/drawingml/2006/main" '
                'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                "<p:cSld>"
                f"<p:bg><p:bgPr><a:solidFill><a:srgbClr va"
                f'l="{bg}"/></a:solidFill></p:bgPr></p:bg>'
                "<p:spTree><p:sp><p:txBody><a:p><a:r>"
                f'<a:rPr><a:solidFill><a:srgbClr val="{fg}"/></a:solidFill></a:rPr>'
                f"<a:t>{text}</a:t>"
                "</a:r></a:p></p:txBody></p:sp></p:spTree>"
                "</p:cSld></p:sld>"
            )
            zf.writestr(f"ppt/slides/slide{idx}.xml", xml)


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_pptx",
        text="PPTX layout valid",
        checker="pptx_layout",
        params=params,
    )


@pytest.mark.unit
async def test_pptx_layout_passes_valid_and_thai_deck(tmp_path: Path) -> None:
    checker = PptxLayoutChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "pptx_layout"

    p1 = tmp_path / "deck.pptx"
    _make_pptx(
        p1, [("Title Slide", "FFFFFF", "111111"), ("Summary", "FFFFFF", "000000")]
    )
    res1 = await checker.check(
        _criterion({"path": "deck.pptx", "exact_slides": 2}),
        [],
        workspace_root=tmp_path,
    )
    assert res1.outcome == CheckOutcome.pass_

    p2 = tmp_path / "thai_deck.pptx"
    _make_pptx(p2, [("ภาพรวมตลาดกาแฟไทย", "000000", "FFFFFF")])
    res2 = await checker.check(
        _criterion({"path": "thai_deck.pptx", "min_slides": 1}),
        [],
        workspace_root=tmp_path,
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_pptx_layout_fails_overflow_and_low_contrast(tmp_path: Path) -> None:
    checker = PptxLayoutChecker()

    overflow_p = tmp_path / "overflow.pptx"
    _make_pptx(
        overflow_p, [("Ok", "FFFFFF", "000000"), ("ก" * 1500, "FFFFFF", "000000")]
    )
    res_over = await checker.check(
        _criterion({"path": "overflow.pptx", "max_chars_per_slide": 500}),
        [],
        workspace_root=tmp_path,
    )
    assert res_over.outcome == CheckOutcome.fail
    assert res_over.location == "overflow.pptx:slide:2"

    low_c = tmp_path / "contrast.pptx"
    _make_pptx(low_c, [("Invisible text", "FFFFFF", "EEEEEE")])
    res_con = await checker.check(
        _criterion({"path": "contrast.pptx", "min_contrast": 4.5}),
        [],
        workspace_root=tmp_path,
    )
    assert res_con.outcome == CheckOutcome.fail
    assert res_con.location == "contrast.pptx:slide:1"
