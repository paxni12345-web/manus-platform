"""Unit tests for thai_text_quality checker."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.thai_text_quality.checker import (
    ThaiTextQualityChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_thai",
        text="Thai text quality valid",
        checker="thai_text_quality",
        params=params,
    )


@pytest.mark.unit
async def test_thai_text_quality_passes_formal_and_file_input(tmp_path: Path) -> None:
    checker = ThaiTextQualityChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "thai_text_quality"

    res1 = await checker.check(
        _criterion(
            {
                "text": "รายงานสรุปผลประกอบการไตรมาสที่ 1 ปี 2569 มีอัตราการเติบโตอย่างต่อเนื่อง",
                "min_thai_chars": 20,
                "register": "formal",
            }
        ),
        [],
    )
    assert res1.outcome == CheckOutcome.pass_

    f = tmp_path / "th.txt"
    f.write_text("ข้อมูลตลาดกาแฟไทย", encoding="utf-8")
    res2 = await checker.check(
        _criterion({"path": "th.txt", "min_thai_chars": 5}), [], workspace_root=tmp_path
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_thai_text_quality_fails_mojibake_orphan_mark_and_slang() -> None:
    checker = ThaiTextQualityChecker()

    res_moji = await checker.check(_criterion({"text": "à¸ªà¸§à¸±à¸ªà¸”à¸µครับ"}), [])
    assert res_moji.outcome == CheckOutcome.fail
    assert res_moji.location == "text:char:0"

    res_orphan = await checker.check(_criterion({"text": "สวัสดี ่ครับ"}), [])
    assert res_orphan.outcome == CheckOutcome.fail
    assert res_orphan.location == "text:char:7"

    res_slang = await checker.check(
        _criterion({"text": "สรุปรายงานเสร็จแล้วจ้า", "register": "formal"}), []
    )
    assert res_slang.outcome == CheckOutcome.fail
    assert res_slang.location is not None
