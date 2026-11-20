"""Unit and attack tests for `packages/security/upload_scanner.py`.

Exercises zip bombs (entry count, uncompressed total, compression ratio),
zip-slip entry traversal, macro payloads, polyglot/MIME spoofing, and size caps.
"""

from __future__ import annotations

import io
import zipfile

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.security.upload_scanner import scan_upload

pytestmark = [pytest.mark.unit, pytest.mark.security]


def _make_zip(
    entries: dict[str, bytes], *, compress: int = zipfile.ZIP_DEFLATED
) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=compress) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_clean_pdf_and_ooxml_uploads_pass() -> None:
    """Valid PDF, text CSV, and clean DOCX files pass upload inspection."""
    pdf_res = scan_upload(
        "report.pdf", b"%PDF-1.7\nbody", declared_mime="application/pdf"
    )
    assert pdf_res.ok and pdf_res.detected_mime == "application/pdf"

    csv_res = scan_upload("sales.csv", b"col1,col2\n1,2\n", declared_mime="text/csv")
    assert csv_res.ok and csv_res.detected_mime == "text/csv"

    docx_bytes = _make_zip(
        {"[Content_Types].xml": b"<Types/>", "word/document.xml": b"<doc/>"}
    )
    docx_res = scan_upload("brief.docx", docx_bytes)
    assert docx_res.ok and docx_res.zip_entry_count == 2


@pytest.mark.parametrize(
    ("filename", "payload", "declared_mime"),
    [
        ("", b"hello", None),
        ("../evil.txt", b"hello", None),
        ("bad\x00.txt", b"hello", None),
        ("malware.exe", b"MZ\x90\x00", None),
        ("script.sh", b"#!/bin/sh\nid\n", None),
        ("empty.txt", b"", None),
        ("fake.pdf", b"\x7fELF\x02\x01\x01\x00", None),
        ("fake.png", b"MZ\x90\x00PE", None),
        ("polyglot.pdf", b"\x89PNG\r\n\x1a\n%PDF-1.7", None),
        ("mismatched.csv", b"a,b\n1,2\n", "application/pdf"),
        ("old_macro.docx", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", None),
    ],
)
def test_bad_filenames_executables_and_spoofed_mimes_rejected(
    filename: str, payload: bytes, declared_mime: str | None
) -> None:
    """Empty/traversal filenames, disallowed exts, ELF/MZ, and spoofed MIMEs fail."""
    with pytest.raises(AppError) as exc_info:
        scan_upload(filename, payload, declared_mime=declared_mime)
    assert exc_info.value.code == ErrorCode.VALIDATION_ERROR


def test_oversized_upload_rejected() -> None:
    """Files exceeding configured byte cap raise clear VALIDATION_ERROR."""
    with pytest.raises(AppError) as exc_info:
        scan_upload("big.txt", b"x" * 1025, max_bytes=1024)
    assert exc_info.value.code == ErrorCode.VALIDATION_ERROR
    assert exc_info.value.details["max_bytes"] == 1024


def test_zip_bomb_entry_traversal_and_macros_rejected() -> None:
    """ZIP bombs (ratio/size/entries), zip-slip entries, and macros are blocked."""
    highly_compressible = _make_zip({"zeros.txt": b"A" * 200_000})
    with pytest.raises(AppError):
        scan_upload("bomb.zip", highly_compressible, max_compression_ratio=10.0)

    with pytest.raises(AppError):
        scan_upload("uncomp.zip", highly_compressible, max_uncompressed_bytes=10_000)

    many_entries = _make_zip({f"f{i}.txt": b"hi" for i in range(12)})
    with pytest.raises(AppError):
        scan_upload("many.zip", many_entries, max_zip_entries=5)

    slip_zip = _make_zip({"../../etc/cron.d/pwn": b"* * * * * root id"})
    with pytest.raises(AppError):
        scan_upload("slip.zip", slip_zip)

    macro_docx = _make_zip(
        {"word/document.xml": b"<doc/>", "word/vbaProject.bin": b"vba"}
    )
    with pytest.raises(AppError):
        scan_upload("macro.docx", macro_docx)
