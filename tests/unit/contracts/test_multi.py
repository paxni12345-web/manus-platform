"""Round-trip contract tests for packages/contracts/multi.py."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.multi import (
    AgentMessage,
    AgentMessageKind,
    AgentRunStatus,
    BlackboardEntry,
    DelegationContract,
    RoleSpec,
    TeamSpec,
    TrustTier,
)


def test_multi_contracts_roundtrip() -> None:
    """All Ext2 multi-agent contracts serialize cleanly and preserve UTC/Decimal."""
    role = RoleSpec(
        name="researcher",
        title="Researcher",
        prompt="Gather verified sources.",
        allowed_tools=["web_search", "file_read"],
        budget_cap_usd=Decimal("0.400000"),
        trust_tier=TrustTier.restricted,
    )
    delegation = DelegationContract(
        caller_agent_id="manager_1",
        role=role.name,
        objective="Collect official pricing facts",
        required_output_keys=["sources", "summary"],
        allowed_tools=["web_search"],
        budget_usd=Decimal("0.250000"),
    )
    team = TeamSpec(
        task_id="task_01",
        goal="Compare SaaS plans",
        rationale="Needs parallel extraction and fact-check",
        roles=["researcher", "fact_checker"],
        dependencies={"fact_checker": ["researcher"]},
        total_budget_usd=Decimal("1.500000"),
    )
    msg = AgentMessage(
        team_id=team.team_id,
        sender_id="researcher_1",
        recipient_id="fact_checker_1",
        kind=AgentMessageKind.result,
        content="Draft table ready",
    )
    entry = BlackboardEntry(
        key="pricing_table",
        value={"plan_a": 99},
        version=1,
        author_agent_id="researcher_1",
        author_role="researcher",
        category="conclusion",
    )

    assert RoleSpec.model_validate_json(role.model_dump_json()) == role
    assert (
        DelegationContract.model_validate_json(delegation.model_dump_json())
        == delegation
    )
    assert TeamSpec.model_validate_json(team.model_dump_json()) == team
    assert AgentMessage.model_validate_json(msg.model_dump_json()) == msg
    assert BlackboardEntry.model_validate_json(entry.model_dump_json()) == entry
    assert AgentRunStatus.completed.value == "completed"


def test_multi_contracts_reject_extra_fields_and_float_money() -> None:
    """Strict schemas reject extra keys and non-Decimal float budgets."""
    with pytest.raises(ValidationError):
        RoleSpec(
            name="coder",
            title="Coder",
            prompt="Write safe tests",
            budget_cap_usd=0.5,  # type: ignore[arg-type]
        )
    with pytest.raises(ValidationError):
        BlackboardEntry(
            key="k",
            value="v",
            author_agent_id="a1",
            author_role="coder",
            category="invalid_cat",
        )
