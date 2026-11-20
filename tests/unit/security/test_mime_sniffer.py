"""Unit tests for `packages/security/mime_sniffer.py`.

Verifies magic-byte sniffing across documents, images, archives, executables,
OOXML office formats, macro detection, and UTF-8 text fallback.
"""

from __future__ import annotations

import io
import zipfile

import pytest

from packages.security.mime_sniffer import sniff_mime

pytestmark = [pytest.mark.unit, pytest.mark.security]


def _make_zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


@pytest.mark.parametrize(
    ("payload", "filename", "expected_mime"),
    [
        (b"%PDF-1.7\n1 0 obj", "doc.pdf", "application/pdf"),
        (b"\x89PNG\r\n\x1a\n...", "img.png", "image/png"),
        (b"\xff\xd8\xff\xe0...", "photo.jpg", "image/jpeg"),
        (b"GIF89a...", "anim.gif", "image/gif"),
        (b"RIFF\x00\x00\x00\x00WEBP", "pic.webp", "image/webp"),
        (b"\x1f\x8b\x08\x00", "archive.gz", "application/gzip"),
        (b"\x28\xb5\x2f\xfd\x00", "data.zst", "application/zstd"),
        (b"SQLite format 3\x00", "db.sqlite", "application/vnd.sqlite3"),
        (b"\x7fELF\x02\x01\x01\x00", "fake.pdf", "application/x-elf"),
        (
            b"MZ\x90\x00\x03\x00",
            "fake.png",
            "application/vnd.microsoft.portable-executable",
        ),
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "old.doc", "application/x-ole-storage"),
        (b"a,b,c\n1,2,3\n", "rows.csv", "text/csv"),
        (b'{"ok": true}', "data.json", "application/json"),
        (b"print('hello')\n", "app.py", "text/x-python"),
        (b"hello world", None, "text/plain"),
        (b"\xff\xfe\xfa\x01\x02\x03\x04", None, "application/octet-stream"),
    ],
)
def test_sniff_mime_magic_and_text_types(
    payload: bytes, filename: str | None, expected_mime: str
) -> None:
    """Magic signatures override deceptive extensions; UTF-8 text uses hint."""
    assert sniff_mime(payload, filename=filename) == expected_mime


def test_sniff_ooxml_and_macro_enabled_zips() -> None:
    """OOXML zip containers differentiate standard vs macro-enabled office files."""
    docx = _make_zip(
        {"[Content_Types].xml": b"<Types/>", "word/document.xml": b"<doc/>"}
    )
    assert (
        sniff_mime(docx, filename="note.docx")
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    docm = _make_zip({"word/document.xml": b"<doc/>", "word/vbaProject.bin": b"macro"})
    assert (
        sniff_mime(docm, filename="note.docx")
        == "application/vnd.ms-word.document.macroEnabled.12"
    )

    xlsx = _make_zip({"xl/workbook.xml": b"<wb/>"})
    assert (
        sniff_mime(xlsx, filename="sheet.xlsx")
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    pptx = _make_zip({"ppt/presentation.xml": b"<prs/>"})
    assert (
        sniff_mime(pptx, filename="deck.pptx")
        == "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    )
