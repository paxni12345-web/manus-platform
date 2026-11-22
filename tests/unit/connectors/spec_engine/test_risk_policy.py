"""Unit tests for spec_engine.risk_policy validation rules."""

from __future__ import annotations

import pytest

from packages.connectors.spec_engine.risk_policy import (
    RiskPolicyError,
    classify_tool_risk,
)
from packages.contracts.tool import RiskLevel


def test_default_risk_classification() -> None:
    assert classify_tool_risk("GET", name="list_items") == RiskLevel.low
    assert (
        classify_tool_risk("GET", name="list_items", explicit_risk="medium")
        == RiskLevel.medium
    )
    assert classify_tool_risk("POST", name="create_item") == RiskLevel.medium
    assert (
        classify_tool_risk("DELETE", name="delete_item", requires_approval=True)
        == RiskLevel.high
    )


def test_rejects_delete_declared_as_low() -> None:
    with pytest.raises(RiskPolicyError):
        classify_tool_risk(
            "DELETE",
            name="delete_user",
            explicit_risk="low",
            requires_approval=True,
        )


def test_rejects_delete_or_send_without_requires_approval() -> None:
    with pytest.raises(RiskPolicyError):
        classify_tool_risk("DELETE", name="delete_user")
    with pytest.raises(RiskPolicyError):
        classify_tool_risk("POST", name="send_payment", explicit_risk="high")


def test_rejects_write_declared_as_low() -> None:
    with pytest.raises(RiskPolicyError):
        classify_tool_risk("POST", name="create_record", explicit_risk="low")
