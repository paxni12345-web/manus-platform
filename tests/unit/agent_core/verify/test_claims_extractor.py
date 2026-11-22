"""Unit tests for claims_extractor."""

from __future__ import annotations

from packages.agent_core.verify.claims_extractor import (
    ClaimKind,
    extract_claims,
    normalize_thai_digits,
)


def test_normalize_thai_digits() -> None:
    assert normalize_thai_digits("ปี ๒๕๖๗ รายได้ ๑,๒๓๔.๕๐ บาท") == (
        "ปี 2567 รายได้ 1,234.50 บาท"
    )


def test_extract_thai_and_english_numbers_and_dates() -> None:
    text = (
        "รายงานประจำวันที่ 15 มกราคม 2567 จาก บริษัทไทย จำกัด "
        "มียอดขาย ๔๕,๐๐๐ บาท (12.5%) และ 2024-02-01 เพิ่มขึ้น"
    )
    claims = extract_claims(text)
    kinds = {c.kind for c in claims}
    assert ClaimKind.date in kinds
    assert ClaimKind.number in kinds
    assert ClaimKind.entity in kinds

    norms = [c.normalized_value for c in claims]
    assert "45000" in norms
    assert "12.5%" in norms
    assert "2024-02-01" in norms


def test_extract_citations_and_entities() -> None:
    text = (
        "According to World Health Organization [1], see "
        "[Report](https://example.com/report.pdf) and https://data.go.th/stats."
    )
    claims = extract_claims(text)
    citations = [c for c in claims if c.kind == ClaimKind.citation]
    refs = [c.source_ref for c in citations]
    assert "1" in refs
    assert "https://example.com/report.pdf" in refs
    assert "https://data.go.th/stats" in refs

    entities = [c.normalized_value for c in claims if c.kind == ClaimKind.entity]
    assert "World Health Organization" in entities


def test_extract_empty_text() -> None:
    assert extract_claims("   \n\t ") == []
