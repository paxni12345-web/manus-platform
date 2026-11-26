"""Unit tests for synthetic task generator ensuring runnable verifiers."""

from __future__ import annotations

from packages.mlops.synth.task_synthesizer import TaskSynthesizer


def test_every_generated_task_has_runnable_verifier() -> None:
    synth = TaskSynthesizer(seed=99)
    tasks = synth.generate_arithmetic_tasks(3) + synth.generate_extraction_tasks(3)

    assert len(tasks) == 6
    for task in tasks:
        assert task.is_synthetic is True
        assert callable(task.verifier)
        assert task.verifier(task.expected_answer) is True
        assert task.verifier("WRONG_ANSWER_XYZ") is False
