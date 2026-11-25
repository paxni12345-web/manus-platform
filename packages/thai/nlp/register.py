"""Thai linguistic register classifier (formal, semi_formal, casual, spoken)."""

from __future__ import annotations

from enum import StrEnum
from typing import Final


class RegisterLevel(StrEnum):
    """Four-tier Thai register classification."""

    formal = "formal"
    semi_formal = "semi_formal"
    casual = "casual"
    spoken = "spoken"


_FORMAL_MARKERS: Final[tuple[str, ...]] = (
    "ข้าพเจ้า",
    "เรียน",
    "ขอแสดงความนับถือ",
    "จึงเรียนมาเพื่อ",
    "โปรดทราบ",
    "ตามที่",
    "เนื่องจาก",
    "ดังนั้นจึง",
    "ดำเนินการ",
    "กรุณา",
    "ขอความอนุเคราะห์",
    "เอกสารฉบับนี้",
)
_SEMI_FORMAL_MARKERS: Final[tuple[str, ...]] = (
    "สวัสดีครับ",
    "สวัสดีค่ะ",
    "ขอบคุณครับ",
    "ขอบคุณค่ะ",
    "รบกวน",
    "ช่วย",
    "สอบถาม",
    "แจ้งให้ทราบ",
    "ครับ",
    "ค่ะ",
)
_CASUAL_MARKERS: Final[tuple[str, ...]] = (
    "นะ",
    "จ้า",
    "จ๊ะ",
    "เลย",
    "เดี๋ยว",
    "แป๊บ",
    "โอเค",
    "เรา",
    "เธอ",
    "แก",
)
_SPOKEN_MARKERS: Final[tuple[str, ...]] = (
    "ง่ะ",
    "อ่ะ",
    "อะ",
    "ป่ะ",
    "ป่าว",
    "มั้ย",
    "เหรอ",
    "เห้ย",
    "เออ",
    "ว่ะ",
    "555",
    "งั้น",
    "โคตร",
)


def classify_register(text: str) -> RegisterLevel:
    """Classify Thai text into formal, semi_formal, casual, or spoken."""
    if not text or not text.strip():
        return RegisterLevel.semi_formal

    scores: dict[RegisterLevel, int] = {
        RegisterLevel.formal: sum(2 for m in _FORMAL_MARKERS if m in text),
        RegisterLevel.semi_formal: sum(1 for m in _SEMI_FORMAL_MARKERS if m in text),
        RegisterLevel.casual: sum(1 for m in _CASUAL_MARKERS if m in text),
        RegisterLevel.spoken: sum(2 for m in _SPOKEN_MARKERS if m in text),
    }

    best = max(
        (
            RegisterLevel.formal,
            RegisterLevel.spoken,
            RegisterLevel.casual,
            RegisterLevel.semi_formal,
        ),
        key=lambda lvl: scores[lvl],
    )
    if scores[best] == 0:
        return RegisterLevel.semi_formal
    return best


__all__ = ["RegisterLevel", "classify_register"]
