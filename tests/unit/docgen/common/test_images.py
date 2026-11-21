"""Unit tests for packages/docgen/common/images.py."""

from __future__ import annotations

import struct
import zlib

from packages.docgen.common.images import (
    compute_scaled_size,
    inspect_image_bytes,
    prepare_image,
)


def _make_png(width: int, height: int) -> bytes:
    def _chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\x00\x00")
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", idat)
        + _chunk(b"IEND", b"")
    )


def test_large_image_is_scaled_proportionally() -> None:
    png = _make_png(4000, 2000)
    info = inspect_image_bytes(png)
    assert info.format == "png"
    assert (info.width, info.height) == (4000, 2000)
    assert compute_scaled_size(4000, 2000, 1000, 1000) == (1000, 500)

    prepared = prepare_image(
        png, max_width=1920, max_height=1080, alt_text="Architecture diagram"
    )
    assert prepared.resized is True
    assert prepared.width == 1920
    assert prepared.height == 960
    assert prepared.alt_text == "Architecture diagram"
