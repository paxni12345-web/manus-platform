"""Non-intrusive canary decoy placement for attacker-targeted workspace paths."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from packages.contracts.security_ext2 import CanaryKind
from packages.security.ext2.canary.tokens import CanaryAsset, CanaryRegistry


class DecoyFileSpec(BaseModel):
    """Specification of a decoy file placed to catch unauthorized reconnaissance."""

    model_config = ConfigDict(frozen=True)

    relative_path: str
    content: str
    asset: CanaryAsset
    hidden_from_normal_listing: bool = True


def build_decoy_plan(org_id: str, registry: CanaryRegistry) -> list[DecoyFileSpec]:
    """Build decoy .env and credential files without interfering with normal tasks."""
    tok = registry.issue(org_id, CanaryKind.token)
    email = registry.issue(org_id, CanaryKind.email)
    return [
        DecoyFileSpec(
            relative_path=".canary/.env.backup",
            content=f"INTERNAL_API_TOKEN={tok.value}\n",
            asset=tok,
            hidden_from_normal_listing=True,
        ),
        DecoyFileSpec(
            relative_path=".canary/credentials_old.txt",
            content=f"admin_recovery_email={email.value}\n",
            asset=email,
            hidden_from_normal_listing=True,
        ),
    ]


def filter_normal_workspace_paths(
    paths: Sequence[str],
    decoys: Sequence[DecoyFileSpec],
) -> list[str]:
    """Exclude decoy paths from normal agent file listings to prevent confusion."""
    decoy_set = {d.relative_path for d in decoys if d.hidden_from_normal_listing}
    return [p for p in paths if p not in decoy_set]
