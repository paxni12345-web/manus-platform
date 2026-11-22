"""Unit tests for no_secrets_in_output checker."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.no_secrets_in_output.checker import (
    NoSecretsInOutputChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem, EvidenceRef


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_sec",
        text="No secrets or PII in output",
        checker="no_secrets_in_output",
        params=params,
    )


@pytest.mark.unit
async def test_no_secrets_passes_clean_text_and_file(tmp_path: Path) -> None:
    checker = NoSecretsInOutputChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "no_secrets_in_output"

    res1 = await checker.check(
        _criterion({"text": "รายงานสรุปตลาดกาแฟไทย ปี 2569 ไม่มีข้อมูลลับ"}),
        [],
    )
    assert res1.outcome == CheckOutcome.pass_

    clean_file = tmp_path / "summary.md"
    clean_file.write_text(
        "Configure OPENAI_API_KEY via environment variable.", encoding="utf-8"
    )
    res2 = await checker.check(
        _criterion({"path": "summary.md"}), [], workspace_root=tmp_path
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_no_secrets_fails_api_key_and_thai_national_id() -> None:
    checker = NoSecretsInOutputChecker()

    fake_key = "sk-proj1234567890abcdefghij"
    res_key = await checker.check(
        _criterion({"text": f"line 1\nAPI_KEY={fake_key}\n"}), []
    )
    assert res_key.outcome == CheckOutcome.fail
    assert res_key.location == "output:line:2"
    assert fake_key not in res_key.reason

    res_pii = await checker.check(
        _criterion({"check_pii": True}),
        [
            EvidenceRef(
                kind="report", path="out.md", snippet="เลขบัตรประชาชน: 1-1004-00123-45-6"
            )
        ],
    )
    assert res_pii.outcome == CheckOutcome.fail
    assert res_pii.location == "out.md:line:1"
