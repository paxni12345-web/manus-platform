"""Unit tests for html_links_valid checker."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.html_links_valid.checker import (
    HtmlLinksValidChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_html",
        text="HTML internal links valid",
        checker="html_links_valid",
        params=params,
    )


@pytest.mark.unit
async def test_html_links_valid_passes_fragments_and_assets(tmp_path: Path) -> None:
    checker = HtmlLinksValidChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "html_links_valid"

    (tmp_path / "style.css").write_text("body {}", encoding="utf-8")
    html = tmp_path / "index.html"
    html.write_text(
        '<html><head><link rel="stylesheet" href="style.css"></head>'
        '<body><a href="#sec1">ไปส่วนที่ 1</a><h1 id="sec1">หัวข้อ</h1></body></html>',
        encoding="utf-8",
    )

    res1 = await checker.check(
        _criterion({"path": "index.html"}), [], workspace_root=tmp_path
    )
    assert res1.outcome == CheckOutcome.pass_

    res2 = await checker.check(
        _criterion({"html": '<a href="#top">Top</a><div id="top">Hi</div>'}),
        [],
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_html_links_valid_fails_missing_fragment_and_missing_asset(
    tmp_path: Path,
) -> None:
    checker = HtmlLinksValidChecker()

    html = tmp_path / "broken.html"
    html.write_text('<a href="#missing-id">Click</a>', encoding="utf-8")
    res_frag = await checker.check(
        _criterion({"path": "broken.html"}), [], workspace_root=tmp_path
    )
    assert res_frag.outcome == CheckOutcome.fail
    assert res_frag.location == "broken.html:a[href=#missing-id]"

    html2 = tmp_path / "missing_img.html"
    html2.write_text('<img src="charts/nonexistent.png">', encoding="utf-8")
    res_img = await checker.check(
        _criterion({"path": "missing_img.html"}), [], workspace_root=tmp_path
    )
    assert res_img.outcome == CheckOutcome.fail
    assert res_img.location == "missing_img.html:img[src=charts/nonexistent.png]"
