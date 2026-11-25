"""Thai official public holidays and updatable calendar data registry."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final


@dataclass(frozen=True, slots=True)
class ThaiHoliday:
    """Official Thai public holiday or Buddhist observance day."""

    day: date
    name_th: str
    name_en: str
    is_public_holiday: bool = True


_FIXED_HOLIDAYS: Final[tuple[tuple[int, int, str, str], ...]] = (
    (1, 1, "วันขึ้นปีใหม่", "New Year's Day"),
    (4, 6, "วันจักรี", "Chakri Memorial Day"),
    (4, 13, "วันสงกรานต์", "Songkran Festival"),
    (4, 14, "วันสงกรานต์", "Songkran Festival"),
    (4, 15, "วันสงกรานต์", "Songkran Festival"),
    (5, 1, "วันแรงงานแห่งชาติ", "National Labour Day"),
    (5, 4, "วันฉัตรมงคล", "Coronation Day"),
    (6, 3, "วันเฉลิมพระชนมพรรษาสมเด็จพระนางเจ้าฯ พระบรมราชินี", "Queen's Birthday"),
    (7, 28, "วันเฉลิมพระชนมพรรษาพระบาทสมเด็จพระเจ้าอยู่หัว", "King's Birthday"),
    (8, 12, "วันแม่แห่งชาติ", "Mother's Day"),
    (10, 13, "วันนวมินทรมหาราช", "King Bhumibol Memorial Day"),
    (10, 23, "วันปิยมหาราช", "Chulalongkorn Day"),
    (12, 5, "วันพ่อแห่งชาติ", "Father's Day"),
    (12, 10, "วันรัฐธรรมนูญ", "Constitution Day"),
    (12, 31, "วันสิ้นปี", "New Year's Eve"),
)

# Updatable lunar/Buddhist holidays keyed by CE year
_LUNAR_HOLIDAYS: dict[int, list[tuple[int, int, str, str, bool]]] = {
    2025: [
        (2, 12, "วันมาฆบูชา", "Makha Bucha Day", True),
        (5, 11, "วันวิสาขบูชา", "Visakha Bucha Day", True),
        (7, 10, "วันอาสาฬหบูชา", "Asalha Bucha Day", True),
        (7, 11, "วันเข้าพรรษา", "Buddhist Lent Day", False),
    ],
    2026: [
        (3, 3, "วันมาฆบูชา", "Makha Bucha Day", True),
        (5, 31, "วันวิสาขบูชา", "Visakha Bucha Day", True),
        (7, 29, "วันอาสาฬหบูชา", "Asalha Bucha Day", True),
        (7, 30, "วันเข้าพรรษา", "Buddhist Lent Day", False),
    ],
}


def register_lunar_holidays(
    ce_year: int,
    entries: list[tuple[int, int, str, str, bool]],
) -> None:
    """Register or update lunar/Buddhist holidays for a given CE year."""
    _LUNAR_HOLIDAYS[ce_year] = list(entries)


def get_thai_holidays(ce_year: int) -> list[ThaiHoliday]:
    """Return sorted list of Thai holidays for the specified CE year."""
    holidays = [
        ThaiHoliday(
            day=date(ce_year, month, day),
            name_th=name_th,
            name_en=name_en,
            is_public_holiday=True,
        )
        for month, day, name_th, name_en in _FIXED_HOLIDAYS
    ]
    for month, day, name_th, name_en, is_pub in _LUNAR_HOLIDAYS.get(ce_year, []):
        holidays.append(
            ThaiHoliday(
                day=date(ce_year, month, day),
                name_th=name_th,
                name_en=name_en,
                is_public_holiday=is_pub,
            )
        )
    holidays.sort(key=lambda h: h.day)
    return holidays


def is_thai_holiday(day: date, *, public_only: bool = True) -> ThaiHoliday | None:
    """Return matching ThaiHoliday if `day` is a holiday, else None."""
    for holiday in get_thai_holidays(day.year):
        if holiday.day == day and (not public_only or holiday.is_public_holiday):
            return holiday
    return None


__all__ = [
    "ThaiHoliday",
    "get_thai_holidays",
    "is_thai_holiday",
    "register_lunar_holidays",
]
