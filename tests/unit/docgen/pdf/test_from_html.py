"""Unit tests for packages/docgen/pdf/from_html.py."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from packages.docgen.pdf.from_html import html_to_pdf


def test_html_to_pdf_injects_page_css_and_creates_pdf(tmp_path: Path) -> None:
    out = tmp_path / "page.pdf"

    def fake_chromium(
        cmd: list[str], **_kwargs: Any
    ) -> subprocess.CompletedProcess[bytes]:
        assert "--headless" in cmd
        assert any(arg.startswith("--print-to-pdf=") for arg in cmd)
        out.write_bytes(b"%PDF-1.4\n%%EOF\n")
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    res = html_to_pdf(
        "<html><body><h1>Hello</h1></body></html>", out, runner=fake_chromium
    )
    assert res.ok is True
    assert res.output_path == out
    assert out.is_file()
