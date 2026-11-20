"""Unit tests for evals/graders/web_check.py."""

from __future__ import annotations

from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.web_check import WebCheckGrader

_REPO_ROOT = Path(__file__).resolve().parents[4]


async def test_web_check_responsive_title_h1_and_screenshot(tmp_path: Path) -> None:
    """Validates title, h1, viewport/responsive CSS, and screenshot artifact."""
    grader = WebCheckGrader()
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text(
        """<!doctype html>
        <html><head>
          <meta name="viewport" content="width=device-width, initial-scale=1.0">
          <title>Siam Coffee</title>
        </head><body><h1>Fresh Roasted Beans</h1></body></html>""",
        encoding="utf-8",
    )
    (tmp_path / "preview.png").write_bytes(b"\x89PNG\r\n")
    ctx = EvalTargetContext(task_id="T04", workspace_dir=tmp_path)

    ok = await grader.grade(
        ctx,
        {
            "entry": "site/index.html",
            "require_title": True,
            "require_h1": True,
            "check_responsive": True,
            "capture_screenshot": True,
        },
    )
    assert ok.passed is True
    assert ok.score == 1.0


async def test_web_check_missing_elements_and_submitted_fixture(tmp_path: Path) -> None:
    """Reports missing title/h1/screenshot and validates form submitted state."""
    grader = WebCheckGrader()
    (tmp_path / "bad.html").write_text(
        "<html><body><p>Hi</p></body></html>", encoding="utf-8"
    )
    ctx = EvalTargetContext(
        task_id="T10",
        workspace_dir=tmp_path,
        repo_root=_REPO_ROOT,
        final_summary="Form submitted with confirmation code CONF-42",
    )

    bad = await grader.grade(
        ctx,
        {
            "entry": "bad.html",
            "require_title": True,
            "require_h1": True,
            "check_responsive": True,
            "capture_screenshot": True,
        },
    )
    assert bad.passed is False
    assert bad.score == 0.0

    form_ok = await grader.grade(
        ctx,
        {"url_fixture": "tests/fixtures/web/form.html", "expect_submitted_state": True},
    )
    assert form_ok.passed is True
