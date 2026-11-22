"""Unit tests for image_not_blank checker."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.image_not_blank.checker import (
    ImageNotBlankChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem


def _make_png(path: Path, width: int, height: int, *, blank: bool) -> None:
    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    rows = bytearray()
    for y in range(height):
        rows.append(0)  # filter byte
        for x in range(width):
            if blank:
                rows.extend((255, 255, 255))
            else:
                rows.extend(((x * 17) % 256, (y * 31) % 256, ((x + y) * 13) % 256))
    idat = zlib.compress(bytes(rows))
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", idat)
        + _chunk(b"IEND", b"")
    )
    path.write_bytes(png_bytes)


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_img",
        text="Image is valid and not blank",
        checker="image_not_blank",
        params=params,
    )


@pytest.mark.unit
async def test_image_not_blank_passes_png_and_svg(tmp_path: Path) -> None:
    checker = ImageNotBlankChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "image_not_blank"

    p1 = tmp_path / "chart.png"
    _make_png(p1, 32, 32, blank=False)
    res1 = await checker.check(
        _criterion({"path": "chart.png", "min_width": 16, "min_height": 16}),
        [],
        workspace_root=tmp_path,
    )
    assert res1.outcome == CheckOutcome.pass_

    svg = tmp_path / "diagram.svg"
    svg.write_text(
        '<svg width="100" height="100"><rect width="50" height="50"/></svg>',
        encoding="utf-8",
    )
    res2 = await checker.check(
        _criterion({"path": "diagram.svg"}), [], workspace_root=tmp_path
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_image_not_blank_fails_solid_blank_png_and_small_dimensions(
    tmp_path: Path,
) -> None:
    checker = ImageNotBlankChecker()

    blank_png = tmp_path / "blank.png"
    _make_png(blank_png, 32, 32, blank=True)
    res_blank = await checker.check(
        _criterion({"path": "blank.png"}), [], workspace_root=tmp_path
    )
    assert res_blank.outcome == CheckOutcome.fail
    assert res_blank.location == "blank.png"

    tiny_png = tmp_path / "tiny.png"
    _make_png(tiny_png, 4, 4, blank=False)
    res_tiny = await checker.check(
        _criterion({"path": "tiny.png", "min_width": 64, "min_height": 64}),
        [],
        workspace_root=tmp_path,
    )
    assert res_tiny.outcome == CheckOutcome.fail
    assert res_tiny.location == "tiny.png"
