"""Unit tests for per-sandbox HMAC bearer tokens and strict binding rules (ADR-005).

Targets: packages/sandbox/tokens.py mint/verify, secret derivation, and error isolation.
Invariants: Binds tokens strictly to sandbox_id + task_id without leaking secrets.
"""

from __future__ import annotations

import pytest

from packages.config import clear_settings_cache
from packages.sandbox.tokens import (
    SandboxTokenError,
    SandboxTokenManager,
    derive_sandbox_secret,
    is_sandbox_token_valid,
    mint_sandbox_token,
    verify_sandbox_token,
)

pytestmark = [pytest.mark.unit, pytest.mark.security]

_TEST_SECRET = "unit-test-sandbox-signing-secret-material-xyz!"


def test_mint_and_verify_binds_sandbox_and_task_ids() -> None:
    """Minted tokens verify for exact (sandbox_id, task_id) and return parsed claims."""
    token = mint_sandbox_token(
        "sbx_alpha", "task_01", secret=_TEST_SECRET, ttl_s=120, now_s=1_700_000_000
    )
    assert _TEST_SECRET not in token

    claims = verify_sandbox_token(
        token,
        sandbox_id="sbx_alpha",
        task_id="task_01",
        secret=_TEST_SECRET,
        now_s=1_700_000_050,
    )
    assert claims.sandbox_id == "sbx_alpha"
    assert claims.task_id == "task_01"
    assert claims.issued_at == 1_700_000_000
    assert claims.expires_at == 1_700_000_120
    assert len(claims.jti) == 16
    assert is_sandbox_token_valid(
        token,
        sandbox_id="sbx_alpha",
        task_id="task_01",
        secret=_TEST_SECRET,
        now_s=1_700_000_050,
    )


def test_cross_sandbox_and_cross_task_tokens_rejected() -> None:
    """Tokens presented for a different sandbox_id or task_id must fail verification."""
    token = mint_sandbox_token(
        "sbx_one", "task_one", secret=_TEST_SECRET, now_s=1_700_000_000
    )
    with pytest.raises(SandboxTokenError, match="sandbox_id"):
        verify_sandbox_token(
            token,
            sandbox_id="sbx_two",
            task_id="task_one",
            secret=_TEST_SECRET,
            now_s=1_700_000_001,
        )
    with pytest.raises(SandboxTokenError, match="task_id"):
        verify_sandbox_token(
            token,
            sandbox_id="sbx_one",
            task_id="task_two",
            secret=_TEST_SECRET,
            now_s=1_700_000_001,
        )
    assert not is_sandbox_token_valid(
        token, sandbox_id="sbx_two", secret=_TEST_SECRET, now_s=1_700_000_001
    )


def test_tampered_and_expired_tokens_rejected() -> None:
    """Tampered payloads, wrong signatures, and expired tokens fail cleanly."""
    token = mint_sandbox_token(
        "sbx_t", "task_t", secret=_TEST_SECRET, ttl_s=60, now_s=1_000_000
    )
    prefix, body, sig = token.split(".")
    bad_sig = f"{prefix}.{body}.{'A' if sig[0] != 'A' else 'B'}{sig[1:]}"
    with pytest.raises(SandboxTokenError, match="signature"):
        verify_sandbox_token(
            bad_sig, sandbox_id="sbx_t", secret=_TEST_SECRET, now_s=1_000_010
        )

    with pytest.raises(SandboxTokenError, match="format"):
        verify_sandbox_token("invalid.token", sandbox_id="sbx_t", secret=_TEST_SECRET)

    # Clock skew tolerance (5s) passes at 1_000_065 and fails at 1_000_066.
    claims = verify_sandbox_token(
        token, sandbox_id="sbx_t", secret=_TEST_SECRET, now_s=1_000_065, clock_skew_s=5
    )
    assert claims.sandbox_id == "sbx_t"
    with pytest.raises(SandboxTokenError, match="expired"):
        verify_sandbox_token(
            token,
            sandbox_id="sbx_t",
            secret=_TEST_SECRET,
            now_s=1_000_066,
            clock_skew_s=5,
        )


def test_missing_or_empty_secret_rejected_without_leaking_material(
    monkeypatch: pytest.MonkeyPatch, deterministic_env: dict[str, str]
) -> None:
    """Blank explicit secret or unset config fails without exposing secret bytes."""
    _ = deterministic_env
    with pytest.raises(SandboxTokenError, match="must not be empty"):
        mint_sandbox_token("sbx_1", "task_1", secret="   ")

    monkeypatch.setenv("SANDBOX_TOKEN_SECRET", "")
    clear_settings_cache()
    try:
        with pytest.raises(SandboxTokenError, match="not configured"):
            mint_sandbox_token("sbx_1", "task_1")
    finally:
        clear_settings_cache()


def test_token_manager_masking_and_derived_secret_isolation() -> None:
    """SandboxTokenManager masks secrets in repr; derived secrets isolate pairs."""
    mgr = SandboxTokenManager(secret=_TEST_SECRET, default_ttl_s=300)
    assert _TEST_SECRET not in repr(mgr)
    tok = mgr.mint("sbx_mgr", "task_mgr", now_s=1_700_000_000)
    claims = mgr.verify(
        tok, sandbox_id="sbx_mgr", task_id="task_mgr", now_s=1_700_000_010
    )
    assert claims.expires_at == 1_700_000_300

    d1 = derive_sandbox_secret("sbx_1", "task_a", master_secret=_TEST_SECRET)
    d2 = derive_sandbox_secret("sbx_2", "task_a", master_secret=_TEST_SECRET)
    assert d1 != d2
    assert _TEST_SECRET not in d1
