"""Unit tests for packages.agent_core.multi.delegation_contract."""

from __future__ import annotations

from decimal import Decimal

from packages.agent_core.multi.delegation_contract import DelegationContractValidator
from packages.contracts.multi import DelegationContract


def test_invalid_schema_output_is_flagged_for_revision() -> None:
    """Outputs missing required keys or wrong types are sent back for revision."""
    contract = DelegationContract(
        caller_agent_id="ag_mgr",
        role="researcher",
        objective="Summarize market size",
        required_output_keys=["summary", "sources"],
        budget_usd=Decimal("0.50"),
        timeout_seconds=60,
    )
    bad = DelegationContractValidator.validate_output(
        contract=contract,
        output={"summary": "Market is growing", "sources": "not-a-list"},
        expected_types={"summary": str, "sources": list},
    )
    assert bad.valid is False
    assert bad.needs_revision is True
    assert any("sources" in err for err in bad.errors)

    missing = DelegationContractValidator.validate_output(
        contract=contract,
        output={"summary": "Only summary"},
    )
    assert missing.valid is False
    assert missing.needs_revision is True
    assert missing.missing_keys == ["sources"]

    ok = DelegationContractValidator.validate_output(
        contract=contract,
        output={"summary": "Market is growing", "sources": ["https://example.com"]},
        expected_types={"summary": str, "sources": list},
    )
    assert ok.valid is True
    assert ok.needs_revision is False
