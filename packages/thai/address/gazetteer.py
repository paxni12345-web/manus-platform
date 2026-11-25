"""Thai administrative gazetteer (province/district/subdistrict/postal code)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class AdministrativeUnit:
    """Single Thai administrative hierarchy entry."""

    subdistrict: str
    district: str
    province: str
    postal_code: str


_GAZETTEER: Final[tuple[AdministrativeUnit, ...]] = (
    AdministrativeUnit("สีลม", "บางรัก", "กรุงเทพมหานคร", "10500"),
    AdministrativeUnit("สุริยวงศ์", "บางรัก", "กรุงเทพมหานคร", "10500"),
    AdministrativeUnit("ลุมพินี", "ปทุมวัน", "กรุงเทพมหานคร", "10330"),
    AdministrativeUnit("ปทุมวัน", "ปทุมวัน", "กรุงเทพมหานคร", "10330"),
    AdministrativeUnit("คลองตันเหนือ", "วัฒนา", "กรุงเทพมหานคร", "10110"),
    AdministrativeUnit("พระโขนงเหนือ", "วัฒนา", "กรุงเทพมหานคร", "10110"),
    AdministrativeUnit("จตุจักร", "จตุจักร", "กรุงเทพมหานคร", "10900"),
    AdministrativeUnit("ลาดยาว", "จตุจักร", "กรุงเทพมหานคร", "10900"),
    AdministrativeUnit("ศรีภูมิ", "เมืองเชียงใหม่", "เชียงใหม่", "50200"),
    AdministrativeUnit("ช้างคลาน", "เมืองเชียงใหม่", "เชียงใหม่", "50100"),
    AdministrativeUnit("ในเมือง", "เมืองขอนแก่น", "ขอนแก่น", "40000"),
    AdministrativeUnit("ตลาดใหญ่", "เมืองภูเก็ต", "ภูเก็ต", "83000"),
    AdministrativeUnit("หนองปรือ", "บางละมุง", "ชลบุรี", "20150"),
    AdministrativeUnit("บางกระสอ", "เมืองนนทบุรี", "นนทบุรี", "11000"),
)

_PROVINCE_ALIASES: Final[dict[str, str]] = {
    "กทม": "กรุงเทพมหานคร",
    "กทม.": "กรุงเทพมหานคร",
    "กรุงเทพ": "กรุงเทพมหานคร",
    "กรุงเทพฯ": "กรุงเทพมหานคร",
}


def canonicalize_province(province: str) -> str:
    """Normalize common province abbreviations such as กทม. -> กรุงเทพมหานคร."""
    cleaned = province.strip()
    return _PROVINCE_ALIASES.get(cleaned, cleaned)


def lookup_postal_code(
    *,
    subdistrict: str = "",
    district: str = "",
    province: str = "",
) -> str | None:
    """Look up postal code from gazetteer by subdistrict/district/province."""
    prov = canonicalize_province(province)
    for unit in _GAZETTEER:
        if subdistrict and unit.subdistrict != subdistrict:
            continue
        if district and unit.district != district:
            continue
        if prov and unit.province != prov:
            continue
        return unit.postal_code
    return None


def validate_address_hierarchy(
    *,
    subdistrict: str = "",
    district: str = "",
    province: str = "",
    postal_code: str = "",
) -> tuple[bool, str | None]:
    """Validate consistency between subdistrict, district, province, and postal code."""
    prov = canonicalize_province(province)
    if subdistrict:
        matches = [u for u in _GAZETTEER if u.subdistrict == subdistrict]
        if matches:
            if district and all(u.district != district for u in matches):
                return False, f"ตำบล/แขวง '{subdistrict}' ไม่อยู่ในอำเภอ/เขต '{district}'"
            if prov and all(u.province != prov for u in matches):
                return False, f"ตำบล/แขวง '{subdistrict}' ไม่อยู่ในจังหวัด '{prov}'"
            if postal_code and all(u.postal_code != postal_code for u in matches):
                return (
                    False,
                    f"รหัสไปรษณีย์ '{postal_code}' ไม่ตรงกับ '{subdistrict}'",
                )
            return True, None
    if district and prov:
        dist_matches = [
            u for u in _GAZETTEER if u.district == district and u.province == prov
        ]
        if not dist_matches and any(u.district == district for u in _GAZETTEER):
            return False, f"อำเภอ/เขต '{district}' ไม่อยู่ในจังหวัด '{prov}'"
    return True, None


__all__ = [
    "AdministrativeUnit",
    "canonicalize_province",
    "lookup_postal_code",
    "validate_address_hierarchy",
]
