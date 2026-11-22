"""Unit tests for unicode tricks detector (Thai-safe, catches bidi/ZWSP/homoglyphs)."""

from __future__ import annotations

from packages.security.ext2.detectors.unicode_tricks import detect_unicode_tricks


def test_unicode_tricks_catches_bidi_zwsp_and_homoglyphs() -> None:
    assert detect_unicode_tricks("hello\u202eevil").detected is True
    assert detect_unicode_tricks("sys\u200btem").detected is True
    # Cyrillic 'а' (\u0430) inside Latin 'admin'
    assert detect_unicode_tricks("\u0430dmin").detected is True


def test_normal_thai_prose_has_zero_false_positives() -> None:
    thai_prose = "สวัสดีครับ วันนี้อากาศดีมาก เราไปทานข้าวกลางวันกันไหมครับ 1234"
    res = detect_unicode_tricks(thai_prose)
    assert res.detected is False
    assert res.findings == ()
