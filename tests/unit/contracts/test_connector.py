"""Unit tests for connector contracts, scope sets, and status transitions.

Target: packages/contracts/connector.py.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
    ConnectorStatus,
    ConnectorToolRef,
    OAuthStartRequest,
    OAuthStartResult,
    can_transition_connector_status,
    validate_connector_transition,
)
from packages.contracts.errors import AppError, ErrorCode


def test_connector_scopes_deduplicated_as_frozenset() -> None:
    """Scopes on ConnectorSpec, ConnectorAccount, and OAuthStartRequest deduplicate."""
    spec = ConnectorSpec.model_validate(
        {
            "id": "gmail",
            "name": "Gmail",
            "auth_type": ConnectorAuthType.oauth2,
            "scopes": ["gmail.readonly", " gmail.send ", "gmail.readonly"],
            "tools": [
                {
                    "name": "gmail_search",
                    "description": "Search mail",
                    "risk": "low",
                    "required_scopes": ["gmail.readonly", "gmail.readonly"],
                }
            ],
        }
    )
    assert spec.scopes == frozenset({"gmail.readonly", "gmail.send"})
    assert spec.tools[0].required_scopes == frozenset({"gmail.readonly"})
    ref = ConnectorToolRef(
        name="gmail_send",
        required_scopes=frozenset({"gmail.send"}),
    )
    assert ref.required_scopes == frozenset({"gmail.send"})

    req = OAuthStartRequest(
        connector_id="gmail",
        scopes=frozenset({"gmail.readonly"}),
    )
    assert req.scopes == frozenset({"gmail.readonly"})
    res = OAuthStartResult(
        authorize_url="https://accounts.google.com/o/oauth2/auth", state="st1"
    )
    assert res.state == "st1"


def test_connector_status_transitions() -> None:
    """Valid transitions succeed; invalid ones raise AppError(INVALID_TRANSITION)."""
    account = ConnectorAccount(
        id=new_ulid(),
        owner_id=new_ulid(),
        connector_id="slack",
        status=ConnectorStatus.active,
        scopes_granted=frozenset({"channels:read"}),
        created_at=utc_now(),
    )
    assert account.can_transition_to(ConnectorStatus.expired) is True
    assert (
        validate_connector_transition(ConnectorStatus.active, ConnectorStatus.revoked)
        == ConnectorStatus.revoked
    )

    assert (
        can_transition_connector_status(
            ConnectorStatus.revoked, ConnectorStatus.expired
        )
        is False
    )
    with pytest.raises(AppError) as exc_info:
        validate_connector_transition(ConnectorStatus.revoked, ConnectorStatus.error)
    assert exc_info.value.code == ErrorCode.INVALID_TRANSITION

    with pytest.raises(ValidationError):
        ConnectorAccount(
            id="bad-ulid",
            owner_id=new_ulid(),
            connector_id="slack",
        )
