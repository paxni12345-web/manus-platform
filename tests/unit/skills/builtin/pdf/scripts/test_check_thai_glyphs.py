"""Unit tests for packages/skills/builtin/pdf/scripts/check_thai_glyphs.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.skills.builtin.pdf.scripts.check_thai_glyphs import check_thai_glyphs


def test_check_thai_glyphs_flags_replacement_chars(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf_path = tmp_path / "bad.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n")

    class _FakePage:
        def extract_text(self) -> str:
            return "สรุปยอดขาย \ufffd ขาดฟอนต์"

        def get(self, _key: str) -> None:
            return None

    class _FakeReader:
        def __init__(self, _path: str) -> None:
            self.pages = [_FakePage()]

    monkeypatch.setattr(
        "packages.skills.builtin.pdf.scripts.check_thai_glyphs.PdfReader",
        _FakeReader,
    )
    report = check_thai_glyphs(pdf_path)
    assert report["ok"] is False
    assert report["replacement_pages"] == [1]
