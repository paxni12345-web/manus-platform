"""Unit tests for requirement_coverage checker."""

from __future__ import annotations

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.requirement_coverage.checker import (
    RequirementCoverageChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem, EvidenceRef


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_req",
        text="All user requirements covered",
        checker="requirement_coverage",
        params=params,
    )


@pytest.mark.unit
async def test_requirement_coverage_passes_all_covered_en_and_th() -> None:
    checker = RequirementCoverageChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "requirement_coverage"

    res1 = await checker.check(
        _criterion(
            {
                "requirements": [
                    {
                        "id": "R1",
                        "description": "Market size",
                        "keywords": ["market size"],
                    },
                    {
                        "id": "R2",
                        "description": "PDF output",
                        "keywords": ["pdf"],
                        "required_deliverable": "report.pdf",
                    },
                ],
                "report_text": "The market size is 65B THB. Attached report.pdf.",
                "deliverables": ["report.pdf"],
            }
        ),
        [],
    )
    assert res1.outcome == CheckOutcome.pass_

    res2 = await checker.check(
        _criterion(
            {
                "requirements": [
                    {
                        "id": "R1",
                        "description": "สรุปตลาดกาแฟไทย",
                        "keywords": ["กาแฟไทย"],
                    },
                    {"id": "R2", "description": "ข้อเสนอแนะ", "keywords": ["ข้อเสนอแนะ"]},
                ]
            }
        ),
        [EvidenceRef(kind="report", snippet="สรุปตลาดกาแฟไทย และข้อเสนอแนะเชิงกลยุทธ์")],
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_requirement_coverage_fails_missing_item_and_missing_deliverable() -> (
    None
):
    checker = RequirementCoverageChecker()

    res_missing = await checker.check(
        _criterion(
            {
                "requirements": [
                    {"id": "R1", "description": "Overview", "keywords": ["overview"]},
                    {"id": "R2", "description": "Risks", "keywords": ["risks"]},
                    {"id": "R3", "description": "Pricing", "keywords": ["pricing"]},
                ],
                "report_text": "Overview and Risks are included.",
            }
        ),
        [],
    )
    assert res_missing.outcome == CheckOutcome.fail
    assert res_missing.location == "req:R3"

    res_deliv = await checker.check(
        _criterion(
            {
                "requirements": [
                    {
                        "id": "R1",
                        "description": "Export Excel",
                        "keywords": ["excel"],
                        "required_deliverable": "budget.xlsx",
                    }
                ],
                "report_text": "Excel summary below.",
                "deliverables": ["summary.md"],
            }
        ),
        [],
    )
    assert res_deliv.outcome == CheckOutcome.fail
    assert res_deliv.location == "req:R1"
