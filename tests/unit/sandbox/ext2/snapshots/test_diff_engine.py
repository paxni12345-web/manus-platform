"""Tests for snapshot diff engine and binary redaction."""

from __future__ import annotations

from packages.sandbox.ext2.snapshots.diff_engine import (
    DiffKind,
    diff_snapshots,
    format_diff,
)


def test_binary_files_do_not_print_raw_content() -> None:
    secret_payload = b"\x89PNG\r\n\x1a\n\x00SECRET_BINARY_MARKER\xff\xfe"
    before = {"notes.txt": b"hello\n", "logo.png": b"\x89PNG\x00old"}
    after = {"notes.txt": b"hello\nworld\n", "logo.png": secret_payload}

    diff = diff_snapshots(before, after)
    rendered = format_diff(diff)

    assert "SECRET_BINARY_MARKER" not in rendered
    assert "[binary content omitted" in rendered
    assert "+world" in rendered
    kinds = {e.path: e.kind for e in diff.entries}
    assert kinds == {"logo.png": DiffKind.modified, "notes.txt": DiffKind.modified}


def test_added_and_deleted_files_detected() -> None:
    diff = diff_snapshots({"old.py": b"x = 1\n"}, {"new.py": b"y = 2\n"})
    assert diff.added_paths == ["new.py"]
    assert diff.deleted_paths == ["old.py"]
    assert diff.modified_paths == []
