"""Unit tests for MCP secret reference resolution via EnvelopeVault."""

from __future__ import annotations

import pytest

from packages.connectors.errors import ConnectorError
from packages.connectors.mcp.secrets import McpSecretResolver, redact_env
from packages.connectors.vault import EnvelopeVault
from packages.contracts.errors import ErrorCode

pytestmark = pytest.mark.unit


def _make_resolver() -> McpSecretResolver:
    vault = EnvelopeVault(
        master_keys={"k1": b"super-secret-master-key-bytes-32"},
        active_key_id="k1",
    )
    return McpSecretResolver(vault)


def test_secret_resolver_stores_and_resolves_per_owner() -> None:
    resolver = _make_resolver()
    resolver.store_secret(owner_id="user-1", key="GITHUB_TOKEN", value="ghp_secret123")

    resolved = resolver.resolve_env(["GITHUB_TOKEN"], owner_id="user-1")
    assert resolved == {"GITHUB_TOKEN": "ghp_secret123"}
    assert "ghp_secret123" not in repr(resolver)
    assert redact_env(resolved) == {"GITHUB_TOKEN": "[REDACTED]"}

    with pytest.raises(ConnectorError) as exc_info:
        resolver.resolve_env(["GITHUB_TOKEN"], owner_id="user-2")
    assert exc_info.value.code == ErrorCode.CONNECTOR_AUTH_REQUIRED


def test_secret_resolver_rejects_invalid_key_names_and_deletes() -> None:
    resolver = _make_resolver()
    with pytest.raises(ConnectorError) as exc_info:
        resolver.store_secret(owner_id="u1", key="BAD=KEY", value="val")
    assert exc_info.value.code == ErrorCode.MCP_INVALID_CONFIG

    resolver.store_secret(owner_id="u1", key="API_KEY", value="secret")
    assert resolver.delete_secret(owner_id="u1", key="API_KEY") is True
    assert resolver.delete_secret(owner_id="u1", key="API_KEY") is False
