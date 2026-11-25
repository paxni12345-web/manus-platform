"""Canonical Thai postal address formatter and postal-code auto-corrector."""

from __future__ import annotations

from packages.thai.address.gazetteer import canonicalize_province, lookup_postal_code
from packages.thai.address.parser import ThaiAddress, parse_thai_address


def normalize_thai_address(raw_or_parsed: str | ThaiAddress) -> str:
    """Format a Thai address into a single canonical standard string."""
    addr = (
        parse_thai_address(raw_or_parsed)
        if isinstance(raw_or_parsed, str)
        else raw_or_parsed
    )
    province = canonicalize_province(addr.province)
    is_bkk = province == "กรุงเทพมหานคร"

    postal = addr.postal_code
    if not postal:
        postal = (
            lookup_postal_code(
                subdistrict=addr.subdistrict,
                district=addr.district,
                province=province,
            )
            or ""
        )

    parts: list[str] = []
    if addr.house_no:
        parts.append(addr.house_no)
    if addr.moo:
        parts.append(f"หมู่ {addr.moo}")
    if addr.soi:
        parts.append(f"ซอย{addr.soi}")
    if addr.road:
        parts.append(f"ถนน{addr.road}")
    if addr.subdistrict:
        prefix = "แขวง" if is_bkk else "ตำบล"
        parts.append(f"{prefix}{addr.subdistrict}")
    if addr.district:
        prefix = "เขต" if is_bkk else "อำเภอ"
        parts.append(f"{prefix}{addr.district}")
    if province:
        parts.append(province if is_bkk else f"จังหวัด{province}")
    if postal:
        parts.append(postal)
    return " ".join(parts)


__all__ = ["normalize_thai_address"]
