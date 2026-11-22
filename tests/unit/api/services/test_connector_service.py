"""Unit tests for apps/api/services/connector_service.py."""

from __future__ import annotations

import pytest

from apps.api.services.connector_service import ConnectorService
from packages.contracts.errors import AppError, ErrorCode


def test_connector_service_connect_list_revoke_and_policy_deny() -> None:
    """Enforces OrgPolicy allow/deny and manages user-scoped connector accounts."""
    svc = ConnectorService()
    rec = svc.connect_account(
        user_id="u1",
        connector_id="gmail",
        scopes=["gmail.readonly"],
        org_policy={"allowed_connectors": ["gmail", "slack"]},
    )
    assert rec["status"] == "active"
    assert len(svc.list_accounts("u1")) == 1
    assert svc.list_accounts("u2") == []

    with pytest.raises(AppError) as exc_info:
        svc.connect_account(
            user_id="u1",
            connector_id="notion",
            scopes=["read"],
            org_policy={"denied_connectors": ["notion"]},
        )
    assert exc_info.value.code == ErrorCode.TOOL_POLICY_DENIED

    assert svc.revoke_account(user_id="u2", account_id=rec["account_id"]) is False
    assert svc.revoke_account(user_id="u1", account_id=rec["account_id"]) is True
    assert svc.list_accounts("u1") == []
