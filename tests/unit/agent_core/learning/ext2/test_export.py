"""Unit tests for export verifying completeness and readability."""

from __future__ import annotations

import json

from packages.agent_core.learning.ext2.export import (
    export_learning_bundle,
    export_learning_json,
)
from packages.agent_core.learning.ext2.playbook_builder import PlaybookEntry
from packages.agent_core.learning.ext2.reflection_store import ReflectionLesson


def test_export_learning_bundle_is_complete_and_readable() -> None:
    pb = PlaybookEntry(
        owner_id="u1",
        title="Ops Playbook",
        guidelines=["Always attach runbook link"],
    )
    ls = ReflectionLesson(
        owner_id="u1",
        task_type="calendar",
        text="Confirm UTC+7 offset",
    )
    other = ReflectionLesson(
        owner_id="u2",
        task_type="calendar",
        text="Other user lesson",
    )

    bundle = export_learning_bundle(owner_id="u1", playbooks=[pb], lessons=[ls, other])
    assert len(bundle["playbooks"]) == 1
    assert len(bundle["lessons"]) == 1
    assert "Ops Playbook" in bundle["markdown"]
    assert "Confirm UTC+7 offset" in bundle["markdown"]
    assert "Other user lesson" not in bundle["markdown"]

    raw_json = export_learning_json(owner_id="u1", playbooks=[pb], lessons=[ls])
    parsed = json.loads(raw_json)
    assert parsed["owner_id"] == "u1"
