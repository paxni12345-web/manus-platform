"""Unit tests for packages.thai.address.parser."""

from __future__ import annotations

from packages.thai.address.parser import parse_thai_address


def test_parse_messy_thai_address_variants() -> None:
    a1 = parse_thai_address(
        "99/12 หมู่ 4 ซ.สุขุมวิท 55 ถ.สุขุมวิท แขวงคลองตันเหนือ เขตวัฒนา กทม. 10110"
    )
    assert a1.house_no == "99/12"
    assert a1.moo == "4"
    assert a1.subdistrict == "คลองตันเหนือ"
    assert a1.district == "วัฒนา"
    assert a1.province == "กรุงเทพมหานคร"
    assert a1.postal_code == "10110"

    a2 = parse_thai_address("๑๒๓ ต.ศรีภูมิ อ.เมืองเชียงใหม่ จ.เชียงใหม่ ๕๐๒๐๐")
    assert a2.house_no == "123"
    assert a2.subdistrict == "ศรีภูมิ"
    assert a2.district == "เมืองเชียงใหม่"
    assert a2.province == "เชียงใหม่"
    assert a2.postal_code == "50200"
