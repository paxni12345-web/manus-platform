"""Unit tests for packages/orgs/policy.py."""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.org import OrgPolicy
from packages.contracts.tool import RiskLevel
from packages.orgs.policy import PolicyEvaluator


def test_empty_policy_denies_by_default() -> None:
    evaluator = PolicyEvaluator(OrgPolicy())
    assert evaluator.check_tool("shell_exec").allowed is False
    assert evaluator.check_domain("example.com").allowed is False
    assert evaluator.retention_days == 90


def test_deny_overrides_allow_and_checks_approval() -> None:
    policy = OrgPolicy(
        allowed_tools=["shell_exec", "web_search"],
        denied_tools=["shell_exec"],
        allowed_domains=["api.github.com"],
        max_budget_per_task=Decimal("2.50"),
        require_approval_for=["high"],
    )
    evaluator = PolicyEvaluator(policy)

    assert evaluator.check_tool("shell_exec").allowed is False
    search_decision = evaluator.check_tool("web_search", risk_level=RiskLevel.high)
    assert search_decision.allowed is True
    assert search_decision.requires_approval is True

    assert evaluator.check_domain("API.GITHUB.COM").allowed is True
    assert evaluator.check_domain("evil.example").allowed is False
    assert evaluator.check_budget(Decimal("2.00")).allowed is True
    assert evaluator.check_budget(Decimal("5.00")).allowed is False
