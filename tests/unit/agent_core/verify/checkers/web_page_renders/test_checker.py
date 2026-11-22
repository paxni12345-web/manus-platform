"""Unit tests for web_page_renders checker."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.web_page_renders.checker import (
    WebPageRendersChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem, EvidenceRef


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_web",
        text="Web page renders cleanly",
        checker="web_page_renders",
        params=params,
    )


@pytest.mark.unit
async def test_web_page_renders_passes_valid_html_and_selectors(tmp_path: Path) -> None:
    checker = WebPageRendersChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "web_page_renders"

    page = tmp_path / "app.html"
    page.write_text(
        "<html><body><main><h1>แดชบอร์ดยอดขาย</h1></main></body></html>",
        encoding="utf-8",
    )
    res1 = await checker.check(
        _criterion({"path": "app.html", "required_selectors": ["main h1"]}),
        [],
        workspace_root=tmp_path,
    )
    assert res1.outcome == CheckOutcome.pass_

    res2 = await checker.check(
        _criterion({"http_status": 200}),
        [EvidenceRef(kind="dom_snapshot", snippet="<body><p>Loaded</p></body>")],
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_web_page_renders_fails_console_error_and_empty_body(
    tmp_path: Path,
) -> None:
    checker = WebPageRendersChecker()

    res_err = await checker.check(
        _criterion({"html": "<body><p>Hi</p></body>"}),
        [
            EvidenceRef(
                kind="browser_console", snippet="Uncaught TypeError: x is undefined"
            )
        ],
    )
    assert res_err.outcome == CheckOutcome.fail
    assert res_err.location == "console:1"

    empty = tmp_path / "empty.html"
    empty.write_text("<html><body>   </body></html>", encoding="utf-8")
    res_empty = await checker.check(
        _criterion({"path": "empty.html"}), [], workspace_root=tmp_path
    )
    assert res_empty.outcome == CheckOutcome.fail
    assert res_empty.location == "empty.html:body"
