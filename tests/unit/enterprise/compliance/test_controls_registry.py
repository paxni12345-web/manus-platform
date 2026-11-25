"""Unit tests for ControlsRegistry discovery and collector mapping."""

from __future__ import annotations

from packages.enterprise.compliance.controls_registry import ControlsRegistry


def test_every_control_has_collector_or_is_manual_process() -> None:
    registry = ControlsRegistry.discover()
    controls = registry.list_controls()
    assert len(controls) == 25

    for entry in controls:
        if entry.control.automated:
            assert entry.collector is not None
        else:
            assert entry.control.collector_ref == "manual_process"

    soc2 = registry.list_controls(framework="SOC2")
    iso = registry.list_controls(framework="ISO27001")
    assert len(soc2) == 25
    assert len(iso) == 25
