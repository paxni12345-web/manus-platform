"""Role definition for multi-agent `document_reader` worker."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from packages.contracts.multi import RoleSpec, TrustTier

_DIR = Path(__file__).resolve().parent


def build_role_spec() -> RoleSpec:
    """Return canonical RoleSpec for `document_reader`."""
    prompt = (_DIR / "prompt.md").read_text(encoding="utf-8").strip()
    return RoleSpec(
        name="document_reader",
        title="Document Reader",
        prompt=prompt,
        allowed_tools=["read_file"],
        budget_cap_usd=Decimal("0.350000"),
        trust_tier=TrustTier.restricted,
        can_write_blackboard=True,
    )


ROLE_SPEC = build_role_spec()

__all__ = ["ROLE_SPEC", "build_role_spec"]
