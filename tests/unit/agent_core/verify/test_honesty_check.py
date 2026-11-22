"""Unit tests for honesty_check."""

from __future__ import annotations

from packages.agent_core.verify.honesty_check import (
    ExecutionEvidence,
    check_honesty,
)
from packages.contracts.verify import CheckOutcome


def test_honesty_catches_unsupported_claims_and_rewrites() -> None:
    text = "All tests passed and we verified the files before finishing."
    report, result = check_honesty(text, evidence=[])
    assert result.outcome == CheckOutcome.fail
    assert report.unsupported_count == 2
    assert "[unverified claim" in report.rewritten_text


def test_honesty_passes_with_matching_evidence() -> None:
    text = "Tests passed. ทดสอบผ่านแล้ว และตรวจสอบไฟล์แล้ว"
    evidence = [
        ExecutionEvidence(tool_name="run_command", action="pytest", succeeded=True),
        ExecutionEvidence(tool_name="read_file", action="inspect", succeeded=True),
    ]
    report, result = check_honesty(text, evidence=evidence)
    assert result.outcome == CheckOutcome.pass_
    assert report.unsupported_count == 0
    assert report.rewritten_text == text
