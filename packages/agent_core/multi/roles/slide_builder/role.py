"""Role definition for multi-agent `slide_builder` worker."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from packages.contracts.multi import RoleSpec, TrustTier

_DIR = Path(__file__).resolve().parent


def build_role_spec() -> RoleSpec:
    """Return canonical RoleSpec for `slide_builder`."""
    prompt = (_DIR / "prompt.md").read_text(encoding="utf-8").strip()
    return RoleSpec(
        name="slide_builder",
        title="Slide Builder",
        prompt=prompt,
        allowed_tools=["read_file", "pptx_create"],
        budget_cap_usd=Decimal("0.450000"),
        trust_tier=TrustTier.restricted,
        can_write_blackboard=False,
    )


ROLE_SPEC = build_role_spec()

__all__ = ["ROLE_SPEC", "build_role_spec"]
