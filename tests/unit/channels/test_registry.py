"""Unit tests for ChannelRegistry flag and org-policy enforcement."""

from __future__ import annotations

import pytest

from packages.channels.adapters import LineOaAdapter
from packages.channels.registry import ChannelRegistry
from packages.contracts.channels import ChannelConfig, ChannelKind
from packages.contracts.errors import AppError


def test_registry_rejects_disabled_channel() -> None:
    reg = ChannelRegistry()
    reg.register_adapter(LineOaAdapter())
    reg.set_org_config(
        ChannelConfig(
            channel=ChannelKind.line_oa,
            org_id="org_1",
            enabled=False,
            credentials_ref="vault://channels/line_oa/org_1",
        )
    )
    with pytest.raises(AppError):
        reg.get_adapter(ChannelKind.line_oa, org_id="org_1")

    reg.set_global_flag(ChannelKind.line_oa, False)
    with pytest.raises(AppError):
        reg.get_adapter(ChannelKind.line_oa)
