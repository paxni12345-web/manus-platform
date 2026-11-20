"""Unit tests for packages/llm/proxy_auth.py."""

from __future__ import annotations

import base64
import json

import pytest

from packages.config.settings import Settings
from packages.contracts.errors import ErrorCode
from packages.llm.proxy_auth import LLMProxyAuth, ProxyAuthError
from tests.conftest import FakeClock


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


@pytest.mark.unit
def test_proxy_auth_mint_and_verify_task_sandbox_token(fake_clock: FakeClock) -> None:
    """Mints short-lived HS256 token bound to task_id, sandbox_id, and models."""
    auth = LLMProxyAuth(
        "proxy-signing-secret-at-least-32-bytes!",
        default_ttl_seconds=120,
        leeway_seconds=0,
        clock_fn=fake_clock.now,
    )
    token = auth.issue_token(
        task_id="tsk_123",
        sandbox_id="sbx_999",
        user_id="usr_01",
        allowed_models=["claude-sonnet-4-6", "gemini-2.5-flash"],
    )

    claims = auth.verify_token(
        token,
        expected_task_id="tsk_123",
        expected_sandbox_id="sbx_999",
        model="claude-sonnet-4-6",
    )
    assert claims.task_id == "tsk_123"
    assert claims.sandbox_id == "sbx_999"
    assert claims.user_id == "usr_01"
    assert claims.exp == claims.iat + 120

    with pytest.raises(ProxyAuthError, match="task_id mismatch"):
        auth.verify_token(token, expected_task_id="tsk_other")

    with pytest.raises(ProxyAuthError, match="sandbox_id mismatch"):
        auth.verify_token(token, expected_sandbox_id="sbx_other")

    with pytest.raises(ProxyAuthError, match="not permitted"):
        auth.verify_token(token, model="claude-opus-4-6")


@pytest.mark.unit
def test_proxy_auth_rejects_expired_tampered_and_alg_none_tokens(
    fake_clock: FakeClock,
) -> None:
    """Rejects expired tokens, signature tampering, and alg=none downgrade attacks."""
    auth = LLMProxyAuth(
        "proxy-signing-secret-at-least-32-bytes!",
        default_ttl_seconds=60,
        leeway_seconds=2,
        clock_fn=fake_clock.now,
    )
    token = auth.issue_token(task_id="tsk_exp", ttl_seconds=60)

    # Craft alg=none token with valid-looking payload.
    alg_none_header = _b64url(json.dumps({"alg": "none", "typ": "JWT"}).encode("utf-8"))
    _, body_b64, sig_b64 = token.split(".")
    alg_none_token = f"{alg_none_header}.{body_b64}.{sig_b64}"
    with pytest.raises(ProxyAuthError, match="algorithm"):
        auth.verify_token(alg_none_token)

    # Tampered body fails signature check.
    bad_body = _b64url(b'{"task_id":"tsk_evil","typ":"llm_proxy","aud":"llm-proxy"}')
    head_b64 = token.split(".")[0]
    with pytest.raises(ProxyAuthError, match="signature"):
        auth.verify_token(f"{head_b64}.{bad_body}.{sig_b64}")

    # Expiry enforced once past ttl + leeway.
    fake_clock.advance(63)
    with pytest.raises(ProxyAuthError) as exc_info:
        auth.verify_token(token, expected_task_id="tsk_exp")
    assert exc_info.value.code == ErrorCode.AUTH_TOKEN_EXPIRED


@pytest.mark.unit
def test_proxy_auth_from_settings_and_bounds(test_settings: Settings) -> None:
    """from_settings reads sandbox token_secret and rejects missing secrets."""
    auth = LLMProxyAuth.from_settings(test_settings)
    tok = auth.issue_token(task_id="tsk_cfg")
    assert auth.verify_token(tok, expected_task_id="tsk_cfg").task_id == "tsk_cfg"

    with pytest.raises(ValueError, match="ttl_seconds"):
        auth.issue_token(task_id="tsk_cfg", ttl_seconds=999_999)

    no_secret_cfg = test_settings.model_copy(
        update={
            "sandbox": test_settings.sandbox.model_copy(update={"token_secret": None}),
            "auth": test_settings.auth.model_copy(update={"jwt_secret": None}),
        }
    )
    with pytest.raises(ProxyAuthError, match="not configured"):
        LLMProxyAuth.from_settings(no_secret_cfg)
