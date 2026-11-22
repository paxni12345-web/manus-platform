"""Unit tests for vault-backed auth_strategies and secret leak prevention."""

from __future__ import annotations

import logging

from packages.connectors.spec_engine.auth_strategies import (
    VaultAuthStore,
    build_oauth_authorize_url,
    generate_pkce_pair,
)
from packages.connectors.spec_engine.schema import SpecAuthConfig
from packages.connectors.vault import EnvelopeVault


def test_secrets_never_leak_in_repr_or_logs(caplog: object) -> None:
    secret_key = "sk_live_super_secret_value_999"
    vault = EnvelopeVault(
        master_keys={"k1": b"master-key-for-auth-tests-32byte"},
        active_key_id="k1",
    )
    store = VaultAuthStore(vault)
    envelope = store.store_secret("acc-1", {"api_key": secret_key})

    assert secret_key not in repr(vault)
    assert secret_key not in repr(envelope)
    assert secret_key not in repr(store)

    logger = logging.getLogger("test_auth")
    logger.info("Using store=%r envelope=%r", store, envelope)
    if hasattr(caplog, "text"):
        assert secret_key not in caplog.text


def test_api_key_header_and_query_and_pkce() -> None:
    vault = EnvelopeVault(
        master_keys={"k1": b"master-key-for-auth-tests-32byte"},
        active_key_id="k1",
    )
    store = VaultAuthStore(vault)
    store.store_secret("acc-1", {"api_key": "my-key-123"})

    hdr_auth = SpecAuthConfig(
        type="api_key", placement="header", header_name="X-API-Key", prefix=""
    )
    headers, params = store.apply_auth(
        connector_id="c1", account_id="acc-1", auth=hdr_auth, headers={}, params={}
    )
    assert headers["X-API-Key"] == "my-key-123"
    assert params == {}

    qry_auth = SpecAuthConfig(type="api_key", placement="query", query_param="key")
    headers2, params2 = store.apply_auth(
        connector_id="c1", account_id="acc-1", auth=qry_auth, headers={}, params={}
    )
    assert headers2 == {}
    assert params2["key"] == "my-key-123"

    pkce = generate_pkce_pair()
    assert "REDACTED" in repr(pkce)
    oauth_cfg = SpecAuthConfig(
        type="oauth2",
        authorize_url="https://auth.example.com/authorize",
        pkce=True,
        scopes=["read"],
    )
    url = build_oauth_authorize_url(
        oauth_cfg,
        client_id="cid",
        redirect_uri="https://app.example.com/cb",
        state="st1",
        pkce=pkce,
    )
    assert "code_challenge=" in url
    assert "code_challenge_method=S256" in url
