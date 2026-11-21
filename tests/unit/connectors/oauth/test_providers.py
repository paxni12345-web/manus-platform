"""Unit tests for `packages.connectors.oauth.providers`."""

from __future__ import annotations

import pytest

from packages.connectors.oauth.providers import get_oauth_provider


def test_oauth_providers_lookup_and_unknown_error() -> None:
    gmail = get_oauth_provider("gmail")
    assert gmail.supports_pkce is True
    assert "accounts.google.com" in gmail.authorize_url

    with pytest.raises(ValueError, match="Unknown OAuth provider"):
        get_oauth_provider("nonexistent")
