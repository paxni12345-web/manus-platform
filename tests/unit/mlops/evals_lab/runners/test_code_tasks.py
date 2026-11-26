"""Unit tests for code task runner ensuring hidden tests never leak."""

from __future__ import annotations

from dataclasses import asdict

from packages.mlops.evals_lab.runners.code_tasks import (
    AgentCodePayload,
    CodeTask,
    CodeTaskRunner,
)


def test_hidden_tests_never_leak_in_agent_payload() -> None:
    task = CodeTask(
        task_id="code-1",
        prompt="Implement add(a, b)",
        starter_files={
            "solution.py": "def add(a: int, b: int) -> int:\n    return 0\n"
        },
        public_tests=("assert add(1, 2) == 3",),
        hidden_tests=("assert add(-5, 5) == 0", "assert add(100, 200) == 300"),
    )

    observed_payloads: list[AgentCodePayload] = []

    def agent(payload: AgentCodePayload) -> dict[str, str]:
        observed_payloads.append(payload)
        return {"solution.py": "def add(a: int, b: int) -> int:\n    return a + b\n"}

    runner = CodeTaskRunner()
    result = runner.run_task(task, agent)

    assert result.passed is True
    assert result.public_passed == 1
    assert result.hidden_passed == 2
    assert len(observed_payloads) == 1
    payload_dict = asdict(observed_payloads[0])
    assert "hidden_tests" not in payload_dict
    assert "-5" not in str(payload_dict)
    assert "200" not in str(payload_dict)
