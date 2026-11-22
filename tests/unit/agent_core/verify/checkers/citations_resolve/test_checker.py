"""Unit tests for citations_resolve checker."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.citations_resolve.checker import (
    CitationsResolveChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem, EvidenceRef


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_cite",
        text="Citations resolve to evidence",
        checker="citations_resolve",
        params=params,
    )


@pytest.mark.unit
async def test_citations_resolve_passes_url_and_thai_local_source(
    tmp_path: Path,
) -> None:
    checker = CitationsResolveChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "citations_resolve"

    res1 = await checker.check(
        _criterion(
            {
                "citations": [
                    {
                        "source_url": "https://example.org/coffee-2026",
                        "quote": "Thailand coffee market grew 8.5%",
                    }
                ]
            }
        ),
        [
            EvidenceRef(
                kind="web",
                source_url="https://example.org/coffee-2026",
                snippet="In 2026, the Thailand coffee market grew 8.5% year-over-year.",
            )
        ],
    )
    assert res1.outcome == CheckOutcome.pass_

    src = tmp_path / "source_th.txt"
    src.write_text("มูลค่าตลาดกาแฟไทยอยู่ที่ 65,000 ล้านบาท", encoding="utf-8")
    res2 = await checker.check(
        _criterion(
            {"citations": [{"path": "source_th.txt", "quote": "65,000 ล้านบาท"}]}
        ),
        [EvidenceRef(kind="file", path="source_th.txt")],
        workspace_root=tmp_path,
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_citations_resolve_fails_missing_source_and_quote_mismatch() -> None:
    checker = CitationsResolveChecker()

    res_missing = await checker.check(
        _criterion(
            {
                "citations": [
                    {"source_url": "https://missing.example/report", "quote": "foo"}
                ]
            }
        ),
        [],
    )
    assert res_missing.outcome == CheckOutcome.fail
    assert res_missing.location == "https://missing.example/report"

    res_mismatch = await checker.check(
        _criterion(
            {
                "citations": [
                    {
                        "source_url": "https://example.org/doc",
                        "quote": "Revenue tripled in Q4",
                    }
                ]
            }
        ),
        [
            EvidenceRef(
                kind="web",
                source_url="https://example.org/doc",
                snippet="Revenue remained flat in Q4.",
            )
        ],
    )
    assert res_mismatch.outcome == CheckOutcome.fail
    assert res_mismatch.location == "https://example.org/doc"
