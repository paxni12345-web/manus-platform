"""Unit tests for packages/docgen/html_report/builder.py."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

from packages.docgen.html_report.builder import HtmlReportBuilder


def _tiny_png() -> bytes:
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\x00\x00\x00")

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", idat)
        + _chunk(b"IEND", b"")
    )


def test_html_report_builds_offline_single_file_with_inline_image(
    tmp_path: Path,
) -> None:
    img = tmp_path / "logo.png"
    img.write_bytes(_tiny_png())
    out = tmp_path / "report.html"

    HtmlReportBuilder().build(
        {
            "title": "Offline Report",
            "template": "report",
            "toc": True,
            "sections": [
                {
                    "heading": "Summary",
                    "body": "Works completely offline.",
                    "image_path": str(img),
                }
            ],
        },
        out,
    )
    html = out.read_text(encoding="utf-8")
    assert "data:image/png;base64," in html
    assert "Offline Report" in html
    assert "http://" not in html

    dash_out = tmp_path / "dash.html"
    HtmlReportBuilder().build(
        {
            "title": "KPIs",
            "template": "dashboard",
            "kpis": [{"label": "Uptime", "value": "99.9%"}],
            "sections": [{"heading": "Notes", "body": "Healthy"}],
        },
        dash_out,
    )
    assert "99.9%" in dash_out.read_text(encoding="utf-8")
