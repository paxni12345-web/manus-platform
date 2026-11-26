"""Unit tests for deterministic simulated web task runner."""

from __future__ import annotations

import random

from packages.mlops.evals_lab.runners.web_tasks import (
    SimulatedPage,
    SimulatedSite,
    WebTask,
    WebTaskKind,
    WebTaskRunner,
)


def _sample_task() -> WebTask:
    site = SimulatedSite(
        site_id="shop-sim",
        pages={
            "/index": SimulatedPage(path="/index", title="Home", links=("/search",)),
            "/search": SimulatedPage(path="/search", title="Search", fields=("q",)),
            "/done": SimulatedPage(path="/done", title="Done"),
        },
        expected_final_path="/done",
        expected_state={"q": "laptop"},
    )
    return WebTask(
        task_id="web-1",
        kind=WebTaskKind.search_filter,
        instruction="Search for laptop",
        site=site,
        max_steps=5,
    )


def _deterministic_agent(
    _task: WebTask,
    page: SimulatedPage,
    _state: dict[str, str],
    rng: random.Random,
) -> tuple[str, dict[str, str]]:
    noise = str(rng.randint(1, 1000))
    if page.path == "/index":
        return "/search", {"visit_id": noise}
    return "/done", {"q": "laptop"}


def test_web_task_runner_is_reproducible() -> None:
    task = _sample_task()
    runner_a = WebTaskRunner(seed=123)
    runner_b = WebTaskRunner(seed=123)

    res_a = runner_a.run_task(task, _deterministic_agent)
    res_b = runner_b.run_task(task, _deterministic_agent)

    assert res_a.passed is True
    assert res_a == res_b
    assert res_a.state_hash == res_b.state_hash
    assert res_a.steps_taken == 2


def test_web_task_runner_fails_when_max_steps_exceeded() -> None:
    task = _sample_task()
    runner = WebTaskRunner(seed=1)

    def stuck_agent(
        _t: WebTask, _p: SimulatedPage, _s: dict[str, str], _r: random.Random
    ) -> tuple[str, dict[str, str]]:
        return "/index", {}

    res = runner.run_task(task, stuck_agent)
    assert res.passed is False
    assert res.failure_reason is not None
