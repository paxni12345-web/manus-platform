"""Unit tests for `packages.sandbox.toolserver.auth`.

Callers: Pytest B09 unit test suite.
Constraints: Tests static/v1-HMAC tokens, expiration, and 401 FastAPI dependency.
"""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from packages.sandbox.tokens import derive_sandbox_auth_secret, mint_sandbox_token
from packages.sandbox.toolserver.app import create_toolserver_app
from packages.sandbox.toolserver.auth import (
    extract_bearer_token,
    sign_toolserver_token,
    verify_toolserver_token,
)
from packages.sandbox.toolserver.config import ToolServerConfig


def test_extract_bearer_and_hmac_token_lifecycle() -> None:
    assert extract_bearer_token(None) is None
    assert extract_bearer_token("") is None
    assert extract_bearer_token("   ") is None
    assert extract_bearer_token("Bearer   abc123  ") == "abc123"
    assert extract_bearer_token("raw-tok") == "raw-tok"

    secret = "super-secret-toolserver-key"
    assert verify_toolserver_token(secret, secret) is True
    assert verify_toolserver_token("wrong", secret) is False
    assert verify_toolserver_token("", secret) is False
    assert verify_toolserver_token(secret, "") is False

    signed = sign_toolserver_token(secret, "sbx-1", ttl_s=60, now_s=1_000)
    assert verify_toolserver_token(signed, secret, now_s=1_030) is True
    assert verify_toolserver_token(signed, secret, now_s=1_061) is False
    assert verify_toolserver_token(signed, "other-secret", now_s=1_030) is False


def test_host_minted_sbx1_token_verifies_with_derived_secret() -> None:
    master = "master-secret-32-bytes-long!!!!"
    derived = derive_sandbox_auth_secret("sbx-9", master_secret=master)
    token = mint_sandbox_token("sbx-9", "task_9", secret=derived, ttl_s=60, now_s=1_000)
    assert verify_toolserver_token(token, derived, sandbox_id="sbx-9", now_s=1_030)
    assert not verify_toolserver_token(
        token, derived, sandbox_id="sbx-other", now_s=1_030
    )
    assert not verify_toolserver_token(token, derived, now_s=1_100)
    assert not verify_toolserver_token(token, master, now_s=1_030)


def test_toolserver_auth_middleware_returns_401_without_valid_token(
    tmp_path: Path,
) -> None:
    cfg = ToolServerConfig(auth_token="secret-xyz", workspace_root=tmp_path)
    app = create_toolserver_app(cfg)
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    assert client.get("/metrics").status_code == 401
    assert client.get("/files/list").status_code == 401
    assert (
        client.get("/files/list", headers={"Authorization": "Bearer wrong"}).status_code
        == 401
    )

    signed = sign_toolserver_token("secret-xyz", "sbx-test", ttl_s=120)
    ok_static = client.get(
        "/files/list", headers={"Authorization": "Bearer secret-xyz"}
    )
    ok_signed = client.get("/files/list", headers={"Authorization": f"Bearer {signed}"})
    assert ok_static.status_code == 200
    assert ok_signed.status_code == 200
