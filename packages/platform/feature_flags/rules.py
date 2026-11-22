"""Deterministic feature flag targeting rules (% rollout, org, plan).

Callers: FeatureFlagService and API flags endpoint.
Constraints: Deterministic SHA-256 bucketing; same user/org always gets same result.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class FlagContext:
    """Subject attributes used to evaluate feature flag targeting rules."""

    user_id: str | None = None
    org_id: str | None = None
    plan_id: str | None = None


def _rollout_bucket(flag_key: str, subject_id: str) -> int:
    digest = hashlib.sha256(f"{flag_key}:{subject_id}".encode()).digest()
    return int.from_bytes(digest[:4], "big") % 100


def evaluate_flag_rules(
    key: str,
    *,
    enabled: bool,
    rules: dict[str, Any],
    context: FlagContext,
) -> bool:
    """Evaluate a flag against org_allowlist, plan_allowlist, and % rollout."""
    if not enabled:
        return False
    if not rules:
        return True

    org_allow = rules.get("org_allowlist")
    if isinstance(org_allow, list) and org_allow:
        if context.org_id and context.org_id in org_allow:
            return True

    plan_allow = rules.get("plan_allowlist")
    if isinstance(plan_allow, list) and plan_allow:
        if context.plan_id and context.plan_id in plan_allow:
            return True

    rollout = rules.get("rollout_pct")
    if isinstance(rollout, int | float):
        subject = context.org_id or context.user_id
        if not subject:
            return False
        return _rollout_bucket(key, subject) < int(rollout)

    if isinstance(org_allow, list) or isinstance(plan_allow, list):
        return False
    return True


__all__ = ["FlagContext", "evaluate_flag_rules"]
