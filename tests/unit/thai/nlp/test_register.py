"""Unit tests for packages.thai.nlp.register."""

from __future__ import annotations

from packages.thai.nlp.register import RegisterLevel, classify_register


def test_classify_register_levels() -> None:
    assert (
        classify_register("ข้าพเจ้าขอแสดงความนับถือและกรุณาดำเนินการ") == RegisterLevel.formal
    )
    assert classify_register("สวัสดีครับ รบกวนสอบถามข้อมูลครับ") == RegisterLevel.semi_formal
    assert classify_register("เดี๋ยวเราส่งให้เลยนะ โอเคจ้า") == RegisterLevel.casual
    assert classify_register("เห้ย ไปด้วยป่ะ 555 โคตรง่วงง่ะ") == RegisterLevel.spoken
