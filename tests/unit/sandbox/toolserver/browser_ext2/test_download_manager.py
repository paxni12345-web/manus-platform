"""Unit tests for browser_ext2.download_manager."""

from __future__ import annotations

from pathlib import Path

from packages.sandbox.toolserver.browser_ext2.download_manager import inspect_download


def test_detects_incomplete_and_truncated_downloads(tmp_path: Path) -> None:
    partial = tmp_path / "report.pdf.crdownload"
    partial.write_bytes(b"%PDF-1.4")
    res_partial = inspect_download(partial)
    assert res_partial.complete is False
    assert res_partial.reason == "partial_download_suffix"

    truncated = tmp_path / "report.pdf"
    truncated.write_bytes(b"%PDF-1.4")
    res_trunc = inspect_download(truncated, expected_size=1024)
    assert res_trunc.complete is False
    assert "size_mismatch" in res_trunc.reason


def test_accepts_valid_pdf_and_blocks_executable(tmp_path: Path) -> None:
    good = tmp_path / "invoice.pdf"
    good.write_bytes(b"%PDF-1.7\nhello")
    res_good = inspect_download(good, expected_size=len(b"%PDF-1.7\nhello"))
    assert res_good.complete is True
    assert res_good.safe is True
    assert res_good.detected_kind == "pdf"

    exe = tmp_path / "payload.exe"
    exe.write_bytes(b"MZ\x90\x00")
    res_exe = inspect_download(exe)
    assert res_exe.safe is False
    assert "blocked_executable" in res_exe.reason
