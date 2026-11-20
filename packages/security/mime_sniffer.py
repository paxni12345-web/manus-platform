"""Magic-byte MIME sniffer for verifying uploaded and generated workspace files.

Callers: upload_scanner, file_read, and security barrel exports.
Constraints: Inspects binary signatures before consulting optional filename hints.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from typing import Final

_SIMPLE_SIGNATURES: Final[tuple[tuple[bytes, str], ...]] = (
    (b"%PDF-", "application/pdf"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"BM", "image/bmp"),
    (b"\x1f\x8b\x08", "application/gzip"),
    (b"\x28\xb5\x2f\xfd", "application/zstd"),
    (b"SQLite format 3\x00", "application/vnd.sqlite3"),
    (b"\x7fELF", "application/x-elf"),
    (b"MZ", "application/vnd.microsoft.portable-executable"),
    (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "application/x-ole-storage"),
)

_MACH_O_MAGICS: Final[frozenset[bytes]] = frozenset(
    {
        b"\xfe\xed\xfa\xce",
        b"\xfe\xed\xfa\xcf",
        b"\xce\xfa\xed\xfe",
        b"\xcf\xfa\xed\xfe",
        b"\xca\xfe\xba\xbe",
    }
)

_TEXT_EXT_MIME: Final[dict[str, str]] = {
    ".csv": "text/csv",
    ".tsv": "text/tab-separated-values",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".json": "application/json",
    ".yaml": "application/yaml",
    ".yml": "application/yaml",
    ".html": "text/html",
    ".htm": "text/html",
    ".py": "text/x-python",
    ".sql": "application/sql",
    ".txt": "text/plain",
}

_OOXML_TYPES: Final[tuple[tuple[str, str, str, str], ...]] = (
    (
        "word/document.xml",
        "word/vbaProject.bin",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.ms-word.document.macroEnabled.12",
    ),
    (
        "xl/workbook.xml",
        "xl/vbaProject.bin",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.ms-excel.sheet.macroEnabled.12",
    ),
    (
        "ppt/presentation.xml",
        "ppt/vbaProject.bin",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/vnd.ms-powerpoint.presentation.macroEnabled.12",
    ),
)


def _sniff_zip_container(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = {info.filename.lower() for info in zf.infolist()}
    except zipfile.BadZipFile:
        return "application/octet-stream"

    for marker, macro_marker, normal_mime, macro_mime in _OOXML_TYPES:
        if marker.lower() in names:
            if macro_marker.lower() in names or any(
                n.endswith("vbaproject.bin") for n in names
            ):
                return macro_mime
            return normal_mime
    return "application/zip"


def _sniff_text_mime(data: bytes, filename: str | None) -> str | None:
    if b"\x00" in data:
        return None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None

    ext = Path(filename).suffix.lower() if filename else ""
    if ext in _TEXT_EXT_MIME:
        return _TEXT_EXT_MIME[ext]

    stripped = text.lstrip()
    if stripped.startswith(("{", "[")):
        try:
            json.loads(stripped)
        except ValueError:
            pass
        else:
            return "application/json"
    lowered = stripped[:256].lower()
    if lowered.startswith(("<!doctype html", "<html")):
        return "text/html"
    return "text/plain"


def sniff_mime(data: bytes, *, filename: str | None = None) -> str:
    """Detect canonical MIME type from magic bytes, falling back to safe UTF-8 text."""
    if not data:
        return "application/octet-stream"

    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"

    if len(data) >= 4 and data[:4] in _MACH_O_MAGICS:
        return "application/x-mach-binary"

    for magic, mime in _SIMPLE_SIGNATURES:
        if data.startswith(magic):
            return mime

    if data.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        return _sniff_zip_container(data)

    if text_mime := _sniff_text_mime(data, filename):
        return text_mime

    return "application/octet-stream"


__all__ = ["sniff_mime"]
