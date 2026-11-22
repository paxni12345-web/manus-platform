"""Extract verifiable factual claims from Thai and English reports.

Callers: Claim verifier, deterministic verification pipeline.
Constraints: Pure stdlib + pydantic; zero agent_core or DB imports.
"""

from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

_THAI_TO_ARABIC: dict[int, int] = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")

_THAI_MONTHS: tuple[str, ...] = (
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
    "ม.ค.",
    "ก.พ.",
    "มี.ค.",
    "เม.ย.",
    "พ.ค.",
    "มิ.ย.",
    "ก.ค.",
    "ส.ค.",
    "ก.ย.",
    "ต.ค.",
    "พ.ย.",
    "ธ.ค.",
)

_EN_MONTHS: tuple[str, ...] = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Sept",
    "Oct",
    "Nov",
    "Dec",
)

_THAI_MONTH_ALT = "|".join(re.escape(m) for m in _THAI_MONTHS)
_EN_MONTH_ALT = "|".join(re.escape(m) for m in _EN_MONTHS)

_CITATION_MARKDOWN_RE = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
_URL_RE = re.compile(r"https?://[^\s)\]>\"']+")
_BRACKET_CITE_RE = re.compile(r"\[(\d+|source:[^\]]+|อ้างอิง:[^\]]+)\]", re.IGNORECASE)

_DATE_ISO_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_DATE_SLASH_RE = re.compile(r"\b[0-9๐-๙]{1,2}/[0-9๐-๙]{1,2}/[0-9๐-๙]{2,4}\b")
_DATE_THAI_RE = re.compile(
    rf"(?:[0-9๐-๙]{{1,2}}\s+)?(?:{_THAI_MONTH_ALT})\s+(?:พ\.ศ\.\s*)?[0-9๐-๙]{{4}}"
)
_DATE_BE_YEAR_RE = re.compile(r"พ\.ศ\.\s*[0-9๐-๙]{4}")
_DATE_EN_RE = re.compile(
    rf"\b(?:{_EN_MONTH_ALT})\s+\d{{1,2}}(?:,\s*\d{{4}})?\b"
    rf"|\b\d{{1,2}}\s+(?:{_EN_MONTH_ALT})\s+\d{{4}}\b"
)

_NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9_/.-])[0-9๐-๙]{1,3}(?:,[0-9๐-๙]{3})*"
    r"(?:\.[0-9๐-๙]+)?%?(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_/.-])[0-9๐-๙]+(?:\.[0-9๐-๙]+)?%?(?![A-Za-z0-9_])"
)

_EN_ENTITY_RE = re.compile(
    r"\b(?:[A-Z][a-zA-Z0-9&.-]+(?:\s+[A-Z][a-zA-Z0-9&.-]+)+|[A-Z]{2,6})\b"
)
_THAI_ORG_RE = re.compile(
    r"(?:บริษัท|กระทรวง|สำนักงาน|กรม|ธนาคาร|มหาวิทยาลัย|องค์การ)[ก-๙A-Za-z0-9.\-]+"
)


class ClaimKind(StrEnum):
    """Category of an extracted verifiable factual claim."""

    number = "number"
    date = "date"
    entity = "entity"
    citation = "citation"


class ExtractedClaim(BaseModel):
    """Single factual claim extracted from report text."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1, max_length=64)
    kind: ClaimKind
    raw_text: str = Field(min_length=1, max_length=512)
    normalized_value: str = Field(min_length=1, max_length=512)
    context: str = Field(default="", max_length=1024)
    start_char: int = Field(ge=0)
    end_char: int = Field(ge=0)
    source_ref: str | None = Field(default=None, max_length=2048)


def normalize_thai_digits(text: str) -> str:
    """Convert Thai digits (๐-๙) to ASCII Arabic digits (0-9)."""
    return text.translate(_THAI_TO_ARABIC)


def _snippet(text: str, start: int, end: int, radius: int = 40) -> str:
    left = max(0, start - radius)
    right = min(len(text), end + radius)
    return text[left:right].strip()


def _overlaps(span: tuple[int, int], occupied: list[tuple[int, int]]) -> bool:
    s, e = span
    return any(s < oe and e > os for os, oe in occupied)


def extract_claims(text: str) -> list[ExtractedClaim]:
    """Extract numbers, dates/BE years, entities, and citations from text."""
    if not text.strip():
        return []

    claims: list[ExtractedClaim] = []
    occupied: list[tuple[int, int]] = []
    counter = 0

    def add_claim(
        kind: ClaimKind,
        start: int,
        end: int,
        raw: str,
        normalized: str,
        source_ref: str | None = None,
    ) -> None:
        nonlocal counter
        counter += 1
        claims.append(
            ExtractedClaim(
                id=f"claim-{counter}",
                kind=kind,
                raw_text=raw,
                normalized_value=normalized,
                context=_snippet(text, start, end),
                start_char=start,
                end_char=end,
                source_ref=source_ref,
            )
        )

    for match in _CITATION_MARKDOWN_RE.finditer(text):
        span = match.span()
        occupied.append(span)
        add_claim(
            ClaimKind.citation,
            span[0],
            span[1],
            match.group(0),
            match.group(2),
            source_ref=match.group(2),
        )

    for match in _URL_RE.finditer(text):
        span = match.span()
        if not _overlaps(span, occupied):
            occupied.append(span)
            url = match.group(0).rstrip(".,;:")
            add_claim(ClaimKind.citation, span[0], span[1], url, url, source_ref=url)

    for match in _BRACKET_CITE_RE.finditer(text):
        span = match.span()
        if not _overlaps(span, occupied):
            occupied.append(span)
            inner = match.group(1).strip()
            ref = inner.split(":", 1)[1].strip() if ":" in inner else inner
            add_claim(
                ClaimKind.citation,
                span[0],
                span[1],
                match.group(0),
                ref,
                source_ref=ref,
            )

    for pattern in (
        _DATE_ISO_RE,
        _DATE_THAI_RE,
        _DATE_BE_YEAR_RE,
        _DATE_EN_RE,
        _DATE_SLASH_RE,
    ):
        for match in pattern.finditer(text):
            span = match.span()
            if not _overlaps(span, occupied):
                occupied.append(span)
                raw = match.group(0)
                add_claim(
                    ClaimKind.date,
                    span[0],
                    span[1],
                    raw,
                    normalize_thai_digits(raw).strip(),
                )

    for match in _NUMBER_RE.finditer(text):
        span = match.span()
        if not _overlaps(span, occupied):
            occupied.append(span)
            raw = match.group(0)
            norm = normalize_thai_digits(raw).replace(",", "")
            add_claim(ClaimKind.number, span[0], span[1], raw, norm)

    for pattern in (_THAI_ORG_RE, _EN_ENTITY_RE):
        for match in pattern.finditer(text):
            span = match.span()
            if not _overlaps(span, occupied):
                occupied.append(span)
                raw = match.group(0)
                add_claim(ClaimKind.entity, span[0], span[1], raw, raw.strip())

    claims.sort(key=lambda c: c.start_char)
    return claims


__all__ = [
    "ClaimKind",
    "ExtractedClaim",
    "extract_claims",
    "normalize_thai_digits",
]
