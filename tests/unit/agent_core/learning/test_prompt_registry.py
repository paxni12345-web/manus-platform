"""Unit tests for packages/agent_core/learning/prompt_registry.py."""

from __future__ import annotations

from packages.agent_core.learning.prompt_registry import PromptRegistry


def test_prompt_registry_versions_and_rollback() -> None:
    reg = PromptRegistry()
    v1 = reg.register("system", "v1 prompt", changelog="initial", eval_score=0.85)
    v2 = reg.register("system", "v2 prompt", changelog="tuned", eval_score=0.79)
    assert v1.version == 1
    assert v2.version == 2
    assert reg.get_active("system").template == "v2 prompt"

    rolled = reg.rollback("system", 1)
    assert rolled.version == 1
    assert reg.get_active("system").template == "v1 prompt"
