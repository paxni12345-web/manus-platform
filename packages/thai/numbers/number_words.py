"""Thai number-to-words (BahtText) and words-to-number conversion."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Final

_DIGITS: Final[tuple[str, ...]] = (
    "ศูนย์",
    "หนึ่ง",
    "สอง",
    "สาม",
    "สี่",
    "ห้า",
    "หก",
    "เจ็ด",
    "แปด",
    "เก้า",
)
_POSITIONS: Final[tuple[str, ...]] = ("", "สิบ", "ร้อย", "พัน", "หมื่น", "แสน")

_WORD_DIGITS: Final[dict[str, int]] = {
    "ศูนย์": 0,
    "หนึ่ง": 1,
    "เอ็ด": 1,
    "ยี่": 2,
    "สอง": 2,
    "สาม": 3,
    "สี่": 4,
    "ห้า": 5,
    "หก": 6,
    "เจ็ด": 7,
    "แปด": 8,
    "เก้า": 9,
}
_WORD_MULTIPLIERS: Final[dict[str, int]] = {
    "สิบ": 10,
    "ร้อย": 100,
    "พัน": 1000,
    "หมื่น": 10000,
    "แสน": 100000,
}


def _int_chunk_to_words(n: int) -> str:
    """Convert an integer 0 <= n < 1_000_000 into Thai words."""
    if n == 0:
        return ""
    s = str(n)
    length = len(s)
    parts: list[str] = []
    for idx, ch in enumerate(s):
        d = int(ch)
        pos = length - idx - 1
        if d == 0:
            continue
        if pos == 1 and d == 1:
            parts.append("สิบ")
        elif pos == 1 and d == 2:
            parts.append("ยี่สิบ")
        elif pos == 0 and d == 1 and length > 1:
            parts.append("เอ็ด")
        else:
            parts.append(f"{_DIGITS[d]}{_POSITIONS[pos]}")
    return "".join(parts)


def integer_to_thai_words(n: int) -> str:
    """Convert any integer into Thai words (supporting millions recursively)."""
    if n < 0:
        return f"ลบ{integer_to_thai_words(-n)}"
    if n == 0:
        return "ศูนย์"

    groups: list[int] = []
    rem = n
    while rem > 0:
        groups.append(rem % 1_000_000)
        rem //= 1_000_000

    parts: list[str] = []
    for idx in range(len(groups) - 1, -1, -1):
        grp = groups[idx]
        if grp == 0:
            continue
        chunk_words = _int_chunk_to_words(grp)
        # Edge case: if grp == 1 and higher groups exist and idx == 0,
        # 'เอ็ด' only applies within 6-digit group; 'หนึ่ง' after 'ล้าน' is standard
        parts.append(chunk_words + ("ล้าน" * idx))
    return "".join(parts)


def number_to_thai_words(value: int | float | str | Decimal) -> str:
    """Convert a numeric value (with optional decimal point) into Thai words."""
    dec = Decimal(str(value))
    if dec < 0:
        return f"ลบ{number_to_thai_words(-dec)}"
    int_part = int(dec)
    frac_str = f"{dec:.10f}".split(".")[1].rstrip("0") if "." in str(dec) else ""
    int_words = integer_to_thai_words(int_part)
    if not frac_str:
        return int_words
    frac_words = "".join(_DIGITS[int(ch)] for ch in frac_str)
    return f"{int_words}จุด{frac_words}"


def baht_text(amount: int | float | str | Decimal) -> str:
    """Convert a THB amount into official Thai BahtText (e.g. 'หนึ่งร้อยบาทถ้วน')."""
    dec = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if dec < 0:
        return f"ลบ{baht_text(-dec)}"
    if dec == Decimal("0.00"):
        return "ศูนย์บาทถ้วน"

    total_satang = int((dec * 100).to_integral_value())
    baht_part, satang_part = divmod(total_satang, 100)

    parts: list[str] = []
    if baht_part > 0:
        parts.append(f"{integer_to_thai_words(baht_part)}บาท")
    if satang_part == 0:
        parts.append("ถ้วน")
    else:
        parts.append(f"{integer_to_thai_words(satang_part)}สตางค์")
    return "".join(parts)


def _parse_int_words(words: str) -> int:
    """Parse Thai integer words (without 'ลบ'/'จุด') into an int."""
    if not words or words == "ศูนย์":
        return 0
    tokens = sorted(
        set(_WORD_DIGITS) | set(_WORD_MULTIPLIERS) | {"ล้าน"},
        key=len,
        reverse=True,
    )
    total = 0
    million_acc = 0
    current_val = 0
    idx = 0
    while idx < len(words):
        matched: str | None = None
        for tok in tokens:
            if words.startswith(tok, idx):
                matched = tok
                break
        if matched is None:
            raise ValueError(f"Unrecognized Thai number token at {words[idx:]!r}")
        idx += len(matched)
        if matched == "ล้าน":
            million_acc = (million_acc + current_val) * 1_000_000
            current_val = 0
        elif matched in _WORD_MULTIPLIERS:
            mult = _WORD_MULTIPLIERS[matched]
            if current_val == 0 and mult == 10:
                current_val = 1
            total += current_val * mult
            current_val = 0
        else:
            current_val = _WORD_DIGITS[matched]
    return million_acc + total + current_val


def thai_words_to_number(words: str) -> Decimal:
    """Parse Thai number words or BahtText back into a Decimal."""
    cleaned = words.strip()
    if not cleaned:
        raise ValueError("Empty Thai number words")
    negative = False
    if cleaned.startswith("ลบ"):
        negative = True
        cleaned = cleaned[2:]

    if "บาท" in cleaned or "สตางค์" in cleaned:
        cleaned = cleaned.replace("ถ้วน", "")
        baht_str, _, rest = cleaned.partition("บาท")
        satang_str = rest.replace("สตางค์", "")
        baht_val = _parse_int_words(baht_str) if baht_str else 0
        satang_val = _parse_int_words(satang_str) if satang_str else 0
        result = Decimal(baht_val) + (Decimal(satang_val) / Decimal(100))
    elif "จุด" in cleaned:
        int_str, _, frac_str = cleaned.partition("จุด")
        int_val = _parse_int_words(int_str)
        frac_digits: list[str] = []
        idx = 0
        while idx < len(frac_str):
            matched = next(
                (w for w in _DIGITS if frac_str.startswith(w, idx)),
                None,
            )
            if matched is None:
                raise ValueError(f"Invalid fractional digit at {frac_str[idx:]!r}")
            frac_digits.append(str(_DIGITS.index(matched)))
            idx += len(matched)
        result = Decimal(f"{int_val}.{''.join(frac_digits)}")
    else:
        result = Decimal(_parse_int_words(cleaned))

    return -result if negative else result


__all__ = [
    "baht_text",
    "integer_to_thai_words",
    "number_to_thai_words",
    "thai_words_to_number",
]
