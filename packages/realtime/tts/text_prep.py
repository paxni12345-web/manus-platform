"""Pure-Python Thai/English text normalization for TTS pronunciation."""

from __future__ import annotations

import re

_THAI_TO_ARABIC = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")

_THAI_DIGITS = ("ศูนย์", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า")
_THAI_PLACES = ("", "สิบ", "ร้อย", "พัน", "หมื่น", "แสน")

_ABBREVIATIONS: tuple[tuple[str, str], ...] = (
    ("พ.ศ.", "พุทธศักราช "),
    ("ค.ศ.", "คริสต์ศักราช "),
    ("ดร.", "ดอกเตอร์ "),
    ("น.", "นาฬิกา"),
    ("กม.", "กิโลเมตร"),
    ("กก.", "กิโลกรัม"),
    ("ชม.", "ชั่วโมง"),
    ("฿", "บาท"),
    ("%", " เปอร์เซ็นต์"),
)

_THAI_MONTHS: dict[int, str] = {
    1: "มกราคม",
    2: "กุมภาพันธ์",
    3: "มีนาคม",
    4: "เมษายน",
    5: "พฤษภาคม",
    6: "มิถุนายน",
    7: "กรกฎาคม",
    8: "สิงหาคม",
    9: "กันยายน",
    10: "ตุลาคม",
    11: "พฤศจิกายน",
    12: "ธันวาคม",
}


def _under_million_to_thai(n: int) -> str:
    if n == 0:
        return ""
    digits = [int(ch) for ch in str(n)]
    length = len(digits)
    parts: list[str] = []
    for idx, d in enumerate(digits):
        pos = length - idx - 1
        if d == 0:
            continue
        if pos == 0 and d == 1 and length > 1:
            parts.append("เอ็ด")
        elif pos == 1 and d == 2:
            parts.append("ยี่สิบ")
        elif pos == 1 and d == 1:
            parts.append("สิบ")
        else:
            parts.append(_THAI_DIGITS[d] + _THAI_PLACES[pos])
    return "".join(parts)


def int_to_thai_words(n: int) -> str:
    """Convert an integer to standard Thai spoken words."""
    if n < 0:
        return "ลบ" + int_to_thai_words(-n)
    if n == 0:
        return "ศูนย์"
    if n < 1_000_000:
        return _under_million_to_thai(n)
    millions, rem = divmod(n, 1_000_000)
    prefix = int_to_thai_words(millions) + "ล้าน"
    return prefix + _under_million_to_thai(rem)


def _replace_date(match: re.Match[str]) -> str:
    day = int(match.group(1))
    month = int(match.group(2))
    year = int(match.group(3))
    month_name = _THAI_MONTHS.get(month)
    if month_name is None or not 1 <= day <= 31:
        return match.group(0)
    return f"วันที่ {int_to_thai_words(day)} {month_name} {int_to_thai_words(year)}"


def _replace_number(match: re.Match[str]) -> str:
    raw = match.group(0).replace(",", "")
    if "." in raw:
        int_part, dec_part = raw.split(".", 1)
        int_words = int_to_thai_words(int(int_part)) if int_part else "ศูนย์"
        dec_words = "".join(_THAI_DIGITS[int(ch)] for ch in dec_part)
        return f"{int_words}จุด{dec_words}"
    return int_to_thai_words(int(raw))


def prepare_tts_text(text: str, lang: str = "th") -> str:
    """Normalize Thai numerals, numbers, dates, units, and abbreviations for TTS."""
    out = text.translate(_THAI_TO_ARABIC).strip()
    if not lang.lower().startswith("th"):
        return re.sub(r"\s+", " ", out)

    for abbr, spoken in _ABBREVIATIONS:
        out = out.replace(abbr, spoken)

    out = re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", _replace_date, out)
    out = re.sub(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?", _replace_number, out)
    return re.sub(r"\s+", " ", out).strip()
