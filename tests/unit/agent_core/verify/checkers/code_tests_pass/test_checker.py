"""Unit tests for code_tests_pass checker."""

from __future__ import annotations

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.code_tests_pass.checker import (
    CodeTestsPassChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem, EvidenceRef


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_tests",
        text="Delivered code tests pass",
        checker="code_tests_pass",
        params=params,
    )


@pytest.mark.unit
async def test_code_tests_pass_passes_with_evidence_and_params() -> None:
    checker = CodeTestsPassChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "code_tests_pass"

    res1 = await checker.check(
        _criterion({}),
        [
            EvidenceRef(
                kind="pytest_result",
                path="tests/test_api.py",
                snippet="12 passed in 0.42s",
            )
        ],
    )
    assert res1.outcome == CheckOutcome.pass_

    res2 = await checker.check(
        _criterion({"test_results": {"exit_code": 0, "passed": 5, "failed": 0}}),
        [],
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_code_tests_pass_fails_on_failures_and_uncertain_when_missing() -> None:
    checker = CodeTestsPassChecker()

    res_fail_ev = await checker.check(
        _criterion({}),
        [
            EvidenceRef(
                kind="pytest_result",
                path="tests/test_auth.py",
                snippet="1 failed, 4 passed in 0.50s",
            )
        ],
    )
    assert res_fail_ev.outcome == CheckOutcome.fail
    assert res_fail_ev.location == "tests/test_auth.py"

    res_fail_params = await checker.check(
        _criterion(
            {
                "test_results": {
                    "exit_code": 1,
                    "passed": 3,
                    "failed": 1,
                    "target": "tests/unit",
                }
            }
        ),
        [],
    )
    assert res_fail_params.outcome == CheckOutcome.fail
    assert res_fail_params.location == "tests/unit"

    res_uncertain = await checker.check(_criterion({}), [])
    assert res_uncertain.outcome == CheckOutcome.uncertain
