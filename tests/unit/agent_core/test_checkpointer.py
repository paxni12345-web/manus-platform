"""Unit tests for packages/agent_core/checkpointer.py.

Covers: Mid-task snapshot persistence and restore_state across restarts, UoW
delegation, checkpoint pruning, and v0->v1 schema migration on load.
"""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from typing import Any, Self

from packages.agent_core.checkpointer import (
    Checkpointer,
    CheckpointRepoPort,
    CheckpointUowPort,
    InMemoryCheckpointRepo,
)
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.checkpoint import (
    CURRENT_STATE_VERSION,
    PendingAsk,
    SubagentStateRef,
)
from packages.contracts.common import new_task_id, new_user_id, utc_now
from packages.contracts.llm import LLMMessage, LLMRole, TextBlock
from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.contracts.task import Task, TaskBudget, TaskMode, TaskStatus


class _FakeCheckpointUow:
    def __init__(self, repo: CheckpointRepoPort) -> None:
        self._repo = repo
        self.entered = 0

    async def __aenter__(self) -> Self:
        self.entered += 1
        return self

    async def __aexit__(self, *_exc: object) -> None:
        return None

    @property
    def checkpoints(self) -> CheckpointRepoPort:
        return self._repo


def _sample_task(mode: TaskMode = TaskMode.deep) -> Task:
    return Task(
        id=new_task_id(),
        user_id=new_user_id(),
        title="Checkpoint task",
        prompt="Analyze data and produce summary",
        mode=mode,
        status=TaskStatus.running,
        budget=TaskBudget(max_usd=Decimal("3.00"), max_steps=60, max_seconds=1200),
        created_at=utc_now(),
    )


async def test_kill_mid_task_and_restore_state() -> None:
    """Saving mid-task and recreating Checkpointer restores exact runtime state."""
    task = _sample_task()
    repo = InMemoryCheckpointRepo()
    assert isinstance(repo, CheckpointRepoPort)

    state = AgentRuntimeState(
        task_id=task.id,
        task=task,
        mode=task.mode,
        status=TaskStatus.waiting_user,
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="step 1")])],
        plan=Plan(items=[TodoItem(id="1", text="Parse CSV", status=TodoStatus.done)]),
        step_seq=3,
        spent_usd=Decimal("0.45"),
        elapsed_seconds=19,
        pending_ask=PendingAsk(question="Continue?", options=["yes", "no"]),
        subagents=[
            SubagentStateRef(subagent_id="sub-1", role="analyst", status="done")
        ],
        notes_summary="Parsed 120 rows",
        artifacts=["out/table.csv"],
    )

    writer = Checkpointer(repo=repo)
    saved = await writer.save(state)
    assert saved.state_version == CURRENT_STATE_VERSION
    assert saved.step_seq == 3

    # Simulate worker crash & restart with a fresh Checkpointer reading same store
    reader = Checkpointer(repo=repo)
    restored = await reader.restore_state(task.id, task=task)
    assert restored is not None
    assert restored.to_snapshot() == state.to_snapshot()
    assert restored.status == TaskStatus.waiting_user
    assert restored.pending_ask is not None
    assert restored.pending_ask.question == "Continue?"
    assert restored.spent_usd == Decimal("0.45")
    assert restored.artifacts == ["out/table.csv"]
    assert restored.budget.max_usd == Decimal("3.00")
    assert await reader.restore_state(new_task_id()) is None


async def test_uow_persistence_and_pruning_by_seq() -> None:
    """Checkpointer delegates to CheckpointUowPort and prunes older snapshots."""
    task = _sample_task(TaskMode.fast)
    repo = InMemoryCheckpointRepo()
    uow = _FakeCheckpointUow(repo)
    assert isinstance(uow, CheckpointUowPort)

    def factory() -> CheckpointUowPort:
        return uow

    cp = Checkpointer(uow_factory=factory, default_keep_last=2)
    base = AgentRuntimeState.from_task(task)
    for seq in (1, 2, 3, 4):
        await cp.save(base, step_seq=seq)

    assert uow.entered == 4
    assert await cp.load_by_seq(task.id, 1) is None
    assert await cp.load_by_seq(task.id, 2) is None
    assert (await cp.load_by_seq(task.id, 3)) is not None
    latest = await cp.load_latest(task.id)
    assert latest is not None and latest.step_seq == 4

    removed = await cp.prune(task.id, keep_last=1)
    assert removed == 1
    assert await cp.load_by_seq(task.id, 3) is None
    assert (await cp.load_latest(task.id)) is not None


async def test_v0_checkpoint_migrates_to_v1_on_restore() -> None:
    """Legacy v0 snapshots with todos/float spend upgrade cleanly to v1."""
    tid = new_task_id()

    class _LegacyRepo(InMemoryCheckpointRepo):
        async def load_latest(self, task_id: str) -> Any | None:
            return SimpleNamespace(
                task_id=task_id,
                step_seq=2,
                state_version=0,
                state={
                    "todos": [{"id": "t1", "text": "Legacy step", "status": "done"}],
                    "spent_usd": 0.25,
                },
                created_at=utc_now(),
            )

    cp = Checkpointer(repo=_LegacyRepo())
    ckpt = await cp.load_latest(tid)
    assert ckpt is not None
    assert ckpt.state_version == CURRENT_STATE_VERSION
    assert ckpt.state.task_id == tid
    assert ckpt.state.plan.items[0].text == "Legacy step"
    assert ckpt.state.spent_usd == Decimal("0.25")
