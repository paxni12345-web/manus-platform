"""Rule-based Thai Named Entity Recognition (person, org, location, date, money)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final, Literal

EntityKind = Literal["PERSON", "ORG", "LOCATION", "DATE", "MONEY"]


@dataclass(frozen=True, slots=True)
class EntitySpan:
    """Extracted named entity span with kind, text, and character offsets."""

    kind: EntityKind
    text: str
    start: int
    end: int


_PERSON_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:นาย|นางสาว|นาง|ดร\.|ศ\.|ผศ\.|รศ\.|คุณ|พล\.ต\.อ\.)\s*"
    r"[\u0e01-\u0e4c]+(?:\s+[\u0e01-\u0e4c]+)?"
)
_ORG_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:บริษัท\s+[\u0e01-\u0e4ca-zA-Z0-9\.\-]+(?:\s+จำกัด(?:\s*\(มหาชน\))?)?|"
    r"กระทรวง[\u0e01-\u0e4c]+|กรม[\u0e01-\u0e4c]+|สำนักงาน[\u0e01-\u0e4c]+|"
    r"ธนาคาร[\u0e01-\u0e4c]+|มหาวิทยาลัย[\u0e01-\u0e4c]+)"
)
_LOCATION_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:กรุงเทพมหานคร|กทม\.|"
    r"(?:จังหวัด|จ\.|อำเภอ|อ\.|ตำบล|ต\.|เขต|แขวง)\s*[\u0e01-\u0e4c]+)"
)
_DATE_RE: Final[re.Pattern[str]] = re.compile(
    r"\d{1,2}\s+"
    r"(?:มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|มิถุนายน|"
    r"กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม|"
    r"ม\.ค\.|ก\.พ\.|มี\.ค\.|เม\.ย\.|พ\.ค\.|มิ\.ย\.|"
    r"ก\.ค\.|ส\.ค\.|ก\.ย\.|ต\.ค\.|พ\.ย\.|ธ\.ค\.)"
    r"(?:\s+(?:พ\.ศ\.\s*)?\d{4})?"
)
_MONEY_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:฿\s*[\d,]+(?:\.\d{1,2})?|[\d,]+(?:\.\d{1,2})?\s*(?:บาท|สตางค์))"
)


def extract_entities(text: str) -> list[EntitySpan]:
    """Extract PERSON, ORG, LOCATION, DATE, and MONEY entities from Thai text."""
    if not text:
        return []

    spans: list[EntitySpan] = []
    patterns: tuple[tuple[EntityKind, re.Pattern[str]], ...] = (
        ("PERSON", _PERSON_RE),
        ("ORG", _ORG_RE),
        ("LOCATION", _LOCATION_RE),
        ("DATE", _DATE_RE),
        ("MONEY", _MONEY_RE),
    )
    for kind, pattern in patterns:
        for match in pattern.finditer(text):
            spans.append(
                EntitySpan(
                    kind=kind,
                    text=match.group(0).strip(),
                    start=match.start(),
                    end=match.end(),
                )
            )
    spans.sort(key=lambda s: (s.start, -(s.end - s.start)))
    return spans


__all__ = ["EntityKind", "EntitySpan", "extract_entities"]
