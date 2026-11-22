"""Unit tests for channel capability matrix."""

from __future__ import annotations

from packages.channels.capabilities import CHANNEL_CAPABILITIES, get_capabilities
from packages.contracts.channels import ChannelKind


def test_capabilities_cover_all_four_channels() -> None:
    for kind in ChannelKind:
        caps = get_capabilities(kind)
        assert caps.channel is kind
        assert caps.max_text_length > 0
        assert caps.max_file_bytes > 0
    assert set(CHANNEL_CAPABILITIES.keys()) == set(ChannelKind)
