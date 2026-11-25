"""Unit tests for packages.thai.nlp.spellcheck."""

from __future__ import annotations

from packages.thai.nlp.spellcheck import check_spelling, fix_spelling


def test_check_and_fix_spelling() -> None:
    text = "ขออนุญาติใช้กฏหมายและสังเกตุลายเซนต์"
    suggestions = check_spelling(text)
    pairs = {(s.wrong, s.correct) for s in suggestions}
    assert ("อนุญาติ", "อนุญาต") in pairs
    assert ("กฏหมาย", "กฎหมาย") in pairs
    assert ("สังเกตุ", "สังเกต") in pairs
    assert ("ลายเซนต์", "ลายเซ็น") in pairs
    assert fix_spelling(text) == "ขออนุญาตใช้กฎหมายและสังเกตลายเซ็น"
