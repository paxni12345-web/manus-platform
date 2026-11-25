"""Royal Thai General System of Transcription (RTGS) romanizer."""

from __future__ import annotations

from typing import Final

from packages.thai.nlp.normalize import thai_to_arabic_digits
from packages.thai.nlp.segment import segment_words

_CONSONANT_INITIAL: Final[dict[str, str]] = {
    "ก": "k",
    "ข": "kh",
    "ฃ": "kh",
    "ค": "kh",
    "ฅ": "kh",
    "ฆ": "kh",
    "ง": "ng",
    "จ": "ch",
    "ฉ": "ch",
    "ช": "ch",
    "ซ": "s",
    "ฌ": "ch",
    "ญ": "y",
    "ฎ": "d",
    "ฏ": "t",
    "ฐ": "th",
    "ฑ": "th",
    "ฒ": "th",
    "ณ": "n",
    "ด": "d",
    "ต": "t",
    "ถ": "th",
    "ท": "th",
    "ธ": "th",
    "น": "n",
    "บ": "b",
    "ป": "p",
    "ผ": "ph",
    "ฝ": "f",
    "พ": "ph",
    "ฟ": "f",
    "ภ": "ph",
    "ม": "m",
    "ย": "y",
    "ร": "r",
    "ล": "l",
    "ว": "w",
    "ศ": "s",
    "ษ": "s",
    "ส": "s",
    "ห": "h",
    "ฬ": "l",
    "อ": "",
    "ฮ": "h",
}

_CONSONANT_FINAL: Final[dict[str, str]] = {
    "ก": "k",
    "ข": "k",
    "ค": "k",
    "ฆ": "k",
    "ง": "ng",
    "จ": "t",
    "ช": "t",
    "ซ": "t",
    "ด": "t",
    "ต": "t",
    "ถ": "t",
    "ท": "t",
    "ธ": "t",
    "น": "n",
    "ณ": "n",
    "ญ": "n",
    "ร": "n",
    "ล": "n",
    "ฬ": "n",
    "บ": "p",
    "ป": "p",
    "พ": "p",
    "ฟ": "p",
    "ภ": "p",
    "ม": "m",
    "ย": "i",
    "ว": "o",
    "ศ": "t",
    "ษ": "t",
    "ส": "t",
}

_VOWELS: Final[dict[str, str]] = {
    "ะ": "a",
    "ั": "a",
    "า": "a",
    "ำ": "am",
    "ิ": "i",
    "ี": "i",
    "ึ": "ue",
    "ื": "ue",
    "ุ": "u",
    "ู": "u",
    "เ": "e",
    "แ": "ae",
    "โ": "o",
    "ใ": "ai",
    "ไ": "ai",
    "ฤ": "rue",
    "ฦ": "lue",
}

_KNOWN_WORDS: Final[dict[str, str]] = {
    "กรุงเทพมหานคร": "krung thep maha nakhon",
    "กรุงเทพ": "krung thep",
    "ประเทศไทย": "prathet thai",
    "สวัสดี": "sawatdi",
    "ขอบคุณ": "khopkhun",
    "ภาษาไทย": "phasa thai",
    "เชียงใหม่": "chiang mai",
    "ภูเก็ต": "phuket",
    "พัทยา": "phatthaya",
    "อยุธยา": "ayutthaya",
    "สุวรรณภูมิ": "suwannaphum",
    "ราชดำเนิน": "ratchadamnoen",
    "สุขุมวิท": "sukhumwit",
    "สีลม": "silom",
}

_SKIP_MARKS: Final[frozenset[str]] = frozenset(
    "\u0e47\u0e48\u0e49\u0e4a\u0e4b\u0e4c\u0e4d"
)


def _romanize_token(token: str) -> str:
    if token in _KNOWN_WORDS:
        return _KNOWN_WORDS[token]
    if token.isascii():
        return token

    # Strip tone marks / karan and handle leading vowel reordering
    chars = [ch for ch in token if ch not in _SKIP_MARKS]
    if not chars:
        return ""

    out: list[str] = []
    idx = 0
    n = len(chars)
    while idx < n:
        ch = chars[idx]
        if (
            ch in {"เ", "แ", "โ", "ใ", "ไ"}
            and idx + 1 < n
            and chars[idx + 1] in _CONSONANT_INITIAL
        ):
            out.append(_CONSONANT_INITIAL[chars[idx + 1]])
            out.append(_VOWELS[ch])
            idx += 2
            continue
        if ch in _CONSONANT_INITIAL:
            is_last = idx == n - 1 and len(out) > 0
            if is_last and ch in _CONSONANT_FINAL:
                out.append(_CONSONANT_FINAL[ch])
            else:
                out.append(_CONSONANT_INITIAL[ch])
                # Insert inherent 'o' only when followed directly by another consonant
                if (
                    idx + 1 < n
                    and chars[idx + 1] in _CONSONANT_INITIAL
                    and not (idx + 2 < n and chars[idx + 2] in _VOWELS)
                    and len(chars) == 2
                ):
                    out.append("o")
        elif ch in _VOWELS:
            out.append(_VOWELS[ch])
        else:
            out.append(ch)
        idx += 1
    return "".join(out)


def romanize_rtgs(text: str) -> str:
    """Transliterate Thai text into RTGS Latin characters."""
    if not text:
        return ""
    normalized = thai_to_arabic_digits(text)
    tokens = segment_words(normalized, custom_words=_KNOWN_WORDS.keys())
    parts = [_romanize_token(tok) for tok in tokens]
    return " ".join(p for p in parts if p)


__all__ = ["romanize_rtgs"]
