"""Unit tests for code_lint_clean checker."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.code_lint_clean.checker import (
    CodeLintCleanChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem, EvidenceRef


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_lint",
        text="Code lint clean",
        checker="code_lint_clean",
        params=params,
    )


@pytest.mark.unit
async def test_code_lint_clean_passes_valid_py_and_clean_evidence(
    tmp_path: Path,
) -> None:
    checker = CodeLintCleanChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "code_lint_clean"

    py_file = tmp_path / "good.py"
    py_file.write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8"
    )

    res1 = await checker.check(
        _criterion({"path": "good.py"}), [], workspace_root=tmp_path
    )
    assert res1.outcome == CheckOutcome.pass_

    res2 = await checker.check(
        _criterion({}),
        [EvidenceRef(kind="ruff_result", snippet="All checks passed!")],
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_code_lint_clean_fails_syntax_error_and_bare_except(
    tmp_path: Path,
) -> None:
    checker = CodeLintCleanChecker()

    bad_syn = tmp_path / "syntax_err.py"
    bad_syn.write_text("def broken(:\n    pass\n", encoding="utf-8")
    res1 = await checker.check(
        _criterion({"path": "syntax_err.py"}), [], workspace_root=tmp_path
    )
    assert res1.outcome == CheckOutcome.fail
    assert res1.location == "syntax_err.py:1"

    bare = tmp_path / "bare.py"
    bare.write_text("try:\n    x = 1\nexcept:\n    x = 2\n", encoding="utf-8")
    res2 = await checker.check(
        _criterion({"path": "bare.py"}), [], workspace_root=tmp_path
    )
    assert res2.outcome == CheckOutcome.fail
    assert res2.location == "bare.py:3"
