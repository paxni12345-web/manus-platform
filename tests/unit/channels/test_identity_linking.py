"""Unit tests for IdentityLinker one-time codes."""

from __future__ import annotations

import pytest

from packages.channels.identity_linking import IdentityLinker
from packages.contracts.channels import ChannelKind
from packages.contracts.errors import AppError


def test_identity_linking_single_use_and_expiry() -> None:
    linker = IdentityLinker(ttl_seconds=60)
    pending = linker.issue_code(
        user_id="usr_1", channel=ChannelKind.telegram, now_ts=100.0
    )

    ident = linker.redeem_code(
        code=pending.code,
        channel=ChannelKind.telegram,
        external_user="tg_99",
        now_ts=120.0,
    )
    assert ident.user_id == "usr_1"
    assert linker.resolve_user(ChannelKind.telegram, "tg_99") == "usr_1"

    # Cannot reuse code
    with pytest.raises(AppError):
        linker.redeem_code(
            code=pending.code,
            channel=ChannelKind.telegram,
            external_user="tg_100",
            now_ts=125.0,
        )

    # Expired code rejected
    expired = linker.issue_code(
        user_id="usr_2", channel=ChannelKind.discord, now_ts=100.0
    )
    with pytest.raises(AppError):
        linker.redeem_code(
            code=expired.code,
            channel=ChannelKind.discord,
            external_user="dc_1",
            now_ts=200.0,
        )
