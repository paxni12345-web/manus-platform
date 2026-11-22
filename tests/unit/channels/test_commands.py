"""Unit tests for universal slash commands across channels."""

from __future__ import annotations

import pytest

from packages.channels.commands import (
    ChannelCommandKind,
    format_help_text,
    parse_command,
)


@pytest.mark.parametrize(
    ("raw", "expected_kind", "expected_arg"),
    [
        ("/new start fresh", ChannelCommandKind.new, "start fresh"),
        ("/status", ChannelCommandKind.status, ""),
        ("/cancel", ChannelCommandKind.cancel, ""),
        ("/help", ChannelCommandKind.help, ""),
        ("/link ABCD1234", ChannelCommandKind.link, "ABCD1234"),
        ("/unlink", ChannelCommandKind.unlink, ""),
        ("/lang en", ChannelCommandKind.lang, "en"),
        ("/status@my_bot", ChannelCommandKind.status, ""),
    ],
)
def test_commands_parse_uniformly(
    raw: str, expected_kind: ChannelCommandKind, expected_arg: str
) -> None:
    parsed = parse_command(raw)
    assert parsed is not None
    assert parsed.kind is expected_kind
    assert parsed.arg == expected_arg
    assert "/new" in format_help_text()
