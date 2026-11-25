"""Pure-Python dictionary-based Thai word segmentation with custom lexicon."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

_BASE_LEXICON: Final[frozenset[str]] = frozenset(
    {
        "กทม",
        "กฎหมาย",
        "กรุณา",
        "กรุงเทพ",
        "กรุงเทพมหานคร",
        "การ",
        "การทำงาน",
        "กำหนด",
        "ขอ",
        "ขอบคุณ",
        "ข้อมูล",
        "ความ",
        "คุณ",
        "ค่า",
        "ค่าใช้จ่าย",
        "เงิน",
        "จำนวน",
        "จำกัด",
        "จัดส่ง",
        "จังหวัด",
        "ชื่อ",
        "ใช้",
        "ได้",
        "ดังนี้",
        "ตำบล",
        "ตรวจสอบ",
        "ต้อง",
        "ตาม",
        "ที่อยู่",
        "ทุก",
        "ธนาคาร",
        "บริษัท",
        "บาท",
        "ประเทศไทย",
        "ประชาชน",
        "ประมาณ",
        "เอกสาร",
        "อำเภอ",
        "อาหาร",
        "อีเมล",
        "และ",
        "หรือ",
        "ใน",
        "ไม่",
        "ให้",
        "ได้รับ",
        "ผู้",
        "ผู้ใช้",
        "ภาษา",
        "ภาษาไทย",
        "มา",
        "มี",
        "มกราคม",
        "กุมภาพันธ์",
        "มีนาคม",
        "เมษายน",
        "พฤษภาคม",
        "มิถุนายน",
        "กรกฎาคม",
        "สิงหาคม",
        "กันยายน",
        "ตุลาคม",
        "พฤศจิกายน",
        "ธันวาคม",
        "ระบบ",
        "ราคา",
        "รายงาน",
        "รหัส",
        "รหัสไปรษณีย์",
        "วันที่",
        "สวัสดี",
        "สำนักงาน",
        "สินค้า",
        "สำหรับ",
        "หนึ่ง",
        "สอง",
        "สาม",
        "สี่",
        "ห้า",
        "หก",
        "เจ็ด",
        "แปด",
        "เก้า",
        "สิบ",
        "ร้อย",
        "พัน",
        "หมื่น",
        "แสน",
        "ล้าน",
        "ใบเสร็จ",
        "ใบแจ้งหนี้",
        "พร้อมเพย์",
        "โอนเงิน",
    }
)

_LEADING_VOWELS: Final[frozenset[str]] = frozenset("เแโใไ")


def _is_thai_char(ch: str) -> bool:
    return "\u0e00" <= ch <= "\u0e7f"


def _segment_thai_chunk(chunk: str, lexicon: frozenset[str], max_len: int) -> list[str]:
    """Segment a contiguous Thai-script chunk via greedy longest-match."""
    tokens: list[str] = []
    idx = 0
    n = len(chunk)
    while idx < n:
        matched: str | None = None
        upper = min(n, idx + max_len)
        for end in range(upper, idx, -1):
            cand = chunk[idx:end]
            if cand in lexicon:
                matched = cand
                break
        if matched is not None:
            tokens.append(matched)
            idx += len(matched)
            continue

        # Fallback: group a syllable-like cluster if no dictionary match
        end = idx + 1
        if chunk[idx] in _LEADING_VOWELS and end < n:
            end += 1
        while end < n and (
            "\u0e31" <= chunk[end] <= "\u0e3a" or "\u0e47" <= chunk[end] <= "\u0e4e"
        ):
            end += 1
        tokens.append(chunk[idx:end])
        idx = end
    return tokens


def segment_words(
    text: str,
    *,
    custom_words: Iterable[str] = (),
    keep_whitespace: bool = False,
) -> list[str]:
    """Segment Thai and mixed-script text into word tokens."""
    if not text:
        return []

    lexicon = _BASE_LEXICON | frozenset(w for w in custom_words if w)
    max_len = max((len(w) for w in lexicon), default=1)

    tokens: list[str] = []
    idx = 0
    n = len(text)
    while idx < n:
        ch = text[idx]
        if ch.isspace():
            end = idx + 1
            while end < n and text[end].isspace():
                end += 1
            if keep_whitespace:
                tokens.append(text[idx:end])
            idx = end
        elif _is_thai_char(ch):
            end = idx + 1
            while end < n and _is_thai_char(text[end]):
                end += 1
            tokens.extend(_segment_thai_chunk(text[idx:end], lexicon, max_len))
            idx = end
        elif ch.isascii() and ch.isalnum():
            end = idx + 1
            while end < n and text[end].isascii() and text[end].isalnum():
                end += 1
            tokens.append(text[idx:end])
            idx = end
        else:
            tokens.append(ch)
            idx += 1
    return tokens


__all__ = ["segment_words"]
