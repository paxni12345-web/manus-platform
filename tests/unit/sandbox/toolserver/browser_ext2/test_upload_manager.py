"""Unit tests for browser_ext2.upload_manager."""

from __future__ import annotations

from pathlib import Path

from packages.sandbox.toolserver.browser_ext2.upload_manager import (
    UploadMechanism,
    prepare_upload,
)


def test_allows_workspace_file_and_blocks_outside_paths(tmp_path: Path) -> None:
    ws = tmp_path / "workspace"
    ws.mkdir()
    allowed_file = ws / "doc.txt"
    allowed_file.write_text("hello", encoding="utf-8")

    outside_file = tmp_path / "secret.txt"
    outside_file.write_text("nope", encoding="utf-8")

    html = '<form><input id="cv-upload" type="file" /></form>'

    ok_plan = prepare_upload(html, allowed_file, workspace_root=ws)
    assert ok_plan.allowed is True
    assert ok_plan.mechanism == UploadMechanism.FILE_INPUT
    assert ok_plan.selector == "#cv-upload"

    bad_abs = prepare_upload(html, outside_file, workspace_root=ws)
    assert bad_abs.allowed is False
    assert bad_abs.resolved_path is None

    bad_rel = prepare_upload(html, "../secret.txt", workspace_root=ws)
    assert bad_rel.allowed is False
    assert bad_rel.resolved_path is None
