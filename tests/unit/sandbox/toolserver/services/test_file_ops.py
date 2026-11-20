"""Unit tests for `packages.sandbox.toolserver.services.file_ops`.

Callers: Pytest B09 unit test suite.
Constraints: Tests unique-match edit, line slicing, atomic write, and traversal guard.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.sandbox.toolserver.services.file_ops import (
    WorkspaceFileOps,
    WorkspacePathError,
)


def test_file_ops_unique_edit_and_replace_all(tmp_path: Path) -> None:
    ops = WorkspaceFileOps(workspace_root=tmp_path)
    written = ops.write_file("src/app.py", "a = 1\nb = 2\na = 1\n")
    assert written > 0

    b_bytes, count = ops.edit_file("src/app.py", "b = 2", "b = 42", replace_all=False)
    assert b_bytes > 0
    assert count == 1
    assert "b = 42" in ops.read_file("src/app.py").content

    _, count_all = ops.edit_file("src/app.py", "a = 1", "a = 9", replace_all=True)
    assert count_all == 2
    assert ops.read_file("src/app.py").content == "a = 9\nb = 42\na = 9"

    with pytest.raises(ValueError, match="not found"):
        ops.edit_file("src/app.py", "missing", "x")


def test_file_ops_large_file_line_slice_and_search(tmp_path: Path) -> None:
    ops = WorkspaceFileOps(workspace_root=tmp_path, max_read_bytes=120)
    lines = [f"line-{idx:03d}: payload" for idx in range(1, 50)]
    ops.write_file("big.log", "\n".join(lines))

    sliced = ops.read_file("big.log", start_line=2, end_line=4)
    assert sliced.truncated is True
    assert sliced.content.splitlines()[0].startswith("line-002:")

    full_ops = WorkspaceFileOps(workspace_root=tmp_path)
    all_slice = full_ops.read_file("big.log", start_line=10, end_line=12)
    assert [line.split(":")[0] for line in all_slice.content.splitlines()] == [
        "line-010",
        "line-011",
        "line-012",
    ]
    assert all_slice.total_lines == 49
    assert all_slice.truncated is True

    hits = full_ops.search_files(r"line-011", path=".")
    assert len(hits) == 1
    assert hits[0].line == 11

    with pytest.raises(WorkspacePathError):
        ops.read_file("../../etc/passwd")
