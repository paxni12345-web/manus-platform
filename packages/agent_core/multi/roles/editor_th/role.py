"""Role definition for multi-agent `editor_th` worker."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from packages.contracts.multi import RoleSpec, TrustTier

_DIR = Path(__file__).resolve().parent


def build_role_spec() -> RoleSpec:
    """Return canonical RoleSpec for `editor_th`."""
    prompt = (_DIR / "prompt.md").read_text(encoding="utf-8").strip()
    return RoleSpec(
        name="editor_th",
        title="Editor Th",
        prompt=prompt,
        allowed_tools=["read_file"],
        budget_cap_usd=Decimal("0.300000"),
        trust_tier=TrustTier.trusted,
        can_write_blackboard=True,
    )


ROLE_SPEC = build_role_spec()

__all__ = ["ROLE_SPEC", "build_role_spec"]
