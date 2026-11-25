"""Rule-based Thai address parser extracting house no, moo, soi, road, etc."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from packages.thai.address.gazetteer import canonicalize_province
from packages.thai.nlp.normalize import thai_to_arabic_digits


@dataclass(frozen=True, slots=True)
class ThaiAddress:
    """Structured components of a Thai postal address."""

    house_no: str = ""
    moo: str = ""
    soi: str = ""
    road: str = ""
    subdistrict: str = ""
    district: str = ""
    province: str = ""
    postal_code: str = ""


_POSTAL_RE: Final[re.Pattern[str]] = re.compile(r"\b(\d{5})\b")
_HOUSE_RE: Final[re.Pattern[str]] = re.compile(r"(?:บ้านเลขที่|เลขที่)?\s*(\d+(?:/\d+)?)")
_MOO_RE: Final[re.Pattern[str]] = re.compile(r"(?:หมู่ที่|หมู่|ม\.)\s*(\d+)")
_SOI_RE: Final[re.Pattern[str]] = re.compile(r"(?:ซอย|ซ\.)\s*([^\s,]+(?:\s+\d+)?)")
_ROAD_RE: Final[re.Pattern[str]] = re.compile(r"(?:ถนน|ถ\.)\s*([^\s,]+)")
_SUBDIST_RE: Final[re.Pattern[str]] = re.compile(r"(?:ตำบล|ต\.|แขวง)\s*([^\s,]+)")
_DIST_RE: Final[re.Pattern[str]] = re.compile(r"(?:อำเภอ|อ\.|เขต)\s*([^\s,]+)")
_PROV_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:จังหวัด|จ\.)\s*([^\s,\d]+)|"
    r"(กรุงเทพมหานคร|กรุงเทพฯ|กรุงเทพ|กทม\.?)"
)


def parse_thai_address(raw: str) -> ThaiAddress:
    """Parse an unstructured or messy Thai address string into ThaiAddress."""
    text = thai_to_arabic_digits(re.sub(r"\s+", " ", raw.replace(",", " ")).strip())
    if not text:
        return ThaiAddress()

    postal_m = _POSTAL_RE.search(text)
    postal_code = postal_m.group(1) if postal_m else ""

    house_m = _HOUSE_RE.match(text) or _HOUSE_RE.search(text)
    house_no = house_m.group(1) if house_m else ""

    moo_m = _MOO_RE.search(text)
    moo = moo_m.group(1) if moo_m else ""

    soi_m = _SOI_RE.search(text)
    soi = soi_m.group(1).strip() if soi_m else ""

    road_m = _ROAD_RE.search(text)
    road = road_m.group(1).strip() if road_m else ""

    sub_m = _SUBDIST_RE.search(text)
    subdistrict = sub_m.group(1).strip() if sub_m else ""

    dist_m = _DIST_RE.search(text)
    district = dist_m.group(1).strip() if dist_m else ""

    prov_m = _PROV_RE.search(text)
    province_raw = (prov_m.group(1) or prov_m.group(2) or "") if prov_m else ""
    province = canonicalize_province(province_raw)

    return ThaiAddress(
        house_no=house_no,
        moo=moo,
        soi=soi,
        road=road,
        subdistrict=subdistrict,
        district=district,
        province=province,
        postal_code=postal_code,
    )


__all__ = ["ThaiAddress", "parse_thai_address"]
