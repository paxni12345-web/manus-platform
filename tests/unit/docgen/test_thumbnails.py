"""Unit tests for packages/docgen/thumbnails.py."""

from __future__ import annotations

import struct
import subprocess
import zlib
from pathlib import Path
from typing import Any

from packages.docgen.thumbnails import generate_thumbnail


def _tiny_png() -> bytes:
    ihdr = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\xff\xff\xff\xff\xff\x00\xff\xff\xff\xff\xff\xff")

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", idat)
        + _chunk(b"IEND", b"")
    )


def test_generate_thumbnail_for_image_and_document(tmp_path: Path) -> None:
    img = tmp_path / "pic.png"
    img.write_bytes(_tiny_png())
    thumb_img = tmp_path / "pic_thumb.png"
    res1 = generate_thumbnail(img, thumb_img)
    assert res1.ok is True
    assert thumb_img.is_file()

    pdf = tmp_path / "doc.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    thumb_pdf = tmp_path / "pdf_thumb.png"

    def fake_runner(
        cmd: list[str], **_kwargs: Any
    ) -> subprocess.CompletedProcess[bytes]:
        thumb_pdf.write_bytes(_tiny_png())
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    res2 = generate_thumbnail(pdf, thumb_pdf, runner=fake_runner)
    assert res2.ok is True
    assert thumb_pdf.is_file()
