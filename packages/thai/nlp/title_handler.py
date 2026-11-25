"""Thai honorifics, academic/military ranks, and name title normalization."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

_ABBREV_TO_FULL: Final[dict[str, str]] = {
    "น.ส.": "นางสาว",
    "ดร.": "ด็อกเตอร์",
    "ศ.": "ศาสตราจารย์",
    "รศ.": "รองศาสตราจารย์",
    "ผศ.": "ผู้ช่วยศาสตราจารย์",
    "นพ.": "นายแพทย์",
    "พญ.": "แพทย์หญิง",
    "ทพ.": "ทันตแพทย์",
    "พล.ต.อ.": "พลตำรวจเอก",
    "พล.อ.": "พลเอก",
    "พ.ต.อ.": "พันตำรวจเอก",
    "ร.ต.อ.": "ร้อยตำรวจเอก",
    "ว่าที่ ร.ต.": "ว่าที่ร้อยตรี",
}

_FULL_TO_ABBREV: Final[dict[str, str]] = {v: k for k, v in _ABBREV_TO_FULL.items()}
_PLAIN_TITLES: Final[frozenset[str]] = frozenset(
    {"นาย", "นาง", "นางสาว", "เด็กชาย", "เด็กหญิง", "ด.ช.", "ด.ญ.", "คุณ"}
)

# Priority order when sorting multiple titles (lower = earlier)
_TITLE_PRIORITY: Final[dict[str, int]] = {
    "ศาสตราจารย์": 1,
    "ศ.": 1,
    "รองศาสตราจารย์": 2,
    "รศ.": 2,
    "ผู้ช่วยศาสตราจารย์": 3,
    "ผศ.": 3,
    "ด็อกเตอร์": 4,
    "ดร.": 4,
    "พลตำรวจเอก": 5,
    "พล.ต.อ.": 5,
    "พลเอก": 6,
    "พล.อ.": 6,
    "นายแพทย์": 7,
    "นพ.": 7,
    "แพทย์หญิง": 7,
    "พญ.": 7,
    "นาย": 10,
    "นาง": 10,
    "นางสาว": 10,
    "น.ส.": 10,
    "คุณ": 11,
}

_ALL_TITLES: Final[tuple[str, ...]] = tuple(
    sorted(
        set(_ABBREV_TO_FULL) | set(_FULL_TO_ABBREV) | _PLAIN_TITLES,
        key=len,
        reverse=True,
    )
)


@dataclass(frozen=True, slots=True)
class ParsedTitle:
    """Decomposed Thai title(s) and remaining personal name."""

    titles: tuple[str, ...]
    name: str


def expand_title(title: str) -> str:
    """Expand an abbreviated Thai title to its full form if known."""
    return _ABBREV_TO_FULL.get(title.strip(), title.strip())


def abbreviate_title(title: str) -> str:
    """Abbreviate a full Thai title to its standard short form if known."""
    return _FULL_TO_ABBREV.get(title.strip(), title.strip())


def parse_thai_title(full_name: str) -> ParsedTitle:
    """Extract leading Thai honorifics/ranks and return remaining name."""
    remaining = full_name.strip()
    found: list[str] = []
    while remaining:
        matched: str | None = None
        for cand in _ALL_TITLES:
            if remaining.startswith(cand):
                after = remaining[len(cand) :]
                if not after or after[0].isspace() or cand.endswith("."):
                    matched = cand
                    break
        if matched is None:
            break
        found.append(matched)
        remaining = remaining[len(matched) :].lstrip()
    return ParsedTitle(titles=tuple(found), name=remaining)


def format_thai_title(
    parsed: ParsedTitle,
    *,
    style: str = "abbrev",
) -> str:
    """Sort and format titles in 'abbrev' or 'full' style with the name."""
    ordered = sorted(
        parsed.titles,
        key=lambda t: _TITLE_PRIORITY.get(t, 99),
    )
    if style == "full":
        formatted = [expand_title(t) for t in ordered]
    elif style == "abbrev":
        formatted = [abbreviate_title(t) for t in ordered]
    else:
        raise ValueError(f"Unsupported title style: {style!r}")
    prefix = " ".join(formatted)
    if prefix and parsed.name:
        return f"{prefix} {parsed.name}"
    return prefix or parsed.name


__all__ = [
    "ParsedTitle",
    "abbreviate_title",
    "expand_title",
    "format_thai_title",
    "parse_thai_title",
]
