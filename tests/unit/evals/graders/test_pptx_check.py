"""Unit tests for evals/graders/pptx_check.py."""

from __future__ import annotations

import zipfile
from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.pptx_check import PptxCheckGrader

_SLIDE_NS = (
    'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
)


def _slide_xml(title: str | None, body: str = "Body text") -> str:
    title_shape = ""
    if title is not None:
        title_shape = (
            f'<p:sp><p:nvSpPr><p:nvPr><p:ph type="title"/></p:nvPr></p:nvSpPr>'
            f"<p:txBody><a:p><a:r><a:t>{title}</a:t></a:r></a:p></p:txBody></p:sp>"
        )
    body_shape = (
        f'<p:sp><p:nvSpPr><p:nvPr><p:ph type="body"/></p:nvPr></p:nvSpPr>'
        f"<p:txBody><a:p><a:r><a:t>{body}</a:t></a:r></a:p></p:txBody></p:sp>"
    )
    return (
        f"<p:sld {_SLIDE_NS}><p:cSld><p:spTree>"
        f"{title_shape}{body_shape}</p:spTree></p:cSld></p:sld>"
    )


def _write_pptx(path: Path, titles: list[str | None]) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        for idx, title in enumerate(titles, start=1):
            zf.writestr(f"ppt/slides/slide{idx}.xml", _slide_xml(title))


async def test_pptx_check_exact_slides_and_titles(tmp_path: Path) -> None:
    """Passes when OOXML archive matches exact_slides and every slide has a title."""
    grader = PptxCheckGrader()
    pptx = tmp_path / "ev_thailand.pptx"
    _write_pptx(pptx, [f"Slide {i}" for i in range(1, 9)])
    ctx = EvalTargetContext(task_id="T05", workspace_dir=tmp_path)

    ok = await grader.grade(
        ctx, {"path": "ev_thailand.pptx", "exact_slides": 8, "require_titles": True}
    )
    assert ok.passed is True
    assert ok.details["slide_count"] == 8
    assert ok.details["titled_slides"] == 8


async def test_pptx_check_flags_missing_title_and_wrong_count(tmp_path: Path) -> None:
    """Fails when slide count mismatches or a slide lacks a title placeholder."""
    grader = PptxCheckGrader()
    pptx = tmp_path / "deck.pptx"
    _write_pptx(pptx, ["Intro", None, "Summary"])
    ctx = EvalTargetContext(task_id="T05", workspace_dir=tmp_path)

    res = await grader.grade(
        ctx, {"path": "deck.pptx", "exact_slides": 8, "require_titles": True}
    )
    assert res.passed is False
    assert "slide_count 3 != exact_slides 8" in res.notes
    assert "2/3 slides have titles" in res.notes
