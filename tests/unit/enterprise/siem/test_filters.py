"""Unit tests for SIEM event filtering and default user-content stripping."""

from __future__ import annotations

from datetime import UTC, datetime

from packages.contracts.enterprise import SiemConfig
from packages.enterprise.siem import SiemEvent, SiemEventFilter, SiemFilterConfig


def test_strips_user_content_and_masks_pii_by_default() -> None:
    flt = SiemEventFilter()
    event = SiemEvent(
        event_id="evt-1",
        org_id="org-1",
        timestamp=datetime(2026, 5, 1, 10, 0, tzinfo=UTC),
        event_type="agent.run",
        actor_id="user-1",
        attributes={
            "prompt": "my secret prompt",
            "content": "sensitive output",
            "email": "alice@example.com",
            "api_key": "sk-live-123",
            "model": "gpt-4o",
        },
    )
    sanitized = flt.filter_event(event)
    assert "prompt" not in sanitized.attributes
    assert "content" not in sanitized.attributes
    assert sanitized.attributes["email"] == "[REDACTED]"
    assert sanitized.attributes["api_key"] == "[REDACTED]"
    assert sanitized.attributes["model"] == "gpt-4o"


def test_respects_siem_config_redact_fields_and_opt_in_content() -> None:
    cfg = SiemConfig(
        id="s1",
        org_id="org-1",
        siem_type="datadog",
        endpoint="https://http-intake.logs.datadoghq.com",
        secret_ref="vault://dd",
        redact_fields=["custom_field"],
    )
    flt = SiemEventFilter.from_siem_config(cfg)
    event = SiemEvent(
        event_id="evt-2",
        org_id="org-1",
        timestamp=datetime(2026, 5, 1, 10, 0, tzinfo=UTC),
        event_type="tool.call",
        attributes={"custom_field": "sensitive", "tool": "search"},
    )
    sanitized = flt.filter_event(event)
    assert sanitized.attributes["custom_field"] == "[REDACTED]"
    assert sanitized.attributes["tool"] == "search"

    opt_in = SiemEventFilter(SiemFilterConfig(include_user_content=True))
    with_prompt = opt_in.filter_event(
        event.model_copy(update={"attributes": {"prompt": "hello"}})
    )
    assert with_prompt.attributes["prompt"] == "hello"
