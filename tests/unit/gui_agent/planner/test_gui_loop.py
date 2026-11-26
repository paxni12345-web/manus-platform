"""Unit tests for GuiLoop termination on done, budget exhausted, and stuck."""

from __future__ import annotations

from packages.contracts.gui import (
    GuiActionKind,
    GuiActionOutcome,
    GuiActionSpec,
    GuiEnvKind,
)
from packages.gui_agent.env.base import GuiA11yNode, GuiScreenshot, GuiSnapshot
from packages.gui_agent.planner.gui_loop import GuiLoop, LoopBudget, LoopStopReason
from packages.gui_agent.planner.step_planner import StepContext, StepPlanner


class _FakeEnv:
    def __init__(self, *, static_screen: bool = False) -> None:
        self.env_id = "env-1"
        self.env_kind = GuiEnvKind.linux_desktop
        self.is_running = True
        self._frame = 0
        self._static = static_screen

    async def start(self) -> None:
        self.is_running = True

    async def stop(self) -> None:
        self.is_running = False

    async def reset(self) -> None:
        self._frame = 0

    async def screenshot(self) -> GuiScreenshot:
        tag = "same" if self._static else f"frame-{self._frame}"
        return GuiScreenshot(
            image_bytes=tag.encode("utf-8"),
            width=1280,
            height=720,
            hash_digest=tag,
        )

    async def act(self, action: GuiActionSpec) -> GuiActionOutcome:
        if not self._static:
            self._frame += 1
        return GuiActionOutcome(ok=True)

    async def a11y_tree(self) -> tuple[GuiA11yNode, ...]:
        return ()

    async def snapshot(self, label: str = "") -> GuiSnapshot:
        return GuiSnapshot(env_id="env-1", env_kind=self.env_kind, label=label)

    async def restore(self, snapshot: GuiSnapshot) -> None:
        return None


class _ScriptedPort:
    def __init__(self, actions: list[GuiActionSpec]) -> None:
        self._actions = list(actions)

    async def decide_next(self, context: StepContext) -> GuiActionSpec:
        if self._actions:
            return self._actions.pop(0)
        return GuiActionSpec(kind=GuiActionKind.click, x=1, y=1)


async def test_gui_loop_stops_on_done_budget_and_stuck() -> None:
    done_planner = StepPlanner(
        _ScriptedPort(
            [
                GuiActionSpec(kind=GuiActionKind.click, x=10, y=20),
                GuiActionSpec(kind=GuiActionKind.done),
            ]
        )
    )
    res_done = await GuiLoop(env=_FakeEnv(), step_planner=done_planner).run(
        goal="finish", budget=LoopBudget(max_steps=5)
    )
    assert res_done.stop_reason == LoopStopReason.done
    assert res_done.steps_executed == 1

    budget_planner = StepPlanner(_ScriptedPort([]))
    res_budget = await GuiLoop(env=_FakeEnv(), step_planner=budget_planner).run(
        goal="keep going", budget=LoopBudget(max_steps=2)
    )
    assert res_budget.stop_reason == LoopStopReason.budget_exhausted
    assert res_budget.steps_executed == 2

    stuck_planner = StepPlanner(_ScriptedPort([]))
    res_stuck = await GuiLoop(
        env=_FakeEnv(static_screen=True), step_planner=stuck_planner
    ).run(goal="frozen", budget=LoopBudget(max_steps=10))
    assert res_stuck.stop_reason == LoopStopReason.stuck
    assert res_stuck.steps_executed == 3
