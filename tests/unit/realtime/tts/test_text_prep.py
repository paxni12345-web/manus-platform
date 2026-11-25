"""Unit tests for Thai TTS text normalization."""

from __future__ import annotations

from packages.realtime.tts.text_prep import int_to_thai_words, prepare_tts_text


def test_thai_numerals_and_currency() -> None:
    assert int_to_thai_words(2569) == "สองพันห้าร้อยหกสิบเก้า"
    assert prepare_tts_text("๒๕๖๙") == "สองพันห้าร้อยหกสิบเก้า"
    assert prepare_tts_text("1,250 บาท") == "หนึ่งพันสองร้อยห้าสิบ บาท"
    assert prepare_tts_text("21") == "ยี่สิบเอ็ด"
    assert "พุทธศักราช" in prepare_tts_text("พ.ศ. ๒๕๖๙")
