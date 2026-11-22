"""Unit tests for packages/agent_core/modes_ext.py."""

from __future__ import annotations

from packages.agent_core.modes_ext import (
    EXTENDED_MODE_TABLE,
    ExtendedMode,
    get_extended_mode_spec,
)


def test_extended_modes_map_to_toolsets_and_budgets() -> None:
    for mode in (
        ExtendedMode.research,
        ExtendedMode.code,
        ExtendedMode.data,
        ExtendedMode.browse,
        ExtendedMode.wide_research,
    ):
        spec = get_extended_mode_spec(mode)
        assert mode in EXTENDED_MODE_TABLE
        assert "finish" in spec.toolset
        assert spec.max_steps > 0
    assert get_extended_mode_spec("wide_research").max_concurrency == 5
