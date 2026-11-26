"""Long-horizon evaluation suite (30-100 steps) testing compaction and resume."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class LongHorizonTask:
    task_id: str
    total_steps: int
    checkpoint_step: int
    required_memory_keys: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not 30 <= self.total_steps <= 100:
            raise ValueError(
                f"LongHorizonTask requires 30..100 steps, got {self.total_steps}"
            )
        if not 1 <= self.checkpoint_step < self.total_steps:
            raise ValueError("checkpoint_step must be within [1, total_steps)")


@dataclass(frozen=True, slots=True)
class HorizonState:
    step: int
    facts: dict[str, str] = field(default_factory=dict)
    compacted_summary: str = ""


@dataclass(frozen=True, slots=True)
class HorizonRunResult:
    task_id: str
    total_steps: int
    completed_steps: int
    compaction_triggered: bool
    resumed_cleanly: bool
    retained_memory_keys: tuple[str, ...]
    passed: bool


StepFn = Callable[[int, HorizonState], HorizonState]
CompactFn = Callable[[HorizonState], HorizonState]


class LongHorizonSuite:
    """Runs 30-100 step tasks with simulated compaction and checkpoint resume."""

    def run_task(
        self,
        task: LongHorizonTask,
        step_fn: StepFn,
        compact_fn: CompactFn,
    ) -> HorizonRunResult:
        state = HorizonState(step=0)
        compacted = False
        resumed_cleanly = False

        for step in range(1, task.total_steps + 1):
            state = step_fn(step, state)
            if step == task.checkpoint_step:
                state = compact_fn(state)
                compacted = bool(state.compacted_summary)
                # Simulate resume from persisted compacted state
                resumed_state = HorizonState(
                    step=state.step,
                    facts=dict(state.facts),
                    compacted_summary=state.compacted_summary,
                )
                resumed_cleanly = resumed_state.step == step
                state = resumed_state

        retained = tuple(k for k in task.required_memory_keys if k in state.facts)
        all_retained = len(retained) == len(task.required_memory_keys)
        passed = (
            state.step == task.total_steps
            and compacted
            and resumed_cleanly
            and all_retained
        )
        return HorizonRunResult(
            task_id=task.task_id,
            total_steps=task.total_steps,
            completed_steps=state.step,
            compaction_triggered=compacted,
            resumed_cleanly=resumed_cleanly,
            retained_memory_keys=retained,
            passed=passed,
        )
