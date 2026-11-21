"""Unit tests for packages/sandbox/toolserver/services/download_manager.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.sandbox.toolserver.services.download_manager import (
    DownloadBlockedError,
    DownloadManager,
)


def test_download_manager_accepts_pdf_and_quarantines_exe(tmp_path: Path) -> None:
    """Accepts safe PDF downloads and moves executables into quarantine."""
    dm = DownloadManager(workspace_root=tmp_path)
    pdf = dm.downloads_dir / "report.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    rec = dm.scan_and_accept("report.pdf")
    assert rec.filename == "report.pdf"

    exe = dm.downloads_dir / "payload.exe"
    exe.write_bytes(b"MZ")
    with pytest.raises(DownloadBlockedError):
        dm.scan_and_accept("payload.exe")
    assert not exe.exists()
    assert (dm.quarantine_dir / "payload.exe").is_file()
