"""Unit tests for packages.agent_core.multi.result_merger."""

from __future__ import annotations

from packages.agent_core.multi.result_merger import AgentOutput, ResultMerger


def test_conflicting_facts_are_recorded_and_not_silently_overwritten() -> None:
    """Conflicting agent values are surfaced in conflicts instead of overwritten."""
    merged = ResultMerger.merge(
        [
            AgentOutput(
                agent_id="ag_1",
                facts={"revenue": 100, "currency": "USD"},
                findings=["Q1 grew 10%", "Margins stable"],
            ),
            AgentOutput(
                agent_id="ag_2",
                facts={"revenue": 125, "currency": "USD"},
                findings=["Q1 grew 10%", "APAC expanded"],
            ),
        ]
    )
    assert merged.facts == {"currency": "USD"}
    assert merged.findings == ["Q1 grew 10%", "Margins stable", "APAC expanded"]
    assert len(merged.conflicts) == 1
    assert merged.conflicts[0].key == "fact:revenue"
    assert merged.conflicts[0].values_by_agent == {"ag_1": 100, "ag_2": 125}
