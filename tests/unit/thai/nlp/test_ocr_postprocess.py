"""Unit tests for packages.thai.nlp.ocr_postprocess."""

from __future__ import annotations

from packages.thai.nlp.ocr_postprocess import postprocess_thai_ocr


def test_postprocess_thai_ocr_cleans_artifacts() -> None:
    noisy = "\u0e48 ท ำงาน เเละ ราคา 1O5O บาท"
    cleaned = postprocess_thai_ocr(noisy)
    assert cleaned == "ทำงาน และ ราคา 1050 บาท"
    assert postprocess_thai_ocr("ก\u0e48\u0e48า") == "ก\u0e48า"
