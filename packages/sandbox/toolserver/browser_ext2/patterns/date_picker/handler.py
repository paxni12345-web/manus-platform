"""Date picker pattern handler: supports Thai Buddhist Era (พ.ศ.) and CE (ค.ศ.)."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_BE_OFFSET = 543
_THAI_ERA_RE = re.compile(
    r"(พ\.ศ\.|พุทธศักราช|มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|"
    r"มิถุนายน|กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม)"
)
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2}|25\d{2}|26\d{2})\b")
_ISO_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_DMY_DATE_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def _selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id.strip():
        return f"#{tag_id.strip()}"
    classes = tag.get("class")
    if isinstance(classes, list) and classes:
        return f"{tag.name}.{'.'.join(str(c) for c in classes[:2] if c)}"
    return tag.name


def _find_picker(soup: BeautifulSoup) -> Tag | None:
    for tag in soup.find_all(["div", "section", "input"]):
        if tag.name == "input" and str(tag.get("type", "")).lower() == "date":
            return tag
        role = str(tag.get("role", "")).lower()
        classes = " ".join(str(c).lower() for c in (tag.get("class") or []))
        if (
            role in {"datepicker", "grid"}
            or "datepicker" in classes
            or "calendar" in classes
        ):
            return tag
        if tag.has_attr("data-calendar-era"):
            return tag
    return None


def _detect_era(picker: Tag, soup: BeautifulSoup) -> str:
    explicit = str(picker.get("data-calendar-era", "")).upper()
    if explicit in {"BE", "CE"}:
        return explicit
    text = soup.get_text(" ", strip=True)
    if _THAI_ERA_RE.search(text):
        return "BE"
    for match in _YEAR_RE.finditer(text):
        if int(match.group(1)) >= 2400:
            return "BE"
    return "CE"


def _parse_target_date(raw: str) -> tuple[int, int, int] | None:
    """Parse YYYY-MM-DD or DD/MM/YYYY and normalize year to CE."""
    raw = raw.strip()
    m_iso = _ISO_DATE_RE.match(raw)
    if m_iso:
        y, m, d = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
        ce_y = y - _BE_OFFSET if y >= 2400 else y
        return ce_y, m, d
    m_dmy = _DMY_DATE_RE.match(raw)
    if m_dmy:
        d, m, y = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        ce_y = y - _BE_OFFSET if y >= 2400 else y
        return ce_y, m, d
    return None


class DatePickerHandler:
    """Handle date pickers in both Thai Buddhist Era (พ.ศ.) and CE (ค.ศ.)."""

    pattern_id: str = "date_picker"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a date input or calendar widget is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return _find_picker(soup) is not None

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit fill/click actions using the calendar's native era (BE or CE)."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        picker = _find_picker(soup)
        if picker is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
            )

        era = _detect_era(picker, soup)
        raw_target = str(snapshot.metadata.get("target_date", "")).strip()
        if not raw_target:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=False,
                requires_handoff=True,
                handoff_reason="No target_date provided in snapshot metadata.",
                extracted={"era": era},
                attempts=min(1, max_attempts),
            )

        parsed = _parse_target_date(raw_target)
        if parsed is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=False,
                requires_handoff=True,
                handoff_reason=f"Unsupported target_date format: {raw_target}",
                extracted={"era": era},
                attempts=1,
            )

        ce_year, month, day = parsed
        be_year = ce_year + _BE_OFFSET
        display_year = be_year if era == "BE" else ce_year
        ce_iso = f"{ce_year:04d}-{month:02d}-{day:02d}"
        display_value = (
            f"{day:02d}/{month:02d}/{display_year}" if era == "BE" else ce_iso
        )

        actions: list[PatternAction] = []
        day_btn = soup.find(
            ["button", "td", "a"],
            attrs={"data-day": str(day)},
        )
        if picker.name == "input" and str(picker.get("type", "")).lower() == "date":
            actions.append(
                PatternAction(
                    kind="fill",
                    selector=_selector(picker),
                    value=ce_iso,
                    note=f"Fill date input with CE ISO {ce_iso} (BE {be_year})",
                )
            )
        elif day_btn is not None:
            actions.append(
                PatternAction(
                    kind="click",
                    selector=_selector(day_btn),
                    value=display_value,
                    note=f"Select calendar day {day} ({era} {display_year})",
                )
            )
        else:
            actions.append(
                PatternAction(
                    kind="fill",
                    selector=_selector(picker),
                    value=display_value,
                    note=f"Enter date {display_value} ({era})",
                )
            )

        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=tuple(actions),
            extracted={
                "era": era,
                "ce_date": ce_iso,
                "be_year": be_year,
                "display_year": display_year,
                "display_value": display_value,
            },
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that selected date changed in input value or aria-selected."""
        b_soup = BeautifulSoup(before.html, "html.parser")
        a_soup = BeautifulSoup(after.html, "html.parser")
        b_sel = b_soup.select_one('[aria-selected="true"]')
        a_sel = a_soup.select_one('[aria-selected="true"]')
        if a_sel is not None and (
            b_sel is None or a_sel.get_text() != b_sel.get_text()
        ):
            return True
        b_inp = b_soup.find("input")
        a_inp = a_soup.find("input")
        if b_inp is not None and a_inp is not None:
            return str(a_inp.get("value", "")) != str(b_inp.get("value", ""))
        return after.text != before.text


HANDLER = DatePickerHandler()

__all__ = ["DatePickerHandler", "HANDLER"]
