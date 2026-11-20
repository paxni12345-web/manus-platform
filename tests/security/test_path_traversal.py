"""Security exploit tests for workspace path traversal defenses."""

from __future__ import annotations

import io
import tarfile
from pathlib import Path

import pytest

from packages.context.file_offload import FileOffloader
from packages.context.notes_manager import NotesManager
from packages.contracts.errors import AppError, ErrorCode
from packages.sandbox.toolserver.services.doc_extract import extract_document
from packages.sandbox.toolserver.services.file_ops import (
    WorkspaceFileOps,
    WorkspacePathError,
)
from packages.sandbox.toolserver.services.workspace_snapshot import (
    SnapshotError,
    restore_workspace_snapshot,
)
from packages.security.path_guard import is_safe_workspace_path, resolve_in_workspace

TRAVERSAL_PAYLOADS = (
    "../etc/passwd",
    "sub/../../etc/passwd",
    "..%2f..%2fetc/passwd",
    "%252e%252e%252fetc%252fpasswd",
    "..\\..\\etc\\passwd",
    "/etc/passwd",
    "C:\\Windows\\System32\\drivers\\etc\\hosts",
    "notes\x00.txt",
    "sub/\u202eevil.txt",
    "\uff0e\uff0e/etc/passwd",
)


@pytest.mark.parametrize("payload", TRAVERSAL_PAYLOADS)
def test_path_guard_blocks_traversal_and_unicode_tricks(
    tmp_workspace: Path, payload: str
) -> None:
    """`path_guard` rejects traversal, double URL-encoding, null bytes, and bidi."""
    assert not is_safe_workspace_path(payload, tmp_workspace)
    with pytest.raises(AppError) as exc_info:
        resolve_in_workspace(payload, tmp_workspace)
    assert exc_info.value.code == ErrorCode.PATH_TRAVERSAL


def test_symlink_escape_blocked_across_file_tools(
    tmp_workspace: Path, tmp_path: Path
) -> None:
    """Symlinks pointing outside workspace are rejected across file services."""
    secret_outside = tmp_path / "host_secret.txt"
    secret_outside.write_text("SECRET_DO_NOT_READ", encoding="utf-8")
    escape_link = tmp_workspace / "leak.txt"
    escape_link.symlink_to(secret_outside)

    with pytest.raises(AppError) as exc_info:
        resolve_in_workspace("leak.txt", tmp_workspace)
    assert exc_info.value.code == ErrorCode.PATH_TRAVERSAL

    ops = WorkspaceFileOps(tmp_workspace)
    for bad in ("../host_secret.txt", str(secret_outside), "leak.txt"):
        with pytest.raises(WorkspacePathError):
            ops.read_file(bad)
        with pytest.raises(WorkspacePathError):
            ops.write_file(bad, "pwned")
        with pytest.raises(PermissionError):
            extract_document(tmp_workspace / bad, workspace_root=tmp_workspace)

    notes = NotesManager(tmp_workspace)
    with pytest.raises(FileNotFoundError):
        notes.read_finding("../host_secret.txt")
    with pytest.raises(AppError):
        NotesManager(tmp_workspace, notes_filename="../host_secret.txt")
    with pytest.raises(AppError):
        NotesManager(tmp_workspace, findings_dir="../outside")

    offloader = FileOffloader(tmp_workspace)
    with pytest.raises(AppError) as o_exc:
        offloader.read_offloaded("../../host_secret.txt")
    assert o_exc.value.code == ErrorCode.PATH_TRAVERSAL


def test_tar_snapshot_restore_rejects_traversal_and_symlinks(
    tmp_workspace: Path, tmp_path: Path
) -> None:
    """Tar slip (`../../pwn`), absolute paths, and symlink members fail restore."""
    for name, member_type, linktarget in (
        ("../../pwn.txt", tarfile.REGTYPE, ""),
        ("/tmp/abs_pwn.txt", tarfile.REGTYPE, ""),
        ("escape_link", tarfile.SYMTYPE, "/etc/passwd"),
    ):
        archive = tmp_path / f"evil_{abs(hash(name))}.tar"
        with tarfile.open(archive, "w:") as tf:
            info = tarfile.TarInfo(name=name)
            info.type = member_type
            if member_type == tarfile.SYMTYPE:
                info.linkname = linktarget
                tf.addfile(info)
            else:
                data = b"pwn"
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
        with pytest.raises(SnapshotError):
            restore_workspace_snapshot(archive, tmp_workspace)
