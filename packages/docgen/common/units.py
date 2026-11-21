"""Unit conversion helpers between pt, px, emu, cm, and inches.

Callers: docgen/common/layout, docgen/pptx, docgen/docx, docgen/pdf.
Constraints: 1 inch = 72 pt = 96 px = 2.54 cm = 914400 EMU.
"""

from __future__ import annotations

import re
from typing import Final

EMU_PER_INCH: Final[int] = 914_400
EMU_PER_PT: Final[int] = 12_700
EMU_PER_CM: Final[float] = 360_000.0
PT_PER_INCH: Final[float] = 72.0
PX_PER_INCH: Final[float] = 96.0
CM_PER_INCH: Final[float] = 2.54

_LENGTH_RE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*(pt|px|cm|in|emu)?\s*$", re.I)


def pt_to_emu(pt: float) -> int:
    """Convert typographic points to English Metric Units (EMU)."""
    return round(pt * EMU_PER_PT)


def emu_to_pt(emu: int) -> float:
    """Convert English Metric Units (EMU) to typographic points."""
    return emu / EMU_PER_PT


def cm_to_emu(cm: float) -> int:
    """Convert centimeters to English Metric Units (EMU)."""
    return round(cm * EMU_PER_CM)


def emu_to_cm(emu: int) -> float:
    """Convert English Metric Units (EMU) to centimeters."""
    return emu / EMU_PER_CM


def inch_to_emu(inches: float) -> int:
    """Convert inches to English Metric Units (EMU)."""
    return round(inches * EMU_PER_INCH)


def emu_to_inch(emu: int) -> float:
    """Convert English Metric Units (EMU) to inches."""
    return emu / EMU_PER_INCH


def pt_to_px(pt: float, dpi: float = PX_PER_INCH) -> float:
    """Convert points to pixels at the given DPI (default 96)."""
    return pt * (dpi / PT_PER_INCH)


def px_to_pt(px: float, dpi: float = PX_PER_INCH) -> float:
    """Convert pixels at the given DPI (default 96) to points."""
    return px * (PT_PER_INCH / dpi)


def cm_to_pt(cm: float) -> float:
    """Convert centimeters to points."""
    return (cm / CM_PER_INCH) * PT_PER_INCH


def pt_to_cm(pt: float) -> float:
    """Convert points to centimeters."""
    return (pt / PT_PER_INCH) * CM_PER_INCH


def parse_length_pt(value: str | float | int) -> float:
    """Parse a length string (e.g. '12pt', '2.5cm', '96px', '1in') into points."""
    if isinstance(value, (int, float)):
        return float(value)
    match = _LENGTH_RE.match(value)
    if not match:
        raise ValueError(f"Unsupported length value: {value!r}")
    num = float(match.group(1))
    unit = (match.group(2) or "pt").lower()
    if unit == "pt":
        return num
    if unit == "px":
        return px_to_pt(num)
    if unit == "cm":
        return cm_to_pt(num)
    if unit == "in":
        return num * PT_PER_INCH
    if unit == "emu":
        return emu_to_pt(round(num))
    raise ValueError(f"Unsupported length unit: {unit!r}")
