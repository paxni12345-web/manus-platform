"""Thai Baht (THB) currency formatting, parsing, and satang splitting."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Literal

CurrencyStyle = Literal["symbol", "code", "thai", "short"]

_PARSE_RE = re.compile(r"[^\d.\-]")


def split_baht_satang(amount: int | float | str | Decimal) -> tuple[int, int]:
    """Split a THB amount into (baht, satang) integer tuple rounded HALF_UP."""
    dec = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = -1 if dec < 0 else 1
    total_satang = abs(int((dec * 100).to_integral_value()))
    baht, satang = divmod(total_satang, 100)
    return sign * baht, satang


def format_thb(
    amount: int | float | str | Decimal,
    *,
    style: CurrencyStyle = "symbol",
    show_satang: bool = True,
) -> str:
    """Format a THB amount in 'symbol' (฿), 'code' (THB), 'thai' (บาท), or 'short'."""
    dec = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if style == "short":
        abs_val = abs(dec)
        prefix = "-" if dec < 0 else ""
        if abs_val >= Decimal("1000000"):
            return f"{prefix}฿{(abs_val / Decimal('1000000')):.2f}M"
        if abs_val >= Decimal("1000"):
            return f"{prefix}฿{(abs_val / Decimal('1000')):.2f}K"
        return f"{prefix}฿{abs_val:,.2f}"

    formatted = f"{dec:,.2f}" if show_satang else f"{int(dec):,}"
    if style == "symbol":
        return f"฿{formatted}"
    if style == "code":
        return f"THB {formatted}"
    if style == "thai":
        return f"{formatted} บาท"
    raise ValueError(f"Unsupported currency style: {style!r}")


def parse_thb(text: str) -> Decimal:
    """Parse a formatted Thai currency string into Decimal('0.00')."""
    cleaned = _PARSE_RE.sub("", text.strip())
    if not cleaned or cleaned in {"-", ".", "-."}:
        raise ValueError(f"Cannot parse THB amount from {text!r}")
    try:
        return Decimal(cleaned).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError(f"Cannot parse THB amount from {text!r}") from exc


__all__ = ["CurrencyStyle", "format_thb", "parse_thb", "split_baht_satang"]
