"""Unit tests for `packages.platform.server_messages.catalog`."""

from __future__ import annotations

from packages.platform.server_messages.catalog import (
    ServerMessageCatalog,
    get_server_message,
)


def test_server_message_catalog_has_matching_th_and_en_keys() -> None:
    cat = ServerMessageCatalog()
    assert cat.keys("th") == cat.keys("en")
    assert "Gmail" in get_server_message(
        "connector_auth_required", locale="en", connector="Gmail"
    )
    assert "Gmail" in get_server_message(
        "connector_auth_required", locale="th", connector="Gmail"
    )
