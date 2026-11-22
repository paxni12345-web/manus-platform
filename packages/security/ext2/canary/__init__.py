"""Canary token and decoy placement package."""

from __future__ import annotations

from packages.security.ext2.canary.placement import (
    DecoyFileSpec,
    build_decoy_plan,
    filter_normal_workspace_paths,
)
from packages.security.ext2.canary.tokens import CanaryAsset, CanaryRegistry

__all__ = [
    "CanaryAsset",
    "CanaryRegistry",
    "DecoyFileSpec",
    "build_decoy_plan",
    "filter_normal_workspace_paths",
]
