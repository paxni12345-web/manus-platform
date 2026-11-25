"""Org DLP policy evaluation and conflict detection."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.enterprise import DlpAction, DlpPolicy, DlpRule, DlpScanPoint


@dataclass(frozen=True, slots=True)
class PolicyConflict:
    """Represents conflicting enabled rules for the same category and scan point."""

    category: str
    scan_point: DlpScanPoint
    rule_ids: tuple[str, ...]
    actions: tuple[DlpAction, ...]


_ACTION_PRECEDENCE: dict[DlpAction, int] = {
    DlpAction.allow: 0,
    DlpAction.warn: 1,
    DlpAction.redact: 2,
    DlpAction.quarantine: 3,
    DlpAction.block: 4,
}


def detect_policy_conflicts(policy: DlpPolicy) -> list[PolicyConflict]:
    """Detect enabled rules sharing (category, scan_point) with different actions."""
    grouped: dict[tuple[str, DlpScanPoint], list[DlpRule]] = {}
    for rule in policy.rules:
        if not rule.enabled:
            continue
        grouped.setdefault((rule.category, rule.scan_point), []).append(rule)

    conflicts: list[PolicyConflict] = []
    for (category, scan_point), rules in grouped.items():
        distinct_actions = {r.action for r in rules}
        if len(distinct_actions) > 1:
            conflicts.append(
                PolicyConflict(
                    category=category,
                    scan_point=scan_point,
                    rule_ids=tuple(r.rule_id for r in rules),
                    actions=tuple(r.action for r in rules),
                )
            )
    return conflicts


def resolve_rule_for_category(
    policy: DlpPolicy,
    category: str,
    scan_point: DlpScanPoint,
) -> DlpRule | None:
    """Resolve the highest-precedence enabled rule matching category or wildcard."""
    candidates = [
        r
        for r in policy.rules
        if r.enabled
        and r.scan_point == scan_point
        and (
            r.category == category
            or r.category == "*"
            or category.startswith(f"{r.category}:")
        )
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda r: _ACTION_PRECEDENCE[r.action])


def highest_action(
    actions: list[DlpAction], default: DlpAction = DlpAction.allow
) -> DlpAction:
    """Return the strictest DlpAction among a list of actions."""
    if not actions:
        return default
    return max(actions, key=lambda a: _ACTION_PRECEDENCE[a])


__all__ = [
    "PolicyConflict",
    "detect_policy_conflicts",
    "highest_action",
    "resolve_rule_for_category",
]
