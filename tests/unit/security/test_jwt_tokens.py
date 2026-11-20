"""Unit and attack tests for `packages/security/jwt_tokens.py`.

Verifies HS256 issuance/verification, `kid` key rotation, rejection of `alg=none`
and forged signatures, clock-skew leeway, and token-type enforcement.
"""

from __future__ import annotations

import base64
import json

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.security.jwt_tokens import JwtTokenManager
from tests.conftest import FakeClock

pytestmark = [pytest.mark.unit, pytest.mark.security]


def _b64u(obj: dict[str, object]) -> str:
    raw = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def test_issue_verify_and_key_rotation(
    jwt_manager: JwtTokenManager, fake_clock: FakeClock
) -> None:
    """Tokens minted with rotated keys still verify while old `kid` remains active."""
    old_mgr = JwtTokenManager(
        keys={"k0": "previous-rotation-secret-32-bytes!!"}, active_kid="k0"
    )
    old_token = old_mgr.create_access_token(
        "usr_rotated", extra_claims={"role": "admin"}, now=fake_clock.now()
    )

    claims = jwt_manager.verify_token(
        old_token, expected_type="access", now=fake_clock.now() + 10
    )
    assert claims.sub == "usr_rotated"
    assert claims.kid == "k0"
    assert claims.extra["role"] == "admin"


def test_expired_and_clock_skew_leeway(
    jwt_manager: JwtTokenManager, fake_clock: FakeClock
) -> None:
    """Expired tokens fail outside leeway and return `AUTH_TOKEN_EXPIRED`."""
    token = jwt_manager.create_access_token(
        "usr_1", ttl_seconds=60, now=fake_clock.now()
    )
    exp_ts = fake_clock.now() + 60

    # Within default/explicit leeway (e.g. +10s past exp with leeway=15) passes
    assert (
        jwt_manager.verify_token(token, now=exp_ts + 10, leeway_seconds=15).sub
        == "usr_1"
    )

    with pytest.raises(AppError) as exc_info:
        jwt_manager.verify_token(token, now=exp_ts + 31, leeway_seconds=15)
    assert exc_info.value.code == ErrorCode.AUTH_TOKEN_EXPIRED


def test_alg_none_tampered_signature_unknown_kid_and_wrong_type_rejected(
    jwt_manager: JwtTokenManager, fake_clock: FakeClock
) -> None:
    """Forged `alg=none`, altered payload, unknown kid, and wrong token type fail."""
    alg_none = (
        f"{_b64u({'alg': 'none', 'typ': 'JWT'})}."
        f"{_b64u({'sub': 'admin', 'typ': 'access', 'exp': 9999999999})}."
    )
    rs256_fake = f"{_b64u({'alg': 'RS256', 'kid': 'k1'})}.{_b64u({'sub': 'admin'})}.sig"

    for bad_token in (alg_none, rs256_fake, "not.a.jwt.at.all", "onlytwo.parts"):
        with pytest.raises(AppError) as exc_info:
            jwt_manager.verify_token(bad_token, now=fake_clock.now())
        assert exc_info.value.code == ErrorCode.AUTH_UNAUTHORIZED

    valid = jwt_manager.create_access_token("usr_1", now=fake_clock.now())
    head, body, sig = valid.split(".")
    forged_body = _b64u(
        {
            "sub": "usr_admin",
            "typ": "access",
            "iat": fake_clock.now(),
            "exp": fake_clock.now() + 300,
            "jti": "x",
        }
    )
    with pytest.raises(AppError) as exc_info:
        jwt_manager.verify_token(f"{head}.{forged_body}.{sig}", now=fake_clock.now())
    assert exc_info.value.code == ErrorCode.AUTH_UNAUTHORIZED

    refresh = jwt_manager.create_refresh_token("usr_1", now=fake_clock.now())
    with pytest.raises(AppError) as exc_info:
        jwt_manager.verify_token(refresh, expected_type="access", now=fake_clock.now())
    assert exc_info.value.code == ErrorCode.AUTH_UNAUTHORIZED
