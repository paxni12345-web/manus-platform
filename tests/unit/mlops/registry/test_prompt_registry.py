"""Unit tests for versioned prompt registry and rollback."""

from __future__ import annotations

from packages.contracts.mlops import PromptVersion
from packages.mlops.registry.prompt_registry import PromptRegistry


def test_prompt_registry_can_rollback_to_previous_version() -> None:
    registry = PromptRegistry()
    v1 = PromptVersion(
        name="system_agent",
        version="1.0.0",
        body_ref="s3://prompts/sys_v1.txt",
        eval_ref="eval-1",
        owner="mlops",
    )
    v2 = PromptVersion(
        name="system_agent",
        version="2.0.0",
        body_ref="s3://prompts/sys_v2.txt",
        eval_ref="eval-2",
        owner="mlops",
    )

    registry.register(v1, activate=True)
    registry.register(v2, activate=True)
    assert registry.get_active("system_agent").version == "2.0.0"

    rolled = registry.rollback("system_agent")
    assert rolled.version == "1.0.0"
    assert rolled.status == "active"
    assert registry.get_active("system_agent").version == "1.0.0"
