"""Synthetic task generator with runnable verifiers and zero real user data."""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SyntheticTask:
    task_id: str
    domain: str
    prompt: str
    expected_answer: str
    verifier: Callable[[str], bool]
    is_synthetic: bool = True


class TaskSynthesizer:
    """Generates deterministic synthetic tasks with attached executable verifiers."""

    def __init__(self, seed: int = 42) -> None:
        self._rng = random.Random(seed)  # noqa: S311

    def generate_arithmetic_tasks(self, count: int) -> list[SyntheticTask]:
        if count < 0:
            raise ValueError("count must be non-negative")
        tasks: list[SyntheticTask] = []
        for idx in range(count):
            a = self._rng.randint(10, 99)
            b = self._rng.randint(10, 99)
            ans = str(a + b)
            tasks.append(
                SyntheticTask(
                    task_id=f"synth-arith-{idx}",
                    domain="math",
                    prompt=f"Compute {a} + {b} and reply with the integer result.",
                    expected_answer=ans,
                    verifier=self._make_exact_verifier(ans),
                    is_synthetic=True,
                )
            )
        return tasks

    def generate_extraction_tasks(self, count: int) -> list[SyntheticTask]:
        if count < 0:
            raise ValueError("count must be non-negative")
        topics = ("inventory", "shipment", "invoice", "schedule")
        tasks: list[SyntheticTask] = []
        for idx in range(count):
            topic = topics[idx % len(topics)]
            code = f"SYN-{self._rng.randint(1000, 9999)}"
            tasks.append(
                SyntheticTask(
                    task_id=f"synth-extract-{idx}",
                    domain="extraction",
                    prompt=f"Extract {topic} ref code from: [REF:{code}].",
                    expected_answer=code,
                    verifier=self._make_contains_verifier(code),
                    is_synthetic=True,
                )
            )
        return tasks

    @staticmethod
    def _make_exact_verifier(expected: str) -> Callable[[str], bool]:
        def _verify(output: str) -> bool:
            return output.strip() == expected

        return _verify

    @staticmethod
    def _make_contains_verifier(token: str) -> Callable[[str], bool]:
        def _verify(output: str) -> bool:
            return token in output

        return _verify
