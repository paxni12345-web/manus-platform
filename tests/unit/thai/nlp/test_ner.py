"""Unit tests for packages.thai.nlp.ner."""

from __future__ import annotations

from packages.thai.nlp.ner import extract_entities


def test_extract_entities_news_and_official() -> None:
    text = (
        "นายสมชาย ใจดี ผู้แทนบริษัท สยามเทค จำกัด "
        "เดินทางไปจังหวัดเชียงใหม่ เมื่อวันที่ 14 กุมภาพันธ์ 2569 "
        "พร้อมงบประมาณ 125,000.50 บาท"
    )
    entities = extract_entities(text)
    by_kind = {e.kind: e.text for e in entities}
    assert "นายสมชาย ใจดี" in by_kind["PERSON"]
    assert "บริษัท สยามเทค จำกัด" in by_kind["ORG"]
    assert "จังหวัดเชียงใหม่" in by_kind["LOCATION"]
    assert by_kind["DATE"] == "14 กุมภาพันธ์ 2569"
    assert by_kind["MONEY"] == "125,000.50 บาท"
    assert extract_entities("") == []
