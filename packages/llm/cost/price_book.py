"""Versioned, effective-dated Decimal price book for LLM models.

Callers: Cost forecaster, usage accounting, and unit tests.
Constraints: Strictly Decimal USD math (no floats); supports effective_from dates.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Final

import yaml

from packages.contracts.llm import Usage

_ONE_MILLION: Final[Decimal] = Decimal("1000000")
_USD_QUANTUM: Final[Decimal] = Decimal("0.000001")


@dataclass(frozen=True, slots=True)
class PriceEntry:
    """Versioned model pricing effective from a specific calendar date."""

    model_id: str
    version: str
    effective_from: date
    price_in_per_mtok: Decimal
    price_out_per_mtok: Decimal
    price_cache_read_per_mtok: Decimal = Decimal("0")
    price_cache_write_per_mtok: Decimal = Decimal("0")


class PriceBook:
    """Resolves effective-dated model prices and computes exact Decimal USD costs."""

    def __init__(self, entries: Iterable[PriceEntry] = ()) -> None:
        self._entries: dict[str, list[PriceEntry]] = {}
        for entry in entries:
            self.add(entry)

    def add(self, entry: PriceEntry) -> None:
        """Register a PriceEntry and keep entries sorted by effective_from."""
        bucket = self._entries.setdefault(entry.model_id, [])
        bucket.append(entry)
        bucket.sort(key=lambda e: (e.effective_from, e.version))

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> PriceBook:
        """Build a PriceBook from a parsed YAML/dict config structure."""
        entries: list[PriceEntry] = []
        for row in data.get("prices", []):
            eff = row["effective_from"]
            eff_date = eff if isinstance(eff, date) else date.fromisoformat(str(eff))
            entries.append(
                PriceEntry(
                    model_id=str(row["model_id"]),
                    version=str(row.get("version", "v1")),
                    effective_from=eff_date,
                    price_in_per_mtok=Decimal(str(row["price_in_per_mtok"])),
                    price_out_per_mtok=Decimal(str(row["price_out_per_mtok"])),
                    price_cache_read_per_mtok=Decimal(
                        str(row.get("price_cache_read_per_mtok", "0"))
                    ),
                    price_cache_write_per_mtok=Decimal(
                        str(row.get("price_cache_write_per_mtok", "0"))
                    ),
                )
            )
        return cls(entries)

    @classmethod
    def from_yaml_file(cls, path: Path) -> PriceBook:
        """Load PriceBook from a YAML file path."""
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(raw, Mapping):
            raise ValueError("PriceBook YAML root must be a mapping")
        return cls.from_mapping(raw)

    def get_price(self, model_id: str, *, as_of: date | None = None) -> PriceEntry:
        """Return the active PriceEntry for model_id on as_of date."""
        bucket = self._entries.get(model_id)
        if not bucket:
            raise KeyError(f"Unknown model_id {model_id!r} in PriceBook")
        target = as_of or date.today()
        eligible = [e for e in bucket if e.effective_from <= target]
        if not eligible:
            raise KeyError(
                f"No price entry effective on {target.isoformat()} for {model_id!r}"
            )
        return eligible[-1]

    def calculate_cost(
        self,
        model_id: str,
        usage: Usage,
        *,
        as_of: date | None = None,
    ) -> Decimal:
        """Compute exact Decimal USD cost for usage under effective pricing."""
        p = self.get_price(model_id, as_of=as_of)
        raw = (
            Decimal(usage.tokens_in) * p.price_in_per_mtok
            + Decimal(usage.tokens_out) * p.price_out_per_mtok
            + Decimal(usage.cache_read_tokens) * p.price_cache_read_per_mtok
            + Decimal(usage.cache_write_tokens) * p.price_cache_write_per_mtok
        ) / _ONE_MILLION
        return raw.quantize(_USD_QUANTUM, rounding=ROUND_HALF_UP)


__all__ = ["PriceBook", "PriceEntry"]
