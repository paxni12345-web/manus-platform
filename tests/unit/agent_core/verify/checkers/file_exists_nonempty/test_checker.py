"""Unit tests for file_exists_nonempty checker."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.file_exists_nonempty.checker import (
    FileExistsNonemptyChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem, EvidenceRef


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_file",
        text="Files exist and are non-empty",
        checker="file_exists_nonempty",
        params=params,
    )


@pytest.mark.unit
async def test_file_exists_nonempty_passes_single_and_thai_filename(
    tmp_path: Path,
) -> None:
    checker = FileExistsNonemptyChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "file_exists_nonempty"

    f1 = tmp_path / "report.txt"
    f1.write_text("hello", encoding="utf-8")
    res1 = await checker.check(
        _criterion({"path": "report.txt"}), [], workspace_root=tmp_path
    )
    assert res1.outcome == CheckOutcome.pass_

    f2 = tmp_path / "รายงานสรุป.md"
    f2.write_text("สรุปผลตลาดกาแฟ", encoding="utf-8")
    res2 = await checker.check(
        _criterion({"paths": ["report.txt", "รายงานสรุป.md"], "min_bytes": 5}),
        [],
        workspace_root=tmp_path,
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_file_exists_nonempty_fails_missing_and_empty(tmp_path: Path) -> None:
    checker = FileExistsNonemptyChecker()

    empty_file = tmp_path / "empty.txt"
    empty_file.write_bytes(b"")
    res_empty = await checker.check(
        _criterion({"path": "empty.txt"}), [], workspace_root=tmp_path
    )
    assert res_empty.outcome == CheckOutcome.fail
    assert res_empty.location == "empty.txt"

    res_missing = await checker.check(
        _criterion({"path": "missing_ไฟล์.pdf"}), [], workspace_root=tmp_path
    )
    assert res_missing.outcome == CheckOutcome.fail
    assert res_missing.location == "missing_ไฟล์.pdf"


@pytest.mark.unit
async def test_file_exists_nonempty_uncertain_when_no_targets() -> None:
    checker = FileExistsNonemptyChecker()
    res = await checker.check(_criterion({}), [EvidenceRef(kind="note", snippet="hi")])
    assert res.outcome == CheckOutcome.uncertain
