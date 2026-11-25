"""Role definition for multi-agent `summarizer` worker."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from packages.contracts.multi import RoleSpec, TrustTier

_DIR = Path(__file__).resolve().parent


def build_role_spec() -> RoleSpec:
    """Return canonical RoleSpec for `summarizer`."""
    prompt = (_DIR / "prompt.md").read_text(encoding="utf-8").strip()
    return RoleSpec(
        name="summarizer",
        title="Summarizer",
        prompt=prompt,
        allowed_tools=["read_file"],
        budget_cap_usd=Decimal("0.250000"),
        trust_tier=TrustTier.restricted,
        can_write_blackboard=True,
    )


ROLE_SPEC = build_role_spec()

__all__ = ["ROLE_SPEC", "build_role_spec"]
