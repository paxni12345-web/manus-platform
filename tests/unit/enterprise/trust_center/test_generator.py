"""Unit tests for live-data Trust Center generator."""

from __future__ import annotations

from datetime import UTC, datetime

from packages.enterprise.trust_center import (
    LiveControlStatus,
    Subprocessor,
    SubprocessorRegistry,
    TrustCenterGenerator,
)


def test_trust_center_reflects_live_system_state_not_static_text() -> None:
    t0 = datetime(2026, 5, 1, 12, 0, tzinfo=UTC)
    registry = SubprocessorRegistry()
    registry.add_subprocessor(
        Subprocessor(
            subprocessor_id="sp-anthropic",
            name="Anthropic",
            purpose="LLM inference",
            region="us-east-1",
            added_at=t0,
        ),
        now=t0,
    )

    gen = TrustCenterGenerator(registry)
    snap_ok = gen.generate(
        org_id="org-1",
        residency_region="eu-west-1",
        byok_enabled=True,
        siem_enabled=True,
        controls=[
            LiveControlStatus(
                control_id="CC6.1",
                name="BYOK Health",
                status="passing",
                last_checked_at=t0,
            )
        ],
        policies={"zero_content_logging": True},
        now=t0,
    )
    assert snap_ok.overall_status == "operational"
    assert snap_ok.residency_region == "eu-west-1"
    assert len(snap_ok.subprocessors) == 1
    assert "Anthropic" in gen.render_markdown(snap_ok)

    snap_incident = gen.generate(
        org_id="org-1",
        residency_region="eu-west-1",
        byok_enabled=True,
        siem_enabled=False,
        controls=[
            LiveControlStatus(
                control_id="CC6.1",
                name="BYOK Health",
                status="failing",
                last_checked_at=t0,
            )
        ],
        policies={"zero_content_logging": False},
        now=t0,
    )
    assert snap_incident.overall_status == "incident"
    assert snap_incident.siem_enabled is False
    assert snap_incident.policies["zero_content_logging"] is False
