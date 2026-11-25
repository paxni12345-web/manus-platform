"""Role definition for multi-agent `scheduler_ops` worker."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from packages.contracts.multi import RoleSpec, TrustTier

_DIR = Path(__file__).resolve().parent


def build_role_spec() -> RoleSpec:
    """Return canonical RoleSpec for `scheduler_ops`."""
    prompt = (_DIR / "prompt.md").read_text(encoding="utf-8").strip()
    return RoleSpec(
        name='scheduler_ops',
        title='Scheduler Ops',
        prompt=prompt,
        allowed_tools=['schedule_list', 'schedule_create'],
        budget_cap_usd=Decimal('0.300000'),
        trust_tier=TrustTier.restricted,
        can_write_blackboard=False,
    )


ROLE_SPEC = build_role_spec()

__all__ = ["ROLE_SPEC", "build_role_spec"]
