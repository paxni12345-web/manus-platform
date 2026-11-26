"""Unit tests for GUI recording consent and retention policy."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.contracts.gui import GuiRecordingPolicy
from packages.gui_agent.safety.recording_policy import RecordingPolicyManager


def test_no_artifacts_stored_when_recording_disabled() -> None:
    manager = RecordingPolicyManager()
    manager.set_policy("sess-no-consent", GuiRecordingPolicy(consent_granted=False))

    result = manager.register_artifact(
        "sess-no-consent", "s3://rec/frame-1.png", masked=True
    )
    assert result is None
    assert manager.list_artifacts("sess-no-consent") == ()


def test_consent_granted_enforces_masking_and_retention() -> None:
    manager = RecordingPolicyManager()
    manager.set_policy(
        "sess-ok",
        GuiRecordingPolicy(
            consent_granted=True, retention_days=3, mask_sensitive_regions=True
        ),
    )

    with pytest.raises(ValueError, match="Unmasked"):
        manager.register_artifact("sess-ok", "s3://rec/raw.png", masked=False)

    now = utc_now()
    manager.register_artifact(
        "sess-ok", "s3://rec/old.png", masked=True, created_at=now - timedelta(days=5)
    )
    manager.register_artifact(
        "sess-ok", "s3://rec/new.png", masked=True, created_at=now
    )

    pruned = manager.prune_expired("sess-ok", now=now)
    assert pruned == ("s3://rec/old.png",)
    assert manager.list_artifacts("sess-ok") == ("s3://rec/new.png",)
