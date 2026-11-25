"""Role definition for multi-agent `browser_operator` worker."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from packages.contracts.multi import RoleSpec, TrustTier

_DIR = Path(__file__).resolve().parent


def build_role_spec() -> RoleSpec:
    """Return canonical RoleSpec for `browser_operator`."""
    prompt = (_DIR / "prompt.md").read_text(encoding="utf-8").strip()
    return RoleSpec(
        name="browser_operator",
        title="Browser Operator",
        prompt=prompt,
        allowed_tools=[
            "browser_navigate",
            "browser_view",
            "browser_click",
            "request_takeover",
        ],
        budget_cap_usd=Decimal("0.500000"),
        trust_tier=TrustTier.restricted,
        can_write_blackboard=False,
    )


ROLE_SPEC = build_role_spec()

__all__ = ["ROLE_SPEC", "build_role_spec"]
