"""Unit tests for packages.tools.ext2.path_utils."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.tools.errors import PolicyDenied
from packages.tools.ext2.path_utils import validate_workspace_path


def test_valid_relative_and_absolute_paths(tmp_path: Path) -> None:
    sub = tmp_path / "data"
    sub.mkdir()
    target = sub / "file.txt"
    target.write_text("ok", encoding="utf-8")

    assert validate_workspace_path("data/file.txt", workspace_root=tmp_path) == target
    assert validate_workspace_path(str(target), workspace_root=tmp_path) == target


@pytest.mark.parametrize(
    "bad_path",
    [
        "",
        "../secret.txt",
        "a/../../etc/passwd",
        "/etc/passwd",
        "bad\x00path",
    ],
)
def test_traversal_and_outside_paths_rejected(tmp_path: Path, bad_path: str) -> None:
    with pytest.raises(PolicyDenied):
        validate_workspace_path(bad_path, workspace_root=tmp_path)


def test_symlink_escape_rejected(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside_target.txt"
    outside.write_text("secret", encoding="utf-8")
    link = tmp_path / "escape_link"
    link.symlink_to(outside)

    with pytest.raises(PolicyDenied, match="escapes workspace root"):
        validate_workspace_path("escape_link", workspace_root=tmp_path)
