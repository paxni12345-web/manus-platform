"""Unit tests for conflict_resolver verifying user > team > global > system."""

from __future__ import annotations

from packages.agent_core.learning.ext2.conflict_resolver import (
    ScopedRule,
    resolve_conflicts,
)


def test_conflict_resolver_prefers_user_over_team_over_system() -> None:
    rules = [
        ScopedRule(key="date_format", scope="system", value="MM/DD/YYYY"),
        ScopedRule(key="date_format", scope="global", value="YYYY-MM-DD"),
        ScopedRule(key="date_format", scope="team", value="DD/MM/YYYY"),
        ScopedRule(key="date_format", scope="user", value="DD MMM YYYY"),
        ScopedRule(key="currency", scope="system", value="USD"),
        ScopedRule(key="currency", scope="team", value="THB"),
    ]
    resolved = resolve_conflicts(rules)
    assert resolved["date_format"].scope == "user"
    assert resolved["date_format"].value == "DD MMM YYYY"
    assert resolved["currency"].scope == "team"
    assert resolved["currency"].value == "THB"
