"""Unit tests for `packages.platform.retention.legal_hold`."""

from __future__ import annotations

import pytest

from packages.platform.retention.legal_hold import LegalHoldError, LegalHoldRegistry


def test_legal_hold_blocks_deletion_until_released() -> None:
    reg = LegalHoldRegistry()
    reg.place_hold("usr-1", reason="litigation-123")
    assert reg.is_held("usr-1") is True
    with pytest.raises(LegalHoldError):
        reg.assert_not_held("usr-1")

    assert reg.release_hold("usr-1") is True
    reg.assert_not_held("usr-1")
