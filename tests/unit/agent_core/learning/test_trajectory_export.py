"""Unit tests for packages/agent_core/learning/trajectory_export.py."""

from __future__ import annotations

import pytest

from packages.agent_core.learning.trajectory_export import (
    TrajectoryConsentError,
    export_trajectory,
)


def test_trajectory_export_requires_consent_and_scrubs_pii() -> None:
    steps = [
        {"thought": "Calling API with sk-1234567890abcdef1234 for user@example.com"}
    ]
    with pytest.raises(TrajectoryConsentError):
        export_trajectory("task-1", steps, consent=False)

    exported = export_trajectory("task-1", steps, consent=True)
    text = exported.steps[0]["thought"]
    assert "sk-1234567890" not in text
    assert "user@example.com" not in text
    assert "[REDACTED_KEY]" in text
    assert "[REDACTED_EMAIL]" in text
