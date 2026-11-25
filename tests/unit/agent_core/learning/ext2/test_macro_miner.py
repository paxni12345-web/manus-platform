"""Unit tests for macro_miner verifying minimum repetition threshold."""

from __future__ import annotations

from packages.agent_core.learning.ext2.macro_miner import mine_macros
from packages.agent_core.learning.ext2.trace_abstractor import abstract_trace


def test_macro_miner_only_proposes_when_repeated_n_times() -> None:
    def _make_trace(task_id: str, actions: list[str]) -> object:
        return abstract_trace(
            {
                "task_id": task_id,
                "goal": "browser workflow",
                "steps": [
                    {"tool": "browser", "action": act, "outcome": "ok"}
                    for act in actions
                ],
            }
        )

    traces = [
        _make_trace("t1", ["open_portal", "fill_filter", "export_csv"]),
        _make_trace("t2", ["open_portal", "fill_filter", "export_csv"]),
        _make_trace("t3", ["open_portal", "fill_filter", "export_csv"]),
        _make_trace("t4", ["open_other", "click_help", "close_tab"]),
    ]

    # Below threshold N=4 -> nothing proposed
    assert mine_macros(traces, min_occurrences=4, window_size=3) == []  # type: ignore[arg-type]

    # At threshold N=3 -> repeated workflow proposed, one-off ignored
    macros = mine_macros(traces, min_occurrences=3, window_size=3)  # type: ignore[arg-type]
    assert len(macros) == 1
    assert macros[0].occurrences == 3
    assert macros[0].source_runs == ["t1", "t2", "t3"]
