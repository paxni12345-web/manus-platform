"""Unit tests for StepPlanner bounded context size."""

from __future__ import annotations

from packages.contracts.gui import GuiActionKind, GuiActionSpec
from packages.gui_agent.planner.step_planner import StepContext, StepPlanner


class _InspectingPort:
    def __init__(self) -> None:
        self.contexts: list[StepContext] = []

    async def decide_next(self, context: StepContext) -> GuiActionSpec:
        self.contexts.append(context)
        return GuiActionSpec(kind=GuiActionKind.click, x=5, y=5)


async def test_step_planner_context_does_not_grow_with_step_count() -> None:
    port = _InspectingPort()
    planner = StepPlanner(port=port, max_history=4, max_ocr_chars=128)

    for idx in range(25):
        action = await planner.plan_next_step(
            goal="Export report",
            subgoal="Click export",
            current_ocr="A" * 500,
            current_screenshot_ref=f"s3://frames/{idx}.png",
        )
        planner.record_outcome(idx, action, ok=True, summary=f"step {idx}")

    last_ctx = port.contexts[-1]
    assert len(last_ctx.history) == 4
    assert [item.step_index for item in last_ctx.history] == [20, 21, 22, 23]
    assert last_ctx.current_screenshot_ref == "s3://frames/24.png"
    assert len(last_ctx.current_ocr) == 128
