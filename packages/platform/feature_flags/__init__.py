"""Feature flag targeting, store, and cached evaluation service."""

from __future__ import annotations

from packages.platform.feature_flags.rules import FlagContext, evaluate_flag_rules
from packages.platform.feature_flags.service import FeatureFlagService
from packages.platform.feature_flags.store import FeatureFlagStore

__all__ = [
    "FeatureFlagService",
    "FeatureFlagStore",
    "FlagContext",
    "evaluate_flag_rules",
]
