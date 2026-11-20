"""Unit tests for `packages/security/risk_classifier.py`.

Verifies baseline tool-to-RiskLevel mappings, high-risk categories, destructive
`shell_exec` command escalation, and monotonic `declared_risk` escalation.
"""

from __future__ import annotations

import pytest

from packages.contracts.tool import RiskLevel
from packages.security.risk_classifier import (
    ActionCategory,
    classify_action_risk,
    classify_risk,
)

pytestmark = [pytest.mark.unit, pytest.mark.security]


@pytest.mark.parametrize(
    ("tool_name", "expected_risk"),
    [
        ("file_read", RiskLevel.low),
        ("file_search", RiskLevel.low),
        ("file_list", RiskLevel.low),
        ("shell_view", RiskLevel.low),
        ("web_search", RiskLevel.low),
        ("web_fetch", RiskLevel.low),
        ("browser_view", RiskLevel.low),
        ("todo_update", RiskLevel.low),
        ("finish", RiskLevel.low),
        ("file_write", RiskLevel.medium),
        ("file_edit", RiskLevel.medium),
        ("shell_exec", RiskLevel.medium),
        ("python_exec", RiskLevel.medium),
        ("browser_click", RiskLevel.medium),
        ("expose_port", RiskLevel.medium),
        ("spawn_subagent", RiskLevel.medium),
        ("deploy_site", RiskLevel.high),
    ],
)
def test_baseline_tool_table_mapping(tool_name: str, expected_risk: RiskLevel) -> None:
    """Registered tools map accurately to low, medium, and high baseline risks."""
    assert classify_risk(tool_name) == expected_risk
    assert classify_action_risk(tool_name).risk == expected_risk


def test_shell_exec_escalates_for_bulk_delete_commands() -> None:
    """Medium-risk `shell_exec` elevates to high when args invoke bulk deletion."""
    safe = classify_action_risk("shell_exec", {"command": "pytest -q"})
    assert safe.risk == RiskLevel.medium

    bulk = classify_action_risk("shell_exec", {"command": "rm -rf ./old_output"})
    assert bulk.risk == RiskLevel.high
    assert bulk.category == ActionCategory.bulk_delete


@pytest.mark.parametrize(
    "category",
    [
        ActionCategory.bulk_delete,
        ActionCategory.financial,
        ActionCategory.external_message,
        ActionCategory.deploy,
        ActionCategory.user_account,
    ],
)
def test_high_risk_categories_force_high_risk(category: ActionCategory) -> None:
    """Explicit high-risk action categories classify unconditionally as high risk."""
    assessment = classify_action_risk("custom_action", category=category)
    assert assessment.risk == RiskLevel.high
    assert assessment.category == category


@pytest.mark.parametrize(
    ("action_name", "expected_cat"),
    [
        ("payment_charge", ActionCategory.financial),
        ("charge", ActionCategory.financial),
        ("send_email", ActionCategory.external_message),
        ("delete_account", ActionCategory.user_account),
        ("drop_table", ActionCategory.bulk_delete),
        ("publish_site", ActionCategory.deploy),
    ],
)
def test_keyword_and_declared_risk_escalation(
    action_name: str, expected_cat: ActionCategory
) -> None:
    """Keyword-matched actions map to high risk; declared_risk only raises risk."""
    res = classify_action_risk(action_name)
    assert res.risk == RiskLevel.high
    assert res.category == expected_cat

    # Declared risk can elevate low->medium or low->high, never downgrade high
    elevated = classify_action_risk("file_read", declared_risk=RiskLevel.medium)
    assert elevated.risk == RiskLevel.medium
    not_downgraded = classify_action_risk("deploy_site", declared_risk=RiskLevel.low)
    assert not_downgraded.risk == RiskLevel.high
