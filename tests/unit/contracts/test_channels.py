"""Unit tests for packages/contracts/channels.py."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.channels import (
    ChannelConfig,
    ChannelKind,
    ExternalIdentity,
    GroupPolicyMode,
)
from packages.contracts.common import utc_now


def test_channel_config_supports_four_ext2_channels_and_vault_ref() -> None:
    for kind in (
        ChannelKind.web_widget,
        ChannelKind.line_oa,
        ChannelKind.telegram,
        ChannelKind.discord,
    ):
        cfg = ChannelConfig(
            channel=kind,
            org_id="org_01J0TEST0000000000000000",
            enabled=True,
            credentials_ref=f"vault://channels/{kind.value}/org_test",
            allowed_users=["usr_1", "usr_1", "usr_2"],
            group_policy=GroupPolicyMode.mention_only,
        )
        assert cfg.channel is kind
        assert cfg.allowed_users == ["usr_1", "usr_2"]


@pytest.mark.parametrize(
    "raw_secret",
    [
        "sk-live-secret123456",
        "ghp_abcdef1234567890",
        "Bearer my-raw-token",
        "xoxb-1234-5678-secret",
        "123456789:AAH_FakeTelegramBotTokenValueHere",
        "bad ref with spaces",
        "UppercaseSecretValue",
    ],
)
def test_channel_config_rejects_raw_secret_as_credentials_ref(raw_secret: str) -> None:
    with pytest.raises(ValidationError):
        ChannelConfig(
            channel=ChannelKind.discord,
            org_id="org_test",
            credentials_ref=raw_secret,
        )


def test_external_identity_round_trip() -> None:
    now = utc_now()
    identity = ExternalIdentity(
        channel=ChannelKind.line_oa,
        external_id="U1234567890abcdef",
        user_id="usr_01J0TEST0000000000000000",
        linked_at=now,
    )
    dumped = identity.model_dump(mode="json")
    restored = ExternalIdentity.model_validate(dumped)
    assert restored.channel is ChannelKind.line_oa
    assert restored.external_id == "U1234567890abcdef"
