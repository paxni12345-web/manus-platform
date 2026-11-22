"""Unit tests for channel privacy masking and PDPA erasure."""

from __future__ import annotations

from packages.channels.privacy import (
    ChannelPrivacyEraser,
    hash_external_id,
    mask_external_id,
)
from packages.contracts.channels import ChannelKind


def test_privacy_masks_hashes_and_erases_user_data() -> None:
    assert mask_external_id("U1234567890") == "U1***90"
    h = hash_external_id(ChannelKind.line_oa, "U1234567890")
    assert len(h) == 64
    assert "U1234567890" not in h

    eraser = ChannelPrivacyEraser(
        identities={(ChannelKind.line_oa, h): "usr_1"},
        sessions={(ChannelKind.line_oa, "U1234567890"): "usr_1:task_1"},
        logs=[{"user_id": "usr_1", "event_id": "e1"}],
    )
    counts = eraser.erase_user_data(user_id="usr_1")
    assert counts == {
        "identities_removed": 1,
        "sessions_removed": 1,
        "logs_removed": 1,
    }
    assert eraser.identities == {}
    assert eraser.sessions == {}
    assert eraser.logs == []
