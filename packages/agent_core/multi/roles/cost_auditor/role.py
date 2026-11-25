"""Role definition for multi-agent `cost_auditor` worker."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from packages.contracts.multi import RoleSpec, TrustTier

_DIR = Path(__file__).resolve().parent


def build_role_spec() -> RoleSpec:
    """Return canonical RoleSpec for `cost_auditor`."""
    prompt = (_DIR / "prompt.md").read_text(encoding="utf-8").strip()
    return RoleSpec(
        name='cost_auditor',
        title='Cost Auditor',
        prompt=prompt,
        allowed_tools=['read_file'],
        budget_cap_usd=Decimal('0.250000'),
        trust_tier=TrustTier.trusted,
        can_write_blackboard=True,
    )


ROLE_SPEC = build_role_spec()

__all__ = ["ROLE_SPEC", "build_role_spec"]
