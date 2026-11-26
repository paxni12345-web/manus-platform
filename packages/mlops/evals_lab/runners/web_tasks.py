"""Deterministic simulated web task runner (forms, search, multi-page flows)."""

from __future__ import annotations

import hashlib
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum


class WebTaskKind(StrEnum):
    form_submit = "form_submit"
    search_filter = "search_filter"
    multi_page = "multi_page"


@dataclass(frozen=True, slots=True)
class SimulatedPage:
    path: str
    title: str
    fields: tuple[str, ...] = ()
    links: tuple[str, ...] = ()
    content: str = ""


@dataclass(frozen=True, slots=True)
class SimulatedSite:
    site_id: str
    pages: dict[str, SimulatedPage]
    expected_final_path: str
    expected_state: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class WebTask:
    task_id: str
    kind: WebTaskKind
    instruction: str
    site: SimulatedSite
    max_steps: int = 10


@dataclass(frozen=True, slots=True)
class WebRunResult:
    task_id: str
    seed: int
    passed: bool
    steps_taken: int
    final_path: str
    state_hash: str
    failure_reason: str | None = None


WebAgentFn = Callable[
    [WebTask, SimulatedPage, dict[str, str], random.Random], tuple[str, dict[str, str]]
]


class WebTaskRunner:
    """Runs simulated web tasks deterministically under a fixed seed."""

    def __init__(self, seed: int = 42) -> None:
        self.seed = seed

    def run_task(self, task: WebTask, agent_fn: WebAgentFn) -> WebRunResult:
        rng = random.Random(self._derive_seed(task.task_id))  # noqa: S311
        current_path = (
            "/index" if "/index" in task.site.pages else next(iter(task.site.pages))
        )
        state: dict[str, str] = {}
        steps = 0

        for _ in range(task.max_steps):
            steps += 1
            page = task.site.pages.get(current_path)
            if page is None:
                return WebRunResult(
                    task_id=task.task_id,
                    seed=self.seed,
                    passed=False,
                    steps_taken=steps,
                    final_path=current_path,
                    state_hash=self._hash_state(current_path, state),
                    failure_reason=f"Unknown page path: {current_path}",
                )
            next_path, updates = agent_fn(task, page, dict(state), rng)
            state.update(updates)
            current_path = next_path
            if current_path == task.site.expected_final_path and self._matches_expected(
                state, task.site.expected_state
            ):
                return WebRunResult(
                    task_id=task.task_id,
                    seed=self.seed,
                    passed=True,
                    steps_taken=steps,
                    final_path=current_path,
                    state_hash=self._hash_state(current_path, state),
                )

        return WebRunResult(
            task_id=task.task_id,
            seed=self.seed,
            passed=False,
            steps_taken=steps,
            final_path=current_path,
            state_hash=self._hash_state(current_path, state),
            failure_reason="Max steps reached before reaching expected state.",
        )

    def run_suite(
        self, tasks: list[WebTask], agent_fn: WebAgentFn
    ) -> list[WebRunResult]:
        return [self.run_task(task, agent_fn) for task in tasks]

    def _derive_seed(self, task_id: str) -> int:
        digest = hashlib.sha256(f"{self.seed}:{task_id}".encode()).digest()
        return int.from_bytes(digest[:8], "big")

    @staticmethod
    def _matches_expected(state: dict[str, str], expected: dict[str, str]) -> bool:
        return all(state.get(k) == v for k, v in expected.items())

    @staticmethod
    def _hash_state(final_path: str, state: dict[str, str]) -> str:
        items = "|".join(f"{k}={state[k]}" for k in sorted(state))
        return hashlib.sha256(f"{final_path}|{items}".encode()).hexdigest()[:16]
