"""Conflict resolver enforcing precedence: user > team > global > system.

Callers: agent_core prompt assembly, playbook_builder.
Constraints: Deterministic precedence by scope; <= 300 LOC.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

_SCOPE_PRIORITY: Final[dict[str, int]] = {
    "user": 4,
    "team": 3,
    "global": 2,
    "system": 1,
}


class ScopedRule(BaseModel):
    """A learned rule, preference, or lesson tagged with a conflict key and scope."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=128)
    scope: str = Field(pattern="^(user|team|global|system)$")
    value: str = Field(min_length=1, max_length=500)


def resolve_conflicts(rules: list[ScopedRule]) -> dict[str, ScopedRule]:
    """Resolve conflicting rules per `key` using user > team > global > system."""
    winners: dict[str, ScopedRule] = {}
    for rule in rules:
        current = winners.get(rule.key)
        if current is None:
            winners[rule.key] = rule
            continue
        if _SCOPE_PRIORITY[rule.scope] > _SCOPE_PRIORITY[current.scope]:
            winners[rule.key] = rule
    return winners


__all__ = ["ScopedRule", "resolve_conflicts"]
