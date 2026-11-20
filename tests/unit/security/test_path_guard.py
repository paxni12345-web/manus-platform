"""Unit and attack tests for `packages/security/path_guard.py`.

Covers traversal (`../`, URL-encoded, double-encoded), symlinks, absolute
paths, NUL/control/bidi/Unicode NFKC tricks, and path/segment length caps.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.security.path_guard import (
    MAX_PATH_LENGTH,
    MAX_SEGMENT_BYTES,
    is_safe_workspace_path,
    resolve_in_workspace,
    validate_relative_path,
)

pytestmark = [pytest.mark.unit, pytest.mark.security]


@pytest.mark.parametrize(
    "rel_path",
    [
        "report.md",
        "docs/summary.txt",
        "a/b/c/data_100%_final.csv",
        "reports/report%20name.txt",
        "thai_เอกสาร/สรุป.pdf",
    ],
)
def test_valid_relative_paths_resolve_inside_workspace(
    tmp_workspace: Path, rel_path: str
) -> None:
    """Clean relative paths normalize cleanly within the isolated workspace."""
    assert validate_relative_path(rel_path) == rel_path
    resolved = resolve_in_workspace(rel_path, tmp_workspace)
    assert resolved == tmp_workspace.resolve() / rel_path
    assert is_safe_workspace_path(rel_path, tmp_workspace) is True


def test_allow_root_controls_dot_path(tmp_workspace: Path) -> None:
    """Root '.' is rejected unless `allow_root=True` is explicitly set."""
    with pytest.raises(AppError) as exc_info:
        resolve_in_workspace(".", tmp_workspace)
    assert exc_info.value.code == ErrorCode.PATH_TRAVERSAL

    assert validate_relative_path(".", allow_root=True) == "."
    assert resolve_in_workspace(".", tmp_workspace, allow_root=True) == (
        tmp_workspace.resolve()
    )


@pytest.mark.parametrize(
    "attack_path",
    [
        "",
        "   ",
        "../etc/passwd",
        "sub/../../etc/shadow",
        "sub/..",
        "/etc/passwd",
        "//etc/passwd",
        "C:\\Windows\\System32\\cmd.exe",
        "C:secret.txt",
        "foo\\bar.txt",
        "sub//file.txt",
        "sub/./file.txt",
        "%2e%2e/etc/passwd",
        "%2e%2e%2fetc%2fpasswd",
        "%252e%252e%252fsecret.txt",
        "%2e%2e%5csecret.txt",
        "file%00.txt",
        "file\x00.txt",
        "line\nbreak.txt",
        "bell\x07.txt",
        "bidi\u202etxt.exe",
        "zwsp\u200bfile.txt",
        "bom\ufeff.txt",
        "fullwidth\uff0fetc\uff0fpasswd",
        "\uff0e\uff0e/escape",
    ],
)
def test_traversal_and_encoding_attacks_rejected(
    tmp_workspace: Path, attack_path: str
) -> None:
    """All path traversal, URL encoding, absolute, NUL, and Unicode tricks fail."""
    with pytest.raises(AppError) as exc_info:
        resolve_in_workspace(attack_path, tmp_workspace)
    assert exc_info.value.code == ErrorCode.PATH_TRAVERSAL
    assert is_safe_workspace_path(attack_path, tmp_workspace) is False


def test_overlong_path_and_segment_rejected(tmp_workspace: Path) -> None:
    """Overlong total path (>1024 chars) and UTF-8 segment (>255 bytes) raise error."""
    too_long_path = ("a/" * ((MAX_PATH_LENGTH // 2) + 2)) + "b.txt"
    with pytest.raises(AppError) as exc_info:
        validate_relative_path(too_long_path)
    assert exc_info.value.code == ErrorCode.PATH_TRAVERSAL

    long_segment = "x" * (MAX_SEGMENT_BYTES + 1)
    with pytest.raises(AppError):
        resolve_in_workspace(long_segment, tmp_workspace)


def test_symlink_escape_rejected_while_internal_symlink_allowed(
    tmp_path: Path, tmp_workspace: Path
) -> None:
    """Symlinks pointing outside workspace fail; internal workspace symlinks pass."""
    outside_secret = tmp_path / "outside_secret.txt"
    outside_secret.write_text("SECRET", encoding="utf-8")

    escape_link = tmp_workspace / "leak_link"
    escape_link.symlink_to(outside_secret)

    with pytest.raises(AppError) as exc_info:
        resolve_in_workspace("leak_link", tmp_workspace)
    assert exc_info.value.code == ErrorCode.PATH_TRAVERSAL
    assert is_safe_workspace_path("leak_link", tmp_workspace) is False

    # Escape via symlinked directory to /etc also blocked
    etc_link = tmp_workspace / "etc_link"
    etc_link.symlink_to(Path("/etc"))
    with pytest.raises(AppError):
        resolve_in_workspace("etc_link/passwd", tmp_workspace)

    # Internal symlink inside workspace remains allowed
    real_target = tmp_workspace / "docs" / "real.txt"
    real_target.parent.mkdir(parents=True, exist_ok=True)
    real_target.write_text("ok", encoding="utf-8")
    internal_link = tmp_workspace / "alias.txt"
    internal_link.symlink_to(real_target)
    assert resolve_in_workspace("alias.txt", tmp_workspace) == real_target.resolve()
