"""Stateless Thai 13-digit Revenue Department Tax ID mod-11 checksum validator."""

from __future__ import annotations

from packages.thai.forms.validators import validate_tax_id


def validate_thai_tax_id(raw_tax_id: str) -> bool:
    """Validate 13-digit Thai Tax ID using mod-11 checksum (stateless)."""
    return validate_tax_id(raw_tax_id)


__all__ = ["validate_thai_tax_id"]
