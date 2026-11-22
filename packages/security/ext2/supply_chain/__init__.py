"""Supply-chain security package: allowlist, SBOM, and typosquat detection."""

from __future__ import annotations

from packages.security.ext2.supply_chain.allowlist import (
    AllowedArtifact,
    SupplyChainAllowlist,
)
from packages.security.ext2.supply_chain.sbom import (
    SbomComponent,
    SbomDocument,
    generate_sbom,
    sbom_to_json,
)
from packages.security.ext2.supply_chain.typosquat import (
    TyposquatMatch,
    detect_typosquat,
)

__all__ = [
    "AllowedArtifact",
    "SbomComponent",
    "SbomDocument",
    "SupplyChainAllowlist",
    "TyposquatMatch",
    "detect_typosquat",
    "generate_sbom",
    "sbom_to_json",
]
