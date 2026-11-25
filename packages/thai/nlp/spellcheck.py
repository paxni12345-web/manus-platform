"""Common Thai misspelling detector and corrector."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

_COMMON_MISSPELLINGS: Final[dict[str, str]] = {
    "อนุญาติ": "อนุญาต",
    "สังเกตุ": "สังเกต",
    "กะเพรา": "กะเพรา",
    "กระเพรา": "กะเพรา",
    "ผัดกระเพรา": "ผัดกะเพรา",
    "กฏหมาย": "กฎหมาย",
    "ปรากฎ": "ปรากฏ",
    "ซื่อสัตย์": "ซื่อสัตย์",
    "โอกาศ": "โอกาส",
    "อณุญาต": "อนุญาต",
    "ลายเซนต์": "ลายเซ็น",
    "ลายเซน": "ลายเซ็น",
    "พลาสปอร์ต": "พาสปอร์ต",
    "อัพเดท": "อัปเดต",
    "อัพเดต": "อัปเดต",
    "อีเมลล์": "อีเมล",
    "คอมเม้นท์": "คอมเมนต์",
    "คลีนิค": "คลินิก",
    "กราฟฟิค": "กราฟิก",
    "เทคนิคคอล": "เทคนิคัล",
    "ปฎิบัติ": "ปฏิบัติ",
    "ปฏิบัต": "ปฏิบัติ",
    "สัปดาห์์": "สัปดาห์",
    "ข้าราชการ": "ข้าราชการ",
    "ณ ปัจจุบัน": "ปัจจุบัน",
    "โปรโมชั่น": "โปรโมชัน",
}


@dataclass(frozen=True, slots=True)
class SpellingSuggestion:
    """Detected Thai misspelling and its Royal Institute-aligned correction."""

    wrong: str
    correct: str


def check_spelling(text: str) -> list[SpellingSuggestion]:
    """Return spelling suggestions for known misspelled Thai words in text."""
    if not text:
        return []
    suggestions: list[SpellingSuggestion] = []
    for wrong, correct in _COMMON_MISSPELLINGS.items():
        if wrong != correct and wrong in text:
            suggestions.append(SpellingSuggestion(wrong=wrong, correct=correct))
    return suggestions


def fix_spelling(text: str) -> str:
    """Replace known misspelled Thai words in text with standard spellings."""
    out = text
    for item in check_spelling(text):
        out = out.replace(item.wrong, item.correct)
    return out


__all__ = ["SpellingSuggestion", "check_spelling", "fix_spelling"]
