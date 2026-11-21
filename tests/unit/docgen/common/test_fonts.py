"""Unit tests for packages/docgen/common/fonts.py."""

from __future__ import annotations

from pathlib import Path

from packages.docgen.common.fonts import resolve_font


def test_thai_font_found_in_custom_dir(tmp_path: Path) -> None:
    font_file = tmp_path / "NotoSansThai-Regular.ttf"
    font_file.write_bytes(b"TTF-DUMMY")

    res = resolve_font("Noto Sans Thai", thai=True, font_dirs=[tmp_path])
    assert not res.is_fallback
    assert res.path == font_file
    assert res.warning is None


def test_missing_font_falls_back_with_warning(tmp_path: Path) -> None:
    fallback_file = tmp_path / "Sarabun-Regular.ttf"
    fallback_file.write_bytes(b"TTF-DUMMY")

    res = resolve_font("NonExistentFont", thai=True, font_dirs=[tmp_path])
    assert res.is_fallback
    assert res.resolved_family == "Sarabun"
    assert res.path == fallback_file
    assert res.warning is not None and "falling back" in res.warning


def test_completely_empty_font_dirs_returns_logical_fallback(tmp_path: Path) -> None:
    res = resolve_font("MissingFont", thai=True, font_dirs=[tmp_path])
    assert res.is_fallback
    assert res.path is None
    assert res.warning is not None
