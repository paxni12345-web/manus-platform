"""Stateless Thai 13-digit National ID mod-11 checksum validator.

Constraints: NEVER store or log raw 13-digit Thai National IDs.
"""

from __future__ import annotations

from packages.thai.forms.validators import validate_thai_id_checksum


def validate_national_id(raw_id: str) -> bool:
    """Validate 13-digit Thai National ID using mod-11 checksum (stateless)."""
    return validate_thai_id_checksum(raw_id)


def mask_thai_id(raw_id: str) -> str:
    """Return a masked representation (x-xxxx-xxxxx-xx-d) without exposing full ID."""
    digits = "".join(ch for ch in raw_id if ch.isdigit())
    if len(digits) != 13:
        return "invalid-id"
    return f"x-xxxx-xxxxx-xx-{digits[-1]}"


__all__ = ["mask_thai_id", "validate_national_id"]
