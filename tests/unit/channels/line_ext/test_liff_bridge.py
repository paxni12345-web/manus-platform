"""Unit tests for packages.channels.line_ext.liff_bridge."""

from __future__ import annotations

import time

import pytest

from packages.channels.line_ext.liff_bridge import (
    build_liff_url,
    sign_liff_test_token,
    verify_liff_id_token,
)


def test_liff_bridge_rejects_forged_token_and_accepts_valid() -> None:
    secret = "line-channel-secret-123"
    url = build_liff_url("12345-abc", "/tasks", params={"task": "t1"})
    assert url == "https://liff.line.me/12345-abc/tasks?task=t1"

    valid_tok = sign_liff_test_token(
        {
            "sub": "U123",
            "aud": "chan-1",
            "exp": int(time.time()) + 300,
            "name": "Somchai",
        },
        channel_secret=secret,
    )
    claims = verify_liff_id_token(valid_tok, channel_id="chan-1", channel_secret=secret)
    assert claims.sub == "U123"

    forged_tok = sign_liff_test_token(
        {"sub": "U123", "aud": "chan-1", "exp": int(time.time()) + 300},
        channel_secret="wrong-secret",
    )
    with pytest.raises(ValueError, match="signature"):
        verify_liff_id_token(forged_tok, channel_id="chan-1", channel_secret=secret)
