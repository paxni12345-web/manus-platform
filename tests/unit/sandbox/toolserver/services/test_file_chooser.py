"""Unit tests for packages/sandbox/toolserver/services/file_chooser.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.sandbox.toolserver.services.file_chooser import (
    FileChooserError,
    FileChooserService,
)


def test_file_chooser_resolves_workspace_and_blocks_escape(tmp_path: Path) -> None:
    """Allows workspace file and rejects traversal or non-file input elements."""
    f = tmp_path / "doc.txt"
    f.write_text("hello", encoding="utf-8")
    fc = FileChooserService(workspace_root=tmp_path)

    assert fc.resolve_upload_path("/workspace/doc.txt") == f.resolve()
    fc.validate_target_element("input", "file")

    with pytest.raises(FileChooserError):
        fc.resolve_upload_path("../../etc/passwd")

    with pytest.raises(FileChooserError):
        fc.validate_target_element("input", "text")
