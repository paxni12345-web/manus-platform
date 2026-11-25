"""Role definition for multi-agent `spreadsheet_modeler` worker."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from packages.contracts.multi import RoleSpec, TrustTier

_DIR = Path(__file__).resolve().parent


def build_role_spec() -> RoleSpec:
    """Return canonical RoleSpec for `spreadsheet_modeler`."""
    prompt = (_DIR / "prompt.md").read_text(encoding="utf-8").strip()
    return RoleSpec(
        name='spreadsheet_modeler',
        title='Spreadsheet Modeler',
        prompt=prompt,
        allowed_tools=['read_file', 'xlsx_create'],
        budget_cap_usd=Decimal('0.450000'),
        trust_tier=TrustTier.restricted,
        can_write_blackboard=False,
    )


ROLE_SPEC = build_role_spec()

__all__ = ["ROLE_SPEC", "build_role_spec"]
