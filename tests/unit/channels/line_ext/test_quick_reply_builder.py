"""Unit tests for packages.channels.line_ext.quick_reply_builder."""

from __future__ import annotations

from packages.channels.line_ext.quick_reply_builder import (
    ApprovalTokenStore,
    build_approval_quick_reply,
)


def test_quick_reply_approval_token_single_use_and_user_bound() -> None:
    store = ApprovalTokenStore(ttl_seconds=300)
    qr = build_approval_quick_reply("U123", "apr-99", store)
    approve_data = qr["items"][0]["action"]["data"]
    _, approval_id, token = approve_data.split(":")
    assert approval_id == "apr-99"

    # Wrong user cannot consume
    assert store.consume(token, user_id="U999") is None
    # Right user consumes once
    rec = store.consume(token, user_id="U123")
    assert rec is not None and rec.approval_id == "apr-99"
    # Second use fails (single-use)
    assert store.consume(token, user_id="U123") is None
